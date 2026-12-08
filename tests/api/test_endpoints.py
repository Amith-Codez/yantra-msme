"""API integration tests for every FastAPI endpoint and static asset serving."""

from collections.abc import Sequence
from pathlib import Path

from app.adapters.data_loader import load_knowledge_base
from app.api.deps import get_text_model, get_voice_parser, get_workorder_polisher
from app.config import Settings
from app.domain.models import Language
from app.domain.voice_parse import VoiceSuggestion, parse_voice
from app.domain.workorder import WorkOrderDraft
from app.main import create_app
from fastapi.testclient import TestClient
from pydantic import SecretStr


def _sample_machine_payload() -> dict[str, object]:
    """Build a valid machine + readings payload from the sample fleet."""
    kb = load_knowledge_base()
    entry = kb.sample_fleet[1]  # VMC 1
    return {
        "machine": {
            "id": entry.machine.id,
            "name": entry.machine.name,
            "machine_class": entry.machine.machine_class,
            "rated_current_a": entry.machine.rated_current_a,
            "criticality": {
                "bottleneck": entry.machine.criticality.bottleneck,
                "has_standby": entry.machine.criticality.has_standby,
                "downtime_cost_per_hour": entry.machine.criticality.downtime_cost_per_hour,
            },
        },
        "readings": [
            {
                "timestamp": r.timestamp.isoformat(),
                "mode": r.mode.value,
                "vibration_rms": r.vibration_rms,
                "bearing_temp_c": r.bearing_temp_c,
                "ambient_temp_c": r.ambient_temp_c,
                "current_a": r.current_a,
                "hours_since_service": r.hours_since_service,
            }
            for r in entry.readings
        ],
    }


def test_health_fleet_and_classes_endpoints() -> None:
    """GET /api/health, /api/sample-fleet, and /api/machine-classes return valid data."""
    app = create_app(Settings(gemini_api_key=SecretStr("")))
    client = TestClient(app)

    res_health = client.get("/api/health")
    assert res_health.status_code == 200
    assert res_health.json() == {"status": "ok", "ai": "template", "version": "0.1.0"}

    class _ConfiguredModel:
        is_configured = True

        async def generate_json(self, *args: object) -> str:
            del args
            return "{}"

    app.dependency_overrides[get_text_model] = _ConfiguredModel
    assert client.get("/api/health").json()["ai"] == "gemini"

    res_fleet = client.get("/api/sample-fleet")
    assert res_fleet.status_code == 200
    assert len(res_fleet.json()) == 8

    res_cls = client.get("/api/machine-classes")
    assert res_cls.status_code == 200
    assert len(res_cls.json()) == 4


def test_assess_and_plan_endpoints() -> None:
    """POST /api/assess and /api/plan return deterministic assessments and weekly schedule."""
    client = TestClient(create_app(Settings()))
    payload = _sample_machine_payload()

    res_assess = client.post("/api/assess", json=payload)
    assert res_assess.status_code == 200
    body_a = res_assess.json()
    assert body_a["verdict"] == "FIX_THIS_WEEK"
    assert body_a["held_by_measurement"] is None
    assert len(body_a["why"]) >= 2

    readings = payload["readings"]
    assert isinstance(readings, list)
    held_payload = {
        **payload,
        "readings": [
            *readings,
            {
                "timestamp": "2026-12-08T09:00:00Z",
                "mode": "quick_check",
                "quick_check": {"sound": "normal", "heat": "cool", "shaking": "normal"},
            },
        ],
    }
    body_held = client.post("/api/assess", json=held_payload).json()
    assert body_held["verdict"] == "FIX_THIS_WEEK"
    assert body_held["confidence"] == "high"
    assert body_held["held_by_measurement"]["zone"] == "C"
    assert body_held["held_by_measurement"]["vibration_rms"] == 3.8
    assert any("Hand check cannot clear a measured problem" in line for line in body_held["why"])

    res_plan = client.post("/api/plan", json={"machines": [payload], "technicians": 2})
    assert res_plan.status_code == 200
    assert len(res_plan.json()["windows"]) == 2


def test_workorder_and_voice_endpoints() -> None:
    """POST /api/workorder and /api/parse-voice succeed with fake AI providers."""
    app = create_app(Settings())

    async def _fake_polish(draft: WorkOrderDraft, lang: Language) -> tuple[WorkOrderDraft, str]:
        del lang
        return draft, "template"

    async def _fake_voice(
        text: str, fleet_names: Sequence[str], lang: Language
    ) -> tuple[VoiceSuggestion, str]:
        del lang
        return parse_voice(text, fleet_names), "template"

    app.dependency_overrides[get_workorder_polisher] = lambda: _fake_polish
    app.dependency_overrides[get_voice_parser] = lambda: _fake_voice
    client = TestClient(app)

    res_wo = client.post("/api/workorder", json={**_sample_machine_payload(), "lang": "mr"})
    assert res_wo.status_code == 200
    assert [s["id"] for s in res_wo.json()["steps"][:4]] == ["S1", "S2", "S3", "S4"]
    assert res_wo.json()["source"] == "template"

    res_voice = client.post(
        "/api/parse-voice",
        json={"text": "VMC 1 2.8 mm garam", "lang": "hi", "fleet_names": ["VMC 1"]},
    )
    assert res_voice.status_code == 200
    assert res_voice.json()["machine_name"] == "VMC 1"
    assert res_voice.json()["vibration_rms"] == 2.8


def test_static_files_and_cache_headers(tmp_path: Path) -> None:
    """Static files are served with no-cache for HTML/sw.js and 1h cache for other assets."""
    (tmp_path / "index.html").write_text("<html><body>Yantra</body></html>", encoding="utf-8")
    (tmp_path / "sw.js").write_text("self.addEventListener('fetch', () => {});", encoding="utf-8")
    (tmp_path / "app.css").write_text("body { color: #111; }", encoding="utf-8")
    client = TestClient(create_app(Settings(), public_dir=tmp_path))

    r_idx = client.get("/")
    assert r_idx.status_code == 200
    assert r_idx.headers["cache-control"] == "no-cache"
    assert "worker-src 'self'" in r_idx.headers["content-security-policy"]
    assert client.get("/sw.js").headers["cache-control"] == "no-cache"
    assert client.get("/app.css").headers["cache-control"] == "public, max-age=3600"
