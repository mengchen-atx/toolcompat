"""The spec oracle satisfies every case. Framework failures are measured against it."""

from __future__ import annotations

from toolcompat.adapters.reference import ReferenceAdapter
from toolcompat.cases.loader import load_cases
from toolcompat.runner import run_adapter


def test_reference_passes_the_full_suite() -> None:
    report = run_adapter(ReferenceAdapter(), load_cases())
    failed = [(result.id, result.error) for result in report.results if result.status != "pass"]
    assert failed == []
    assert report.framework == "reference"
    summary = report.to_dict()["summary"]
    assert summary["fail"] == 0
    assert summary["skipped"] == 0
    assert summary["n/a"] == 0
    assert summary["pass"] == summary["total"]
