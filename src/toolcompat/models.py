"""Declarative case specs and run records."""

from __future__ import annotations

from collections.abc import Callable, Mapping
from dataclasses import asdict, dataclass
from typing import Any, Literal

Category = Literal["signature", "schema_validity", "loop", "error_feedback"]
Status = Literal["pass", "fail", "n/a", "skipped"]
ValidityTarget = Literal["openai_strict", "anthropic", "mcp", "jsonschema"]

Fixture = Callable[..., Any]


@dataclass(frozen=True)
class Prop:
    """Expected shape of one JSON-schema node."""

    type: str | None = None
    required: bool | None = None
    nullable: bool | None = None
    enum: tuple[Any, ...] | None = None
    description_contains: str | None = None
    any_of_types: tuple[str, ...] | None = None
    items: Prop | None = None
    properties: Mapping[str, Prop] | None = None
    additional_properties_type: str | None = None
    format: str | None = None
    minimum: float | None = None
    #: Union branches. Matched order-insensitively against ``anyOf`` / ``oneOf``.
    any_of: tuple[Prop, ...] | None = None


@dataclass(frozen=True)
class Signature:
    """Non-strict OpenAI tool schema the framework should emit."""

    properties: Mapping[str, Prop]
    description_contains: str | None = None
    allow_extra_properties: bool = False
    additional_properties_type: str | None = None
    accept_rejection_mentioning: tuple[str, ...] = ()


@dataclass(frozen=True)
class Validity:
    """Provider-schema check. ``n/a`` when the adapter has no converter."""

    target: ValidityTarget


@dataclass(frozen=True)
class LoopCall:
    name: str
    arguments: Mapping[str, Any] | None = None
    raw_arguments: str | None = None
    call_id: str = "call_0"


@dataclass(frozen=True)
class LoopSpec:
    """Scripted tool turn. Skipped, not failed, when the adapter has no loop hook."""

    calls: tuple[LoopCall, ...]
    tools: tuple[Fixture, ...] = ()
    must_mention: tuple[str, ...] = ()
    must_match_any: tuple[str, ...] = ()
    must_execute: tuple[str, ...] = ()
    must_not_execute: tuple[str, ...] = ()
    require_model_visible: bool = True
    min_result_length: int | None = None


@dataclass(frozen=True)
class ErrorSpec:
    """Model-facing error for one bad invocation."""

    must_mention: tuple[str, ...]
    arguments: Mapping[str, Any] | None = None
    raw_arguments: str | None = None
    require_model_visible: bool = True


@dataclass(frozen=True)
class Case:
    id: str
    category: Category
    description: str
    fixture: Fixture
    signature: Signature | None = None
    validity: Validity | None = None
    loop: LoopSpec | None = None
    error: ErrorSpec | None = None
    #: Spec rule this case checks, cited so a failure can be filed upstream.
    spec: str = ""

    def expectation(self) -> dict[str, Any]:
        if self.signature is not None:
            return _jsonable(asdict(self.signature))
        if self.validity is not None:
            return _jsonable(asdict(self.validity))
        if self.loop is not None:
            data = _jsonable(asdict(self.loop))
            data.pop("tools", None)
            return data
        if self.error is not None:
            return _jsonable(asdict(self.error))
        return {}


@dataclass
class ErrorObservation:
    message: str
    returned_to_model: bool
    exception_type: str | None = None


@dataclass
class LoopObservation:
    completed: bool
    returned_to_model: bool
    messages: list[str]
    executed: list[str]
    error: str | None = None
    channel: str = ""


@dataclass
class CaseResult:
    id: str
    category: Category
    description: str
    status: Status
    observed: Any
    expected: Any
    error: str | None
    spec: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "category": self.category,
            "description": self.description,
            "spec": self.spec,
            "status": self.status,
            "observed": self.observed,
            "expected": self.expected,
            "error": self.error,
        }


def summarize(results: list[CaseResult]) -> dict[str, int]:
    summary = {"pass": 0, "fail": 0, "n/a": 0, "skipped": 0, "total": len(results)}
    for result in results:
        summary[result.status] += 1
    return summary


def _jsonable(value: Any) -> Any:
    if isinstance(value, dict):
        cleaned: dict[str, Any] = {}
        for key, item in value.items():
            if item is None or item == {} or item == [] or item == ():
                continue
            if key == "allow_extra_properties" and item is False:
                continue
            if key == "require_model_visible" and item is True:
                continue
            cleaned[key] = _jsonable(item)
        return cleaned
    if isinstance(value, tuple):
        return [_jsonable(item) for item in value]
    if isinstance(value, list):
        return [_jsonable(item) for item in value]
    return value
