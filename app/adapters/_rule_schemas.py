"""Pydantic v2 schemas for declarative fault rule trees."""

from typing import Self

from pydantic import BaseModel, ConfigDict, field_validator, model_validator

from app.domain.rules_engine import (
    ALLOWED_SIGNALS,
    OPERATORS,
    RuleCondition,
    RuleGroup,
    RuleNode,
    RuleValue,
    ScalarValue,
)


class RuleConditionSchema(BaseModel):
    """Leaf rule condition validated against ALLOWED_SIGNALS and OPERATORS."""

    model_config = ConfigDict(extra="forbid")
    signal: str
    op: str
    value: ScalarValue | list[ScalarValue]

    @field_validator("signal")
    @classmethod
    def check_signal(cls, v: str) -> str:
        """Reject unknown signal identifiers."""
        if v not in ALLOWED_SIGNALS:
            raise ValueError(f"Unknown signal '{v}'")
        return v

    @field_validator("op")
    @classmethod
    def check_op(cls, v: str) -> str:
        """Reject unknown operators."""
        if v not in OPERATORS:
            raise ValueError(f"Unknown operator '{v}'")
        return v

    def to_domain(self) -> RuleCondition:
        """Convert to immutable domain RuleCondition."""
        val: RuleValue = tuple(self.value) if isinstance(self.value, list) else self.value
        return RuleCondition(signal=self.signal, op=self.op, value=val)


class RuleGroupSchema(BaseModel):
    """Combinator rule node ('all' or 'any') validated recursively."""

    model_config = ConfigDict(extra="forbid")
    all: list["RuleGroupSchema | RuleConditionSchema"] | None = None
    any: list["RuleGroupSchema | RuleConditionSchema"] | None = None

    @model_validator(mode="after")
    def check_combinator(self) -> Self:
        """Ensure exactly one non-empty combinator key is set."""
        if (self.all is None) == (self.any is None):
            raise ValueError("RuleGroup must specify exactly one of 'all' or 'any'.")
        items = self.all if self.all is not None else self.any
        if not items:
            raise ValueError("RuleGroup combinator list must not be empty.")
        return self

    def to_domain(self) -> RuleGroup:
        """Convert to immutable domain RuleGroup."""
        combinator = "all" if self.all is not None else "any"
        raw_items = self.all if self.all is not None else (self.any or [])
        nodes: tuple[RuleNode, ...] = tuple(item.to_domain() for item in raw_items)
        return RuleGroup(combinator=combinator, items=nodes)
