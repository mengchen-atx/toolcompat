"""Load declarative cases from ``toolcompat.cases.suite``."""

from __future__ import annotations

import importlib
import pkgutil
import re

from toolcompat.models import Case

_ID = re.compile(r"[a-z][a-z0-9_]*")
_SPEC_FIELD = {
    "signature": "signature",
    "schema_validity": "validity",
    "loop": "loop",
    "error_feedback": "error",
}
_MINIMUM_CASES = 45


def load_cases() -> list[Case]:
    """Import every suite module and return cases sorted by id."""
    import toolcompat.cases.suite as suite

    cases: list[Case] = []
    for module in pkgutil.iter_modules(suite.__path__):
        if module.name.startswith("_"):
            continue
        imported = importlib.import_module(f"{suite.__name__}.{module.name}")
        if hasattr(imported, "CASE"):
            cases.append(imported.CASE)
        if hasattr(imported, "CASES"):
            cases.extend(imported.CASES)
    cases.sort(key=lambda case: case.id)
    _validate(cases)
    return cases


def _validate(cases: list[Case]) -> None:
    if len(cases) < _MINIMUM_CASES:
        raise RuntimeError(f"expected at least {_MINIMUM_CASES} cases, found {len(cases)}")
    seen: set[str] = set()
    for case in cases:
        if not _ID.fullmatch(case.id):
            raise RuntimeError(f"case id {case.id!r} must be a lowercase slug")
        if case.id in seen:
            raise RuntimeError(f"duplicate case id {case.id}")
        seen.add(case.id)
        if not case.description.strip():
            raise RuntimeError(f"{case.id} is missing a description")
        if not case.spec.strip():
            raise RuntimeError(f"{case.id} is missing a spec citation")
        field_name = _SPEC_FIELD[case.category]
        if getattr(case, field_name) is None:
            raise RuntimeError(f"{case.id} is category {case.category} but has no {field_name}")
