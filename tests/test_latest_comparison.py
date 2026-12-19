"""Latest-stable comparison stays derived from JSON and leaves the snapshot frozen."""

from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[1]
_SPEC = importlib.util.spec_from_file_location("compare_latest", _ROOT / "scripts" / "compare_latest.py")
assert _SPEC is not None and _SPEC.loader is not None
_COMPARE = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(_COMPARE)

_FREEZE_SPEC = importlib.util.spec_from_file_location(
    "freeze_results", _ROOT / "scripts" / "freeze_results.py"
)
assert _FREEZE_SPEC is not None and _FREEZE_SPEC.loader is not None
_FREEZE = importlib.util.module_from_spec(_FREEZE_SPEC)
_FREEZE_SPEC.loader.exec_module(_FREEZE)

_EXPECTED_LATEST = {
    "agentscope": "2.0.13",
    "crewai": "1.15.54",
    "dspy": "3.5.1",
    "fastmcp": "4.2.10",
    "langchain": "1.9.5",
    "langgraph": "1.3.5",
    "openai-agents": "0.28.0",
    "pydantic-ai": "2.83.0",
    "smolagents": "1.26.1",
}


def test_latest_comparison_matches_committed_json() -> None:
    markdown = _COMPARE.render_comparison()
    recorded = (_ROOT / "docs" / "latest-release-comparison.md").read_text(encoding="utf-8")
    assert recorded == markdown
    assert "could not run" not in markdown
    manifest = json.loads((_ROOT / "results" / "latest" / "manifest.json").read_text(encoding="utf-8"))
    assert manifest["ranking"]["formula"] == "pass_rate = pass / (pass + fail)"
    for name, version in _EXPECTED_LATEST.items():
        payload = json.loads((_ROOT / "results" / "latest" / f"{name}.json").read_text(encoding="utf-8"))
        frozen = json.loads((_ROOT / "results" / "frozen" / f"{name}.json").read_text(encoding="utf-8"))
        latest = _COMPARE.summarize(payload, f"{name}.json")
        pinned = _COMPARE.summarize(frozen, f"{name}.json")
        assert latest["version"] == version
        assert latest["total"] == 46
        assert pinned["total"] == 46
        assert f"| {name} | {pinned['version']} | {version} |" in markdown


def test_crewai_latest_sig_list_dict_is_the_only_status_change() -> None:
    frozen = json.loads((_ROOT / "results" / "frozen" / "crewai.json").read_text(encoding="utf-8"))
    latest = json.loads((_ROOT / "results" / "latest" / "crewai.json").read_text(encoding="utf-8"))
    pinned = _COMPARE.summarize(frozen, "crewai.json")
    rerun = _COMPARE.summarize(latest, "crewai.json")
    changes = _COMPARE.case_changes(pinned, rerun)
    assert [change["id"] for change in changes] == ["sig_list_dict"]
    assert changes[0]["pinned_status"] == "fail"
    assert changes[0]["latest_status"] == "pass"
    assert rerun["counts"] == {"pass": 25, "fail": 17, "n/a": 4, "skipped": 0}


def test_compare_and_freeze_cli_exit_zero() -> None:
    compare = subprocess.run(
        [sys.executable, str(_ROOT / "scripts" / "compare_latest.py"), "--check"],
        check=False,
        capture_output=True,
        text=True,
        cwd=_ROOT,
    )
    freeze = subprocess.run(
        [sys.executable, str(_ROOT / "scripts" / "freeze_results.py"), "--check"],
        check=False,
        capture_output=True,
        text=True,
        cwd=_ROOT,
    )
    assert compare.returncode == 0, compare.stderr
    assert freeze.returncode == 0, freeze.stderr
    readme = (_ROOT / "README.md").read_text(encoding="utf-8")
    table = readme.split("<!-- toolcompat:results:start -->", 1)[1].split(
        "<!-- toolcompat:results:end -->", 1
    )[0]
    assert "| langchain | 1.8.5 |" in table
    assert "| crewai | 1.15.47 |" in table
    assert "1.15.54" not in table
    _FREEZE.check_snapshot()
