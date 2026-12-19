"""Published results, the frozen snapshot, and the README table stay aligned."""

from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[1]
_SPEC = importlib.util.spec_from_file_location("freeze_results", _ROOT / "scripts" / "freeze_results.py")
assert _SPEC is not None and _SPEC.loader is not None
_FREEZE = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(_FREEZE)


def test_frozen_snapshot_matches_live_results_and_readme() -> None:
    _FREEZE.check_snapshot()
    manifest = json.loads((_ROOT / "results" / "frozen" / "manifest.json").read_text(encoding="utf-8"))
    live = _FREEZE.build_manifest(_FREEZE.live_result_files())
    assert manifest["results_sha256"] == live["results_sha256"]
    assert manifest["python"] == live["python"]
    assert manifest["case_count"] == live["case_count"]
    assert manifest["framework_count"] == 9
    assert manifest["case_count"] == 46
    assert manifest["ranking"]["formula"] == "pass_rate = pass / (pass + fail)"
    assert manifest["ranking"]["excluded"] == ["n/a", "skipped"]
    versions = {
        name: row["framework_version"] for name, row in manifest["files"].items() if name != "reference.json"
    }
    assert versions == {
        "agentscope.json": "2.0.12",
        "crewai.json": "1.15.47",
        "dspy.json": "3.5.0",
        "fastmcp.json": "4.2.6",
        "langchain.json": "1.8.5",
        "langgraph.json": "1.2.24",
        "openai-agents.json": "0.26.1",
        "pydantic-ai.json": "2.77.0",
        "smolagents.json": "1.26.0",
    }
    fastmcp = manifest["files"]["fastmcp.json"]
    assert fastmcp["pass"] == 34
    assert fastmcp["fail"] == 2
    assert fastmcp["n/a"] == 10
    assert fastmcp["applicable"] == 36


def test_freeze_check_cli_exits_zero() -> None:
    completed = subprocess.run(
        [sys.executable, str(_ROOT / "scripts" / "freeze_results.py"), "--check"],
        check=False,
        capture_output=True,
        text=True,
        cwd=_ROOT,
    )
    assert completed.returncode == 0, completed.stderr
    assert "frozen snapshot matches" in completed.stdout
