"""API tests for 422, 413, 429, 500 error envelopes and security headers."""

from datetime import UTC, datetime, timedelta

from app.api.deps import get_knowledge_base
from app.config import Settings
from app.errors import PayloadTooLargeError, RateLimitError
from app.main import create_app
from app.security.headers import SECURITY_HEADERS
from fastapi.testclient import TestClient


def _assert_envelope(resp_json: dict[str, object], expected_code: str) -> None:
    """Verify uniform {"error": {"code", "message"}} structure."""
    assert set(resp_json.keys()) == {"error"}
    err = resp_json["error"]
    assert isinstance(err, dict)
    assert err["code"] == expected_code
    assert isinstance(err["message"], str)
    assert err["message"]


def test_422_validation_errors_and_envelope() -> None:
    """Extra fields, out-of-range metrics, wrong enums, too-long text, future dates return 422."""
    client = TestClient(create_app(Settings()))

    r_extra = client.post("/api/parse-voice", json={"text": "hi", "lang": "en", "unexpected": True})
    assert r_extra.status_code == 422
    _assert_envelope(r_extra.json(), "validation_error")

    r_long = client.post("/api/parse-voice", json={"text": "x" * 301, "lang": "en"})
    assert r_long.status_code == 422

    future_ts = (datetime.now(UTC) + timedelta(days=3)).isoformat()
    lathe = {"id": "m1", "name": "Lathe", "machine_class": "medium_rigid", "rated_current_a": 20}
    bad_assess = {
        "machine": lathe,
        "readings": [{"timestamp": future_ts, "mode": "meter", "vibration_rms": 100.0}],
    }
    r_bad = client.post("/api/assess", json=bad_assess)
    assert r_bad.status_code == 422
    _assert_envelope(r_bad.json(), "validation_error")

    now_ts = datetime.now(UTC).isoformat()
    bad_class = {
        "machine": {"id": "m1", "name": "Lathe", "machine_class": "missing", "rated_current_a": 20},
        "readings": [{"timestamp": now_ts, "mode": "meter", "vibration_rms": 1.0}],
    }
    r_cls = client.post("/api/assess", json=bad_class)
    assert r_cls.status_code == 422
    _assert_envelope(r_cls.json(), "invalid_input")


def test_413_429_and_security_headers() -> None:
    """Body limit returns 413, rate limit returns 429, and security headers are always attached."""
    client_small = TestClient(create_app(Settings(max_body_bytes=1024)))
    oversized = {"text": "a" * 200, "lang": "en", "fleet_names": ["M" * 50 for _ in range(30)]}
    r_413 = client_small.post("/api/parse-voice", json=oversized)
    assert r_413.status_code == 413
    _assert_envelope(r_413.json(), "payload_too_large")
    for hdr, expected in SECURITY_HEADERS.items():
        assert r_413.headers[hdr.lower()] == expected

    rl_cfg = Settings(rate_limit_requests=2, rate_limit_window_seconds=60)
    client_rl = TestClient(create_app(rl_cfg))
    assert client_rl.get("/api/health").status_code == 200
    assert client_rl.get("/api/health").status_code == 200
    r_429 = client_rl.get("/api/health")
    assert r_429.status_code == 429
    _assert_envelope(r_429.json(), "rate_limit_exceeded")


def test_500_internal_error_hides_stack_trace() -> None:
    """Unhandled exceptions return 500 JSON envelope without leaking tracebacks."""
    app = create_app(Settings())

    def _boom() -> object:
        raise RuntimeError("secret-db-password")

    app.dependency_overrides[get_knowledge_base] = _boom
    client = TestClient(app, raise_server_exceptions=False)
    res = client.get("/api/machine-classes")
    assert res.status_code == 500
    _assert_envelope(res.json(), "internal_error")
    assert "secret-db-password" not in res.text
    assert "Traceback" not in res.text


def test_http_404_and_domain_error_subclasses() -> None:
    """HTTPException and DomainError subclasses render uniform error envelopes."""
    app = create_app(Settings())
    client = TestClient(app)

    r_404 = client.post("/api/health")
    assert r_404.status_code == 405
    _assert_envelope(r_404.json(), "http_error")

    def _raise_rl() -> object:
        raise RateLimitError()

    app.dependency_overrides[get_knowledge_base] = _raise_rl
    r_rl = client.get("/api/machine-classes")
    assert r_rl.status_code == 429
    _assert_envelope(r_rl.json(), "rate_limit_exceeded")

    def _raise_big() -> object:
        raise PayloadTooLargeError()

    app.dependency_overrides[get_knowledge_base] = _raise_big
    r_big = client.get("/api/machine-classes")
    assert r_big.status_code == 413
    _assert_envelope(r_big.json(), "payload_too_large")
