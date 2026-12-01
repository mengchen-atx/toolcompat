"""The bundled suite is declarative, unique, and large enough to be a benchmark."""

from __future__ import annotations

from toolcompat.cases.loader import load_cases

_CATEGORIES = {"signature", "schema_validity", "loop", "error_feedback"}


def test_suite_covers_every_category() -> None:
    cases = load_cases()
    assert len(cases) >= 45
    assert {case.category for case in cases} == _CATEGORIES
    assert len({case.id for case in cases}) == len(cases)
    assert all(case.spec.strip() for case in cases)


def test_loop_cases_are_explicit_about_model_visible_behavior() -> None:
    loops = [case for case in load_cases() if case.category == "loop"]
    assert {case.id for case in loops} >= {
        "loop_unknown_tool",
        "loop_invented_arg",
        "loop_missing_arg",
        "loop_wrong_type",
        "loop_malformed_json",
        "loop_overlong_result",
        "loop_parallel",
        "loop_tool_exception",
    }
