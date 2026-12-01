"""Execute cases against one adapter and build a JSON-serializable report."""

from __future__ import annotations

import platform
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any

from toolcompat import __version__
from toolcompat.adapters.base import FrameworkAdapter
from toolcompat.cases.fixtures import CALLS, reset_calls
from toolcompat.cases.loader import load_cases
from toolcompat.evaluate import evaluate_error, evaluate_loop, evaluate_signature, rejection_matches
from toolcompat.models import Case, CaseResult, LoopObservation, summarize
from toolcompat.validators import (
    check_openai_strict,
    validate_anthropic_tool,
    validate_json_schema,
    validate_mcp_tool,
)

_OBSERVED_STRING_LIMIT = 400


@dataclass
class FrameworkReport:
    framework: str
    framework_version: str
    toolcompat_version: str
    python: str
    generated_at: str
    results: list[CaseResult]

    def to_dict(self) -> dict[str, Any]:
        return {
            "toolcompat_version": self.toolcompat_version,
            "framework": self.framework,
            "framework_version": self.framework_version,
            "python": self.python,
            "generated_at": self.generated_at,
            "summary": summarize(self.results),
            "cases": [result.to_dict() for result in self.results],
        }


def run_adapter(adapter: FrameworkAdapter, cases: list[Case] | None = None) -> FrameworkReport:
    selected = list(cases) if cases is not None else load_cases()
    results = [_run_case(adapter, case) for case in selected]
    return FrameworkReport(
        framework=adapter.name,
        framework_version=adapter.version(),
        toolcompat_version=__version__,
        python=platform.python_version(),
        generated_at=datetime.now(timezone.utc).isoformat(),
        results=results,
    )


def _run_case(adapter: FrameworkAdapter, case: Case) -> CaseResult:
    try:
        if case.signature is not None:
            return _signature(adapter, case)
        if case.validity is not None:
            return _validity(adapter, case)
        if case.loop is not None:
            return _loop(adapter, case)
        if case.error is not None:
            return _error(adapter, case)
    except Exception as exc:
        return _result(case, "fail", {"exception_type": type(exc).__name__}, f"{type(exc).__name__}: {exc}")
    return _result(case, "fail", None, "case has no spec")


def _signature(adapter: FrameworkAdapter, case: Case) -> CaseResult:
    assert case.signature is not None
    try:
        schema = adapter.to_openai_schema(case.fixture, strict=False)
    except Exception as exc:
        observed = _exception_payload(exc)
        if rejection_matches(exc, case.signature):
            return _result(case, "pass", observed, None)
        return _result(case, "fail", observed, f"{type(exc).__name__}: {exc}")
    errors = evaluate_signature(schema, case.signature, case.fixture.__name__)
    return _result(case, "fail" if errors else "pass", _compact(schema), _join(errors))


def _validity(adapter: FrameworkAdapter, case: Case) -> CaseResult:
    assert case.validity is not None
    target = case.validity.target
    if target == "anthropic":
        schema = adapter.to_anthropic_schema(case.fixture)
        if schema is None:
            return _na(
                case,
                adapter.anthropic_unavailable or "adapter does not implement an Anthropic tool schema",
            )
        problems = validate_anthropic_tool(schema)
        return _result(case, "fail" if problems else "pass", _compact(schema), _join(problems))
    if target == "mcp":
        schema = adapter.to_mcp_schema(case.fixture)
        if schema is None:
            return _na(case, adapter.mcp_unavailable or "adapter does not implement an MCP tool schema")
        problems = validate_mcp_tool(schema)
        return _result(case, "fail" if problems else "pass", _compact(schema), _join(problems))
    strict = target == "openai_strict"
    schema = adapter.to_openai_schema(case.fixture, strict=strict)
    parameters = _parameters(schema)
    if target == "openai_strict":
        problems = check_openai_strict(parameters)
    else:
        problems = validate_json_schema(parameters)
    return _result(case, "fail" if problems else "pass", _compact(schema), _join(problems))


def _loop(adapter: FrameworkAdapter, case: Case) -> CaseResult:
    assert case.loop is not None
    if adapter.loop_not_applicable:
        return _na(case, adapter.loop_not_applicable)
    if adapter.loop_skip_reason:
        return _skipped(case, adapter.loop_skip_reason)
    tools = list(case.loop.tools) if case.loop.tools else [case.fixture]
    reset_calls()
    try:
        observed = adapter.run_loop(tools, list(case.loop.calls))
    except Exception as exc:
        observed = LoopObservation(
            completed=False,
            returned_to_model=False,
            messages=[],
            executed=[],
            error=f"{type(exc).__name__}: {exc}",
        )
    if observed is None:
        return _skipped(case, adapter.loop_skip_reason or "TODO: loop hook is not implemented")
    errors = evaluate_loop(case.loop, observed, list(CALLS))
    payload = {
        "channel": observed.channel,
        "completed": observed.completed,
        "returned_to_model": observed.returned_to_model,
        "function_calls": list(CALLS),
        "messages": [
            {"length": len(message), "prefix": message[:_OBSERVED_STRING_LIMIT]}
            for message in observed.messages
        ],
        "error": observed.error,
    }
    return _result(case, "fail" if errors else "pass", payload, _join(errors))


def _error(adapter: FrameworkAdapter, case: Case) -> CaseResult:
    assert case.error is not None
    reset_calls()
    observed = adapter.probe_error(
        case.fixture,
        None if case.error.arguments is None else dict(case.error.arguments),
        case.error.raw_arguments,
    )
    if observed is None:
        return _na(case, "adapter does not implement error probing")
    errors = evaluate_error(case.error, observed)
    payload = {
        "message": _clip(observed.message),
        "returned_to_model": observed.returned_to_model,
        "exception_type": observed.exception_type,
        "function_calls": list(CALLS),
    }
    return _result(case, "fail" if errors else "pass", payload, _join(errors))


def _parameters(schema: Any) -> Any:
    if not isinstance(schema, dict) or not isinstance(schema.get("function"), dict):
        raise TypeError("adapter did not return an OpenAI tool schema")
    parameters = schema["function"].get("parameters")
    if not isinstance(parameters, dict):
        raise TypeError("adapter schema is missing function.parameters")
    return parameters


def _result(case: Case, status: str, observed: Any, error: str | None) -> CaseResult:
    return CaseResult(
        id=case.id,
        category=case.category,
        description=case.description,
        status=status,  # type: ignore[arg-type]
        observed=observed,
        expected=case.expectation(),
        error=error,
        spec=case.spec,
    )


def _na(case: Case, reason: str) -> CaseResult:
    return _result(case, "n/a", {"reason": reason}, reason)


def _skipped(case: Case, reason: str) -> CaseResult:
    return _result(case, "skipped", {"reason": reason}, reason)


def _join(errors: list[str]) -> str | None:
    if not errors:
        return None
    return "; ".join(errors)


def _exception_payload(exc: BaseException) -> dict[str, str]:
    return {"exception_type": type(exc).__name__, "message": str(exc)}


def _clip(value: str) -> str:
    if len(value) <= _OBSERVED_STRING_LIMIT:
        return value
    return f"{value[:_OBSERVED_STRING_LIMIT]}...<{len(value)} chars>"


def _compact(value: Any) -> Any:
    if isinstance(value, str):
        return _clip(value)
    if isinstance(value, dict):
        return {str(key): _compact(item) for key, item in value.items()}
    if isinstance(value, list):
        return [_compact(item) for item in value[:80]]
    return value
