"""n/a and skipped are distinct from pass and fail."""

from __future__ import annotations

from typing import Any

from toolcompat.adapters.base import FrameworkAdapter
from toolcompat.cases.loader import load_cases
from toolcompat.models import ErrorObservation
from toolcompat.runner import run_adapter


class _PartialAdapter(FrameworkAdapter):
    name = "partial"
    loop_skip_reason = "TODO: loop hook is not implemented for this adapter."

    def version(self) -> str:
        return "0"

    def to_openai_schema(self, fn: Any, *, strict: bool = False) -> dict[str, Any]:
        del fn, strict
        return {
            "type": "function",
            "function": {
                "name": "wrong",
                "description": "",
                "parameters": {"type": "object", "properties": {}},
            },
        }

    def probe_error(
        self,
        fn: Any,
        arguments: dict[str, Any] | None,
        raw_arguments: str | None,
    ) -> ErrorObservation | None:
        del fn, arguments, raw_arguments
        return None


def test_skipped_and_not_applicable_are_not_passes() -> None:
    report = run_adapter(_PartialAdapter(), load_cases())
    by_status: dict[str, list[str]] = {}
    for result in report.results:
        by_status.setdefault(result.status, []).append(result.id)
    assert "loop_unknown_tool" in by_status["skipped"]
    assert "anthropic_flat" in by_status["n/a"]
    assert "mcp_flat" in by_status["n/a"]
    assert "sig_defaults" in by_status["fail"]
    # An empty object is still a Draft 2020-12 schema, so this case can pass
    # without the adapter describing the fixture. Signature cases must not.
    assert "jsonschema_nested" in by_status["pass"]
    assert set(by_status["pass"]) == {"jsonschema_nested"}
    summary = report.to_dict()["summary"]
    assert summary["pass"] == 1
    assert summary["skipped"] == len(by_status["skipped"])
    assert summary["total"] == sum(summary[key] for key in ("pass", "fail", "n/a", "skipped"))
