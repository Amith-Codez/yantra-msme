"""Declarative fault rule interpreter with explicit operator table (no eval)."""

from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass
from typing import Protocol

ScalarValue = str | int | float | bool | None
RuleValue = ScalarValue | tuple[ScalarValue, ...]

ALLOWED_SIGNALS: frozenset[str] = frozenset(
    {
        "zone_rank",
        "temp_level",
        "current_level",
        "underload",
        "service_overdue",
        "changed_from_baseline",
        "temp_above_baseline",
        "breakdown",
        "quick.sound",
        "quick.heat",
        "quick.shaking",
        "quick.leak_or_smell",
    }
)


def _as_number(value: RuleValue) -> float | None:
    """Return float if value is int/float (excluding bool), else None."""
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        return float(value)
    return None


def _op_eq(actual: ScalarValue, target: RuleValue) -> bool:
    return actual == target


def _op_ne(actual: ScalarValue, target: RuleValue) -> bool:
    return actual != target


def _op_gt(actual: ScalarValue, target: RuleValue) -> bool:
    a, b = _as_number(actual), _as_number(target)
    return a is not None and b is not None and a > b


def _op_gte(actual: ScalarValue, target: RuleValue) -> bool:
    a, b = _as_number(actual), _as_number(target)
    return a is not None and b is not None and a >= b


def _op_lt(actual: ScalarValue, target: RuleValue) -> bool:
    a, b = _as_number(actual), _as_number(target)
    return a is not None and b is not None and a < b


def _op_lte(actual: ScalarValue, target: RuleValue) -> bool:
    a, b = _as_number(actual), _as_number(target)
    return a is not None and b is not None and a <= b


def _op_in(actual: ScalarValue, target: RuleValue) -> bool:
    return isinstance(target, tuple) and actual in target


OPERATORS: dict[str, Callable[[ScalarValue, RuleValue], bool]] = {
    "eq": _op_eq,
    "ne": _op_ne,
    "gt": _op_gt,
    "gte": _op_gte,
    "lt": _op_lt,
    "lte": _op_lte,
    "in": _op_in,
}


@dataclass(frozen=True)
class RuleCondition:
    """Leaf predicate checking a typed Signals field against an operator and value."""

    signal: str
    op: str
    value: RuleValue


@dataclass(frozen=True)
class RuleGroup:
    """Boolean combinator ('all' or 'any') over conditions and nested groups."""

    combinator: str
    items: tuple["RuleNode", ...]


RuleNode = RuleCondition | RuleGroup


class RuleSpec(Protocol):
    """Protocol for fault rule definitions evaluated by the rule engine."""

    @property
    def id(self) -> str:
        """Unique fault identifier."""

    @property
    def when(self) -> RuleGroup | None:
        """Declarative rule tree."""


def _format_evidence_value(value: RuleValue) -> float | str | bool:
    """Format rule target or actual value for FaultEvidence."""
    if isinstance(value, tuple):
        return ", ".join(str(v) for v in value)
    if value is None:
        return "none"
    return value


def _eval_node(
    node: RuleNode, signal_map: Mapping[str, ScalarValue]
) -> tuple[bool, list[tuple[str, float | str | bool, float | str | bool]]]:
    """Evaluate a rule node and collect matching leaf evidence tuples."""
    if isinstance(node, RuleCondition):
        actual = signal_map[node.signal]
        if not OPERATORS[node.op](actual, node.value):
            return False, []
        ev_item = (node.signal, _format_evidence_value(actual), _format_evidence_value(node.value))
        return True, [ev_item]

    if node.combinator == "all":
        collected: list[tuple[str, float | str | bool, float | str | bool]] = []
        for child in node.items:
            ok, ev = _eval_node(child, signal_map)
            if not ok:
                return False, []
            collected.extend(ev)
        return True, collected

    for child in node.items:
        ok, ev = _eval_node(child, signal_map)
        if ok:
            return True, ev
    return False, []


def evaluate_rules(
    signal_map: Mapping[str, ScalarValue], rules: Iterable[RuleSpec]
) -> tuple[tuple[str, tuple[tuple[str, float | str | bool, float | str | bool], ...]], ...]:
    """Evaluate declarative rules deterministically against a signal dictionary."""
    hits: list[tuple[str, tuple[tuple[str, float | str | bool, float | str | bool], ...]]] = []
    for rule in rules:
        if rule.when is None:
            continue
        matched, evidence = _eval_node(rule.when, signal_map)
        if matched:
            hits.append((rule.id, tuple(evidence)))
    return tuple(hits)
