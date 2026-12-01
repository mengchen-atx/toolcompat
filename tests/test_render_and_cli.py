"""CLI JSON shape and the results renderer, which may only echo real files."""

from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[1]
_SPEC = importlib.util.spec_from_file_location("render_results", _ROOT / "scripts" / "render_results.py")
assert _SPEC is not None and _SPEC.loader is not None
_RENDER = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(_RENDER)
render_directory = _RENDER.render_directory


def test_cli_writes_reference_json(tmp_path: Path) -> None:
    completed = subprocess.run(
        [
            sys.executable,
            "-m",
            "toolcompat",
            "run",
            "--framework",
            "reference",
            "--out",
            str(tmp_path),
        ],
        check=False,
        capture_output=True,
        text=True,
        cwd=_ROOT,
    )
    assert completed.returncode == 0, completed.stderr
    payload = json.loads((tmp_path / "reference.json").read_text(encoding="utf-8"))
    assert payload["framework"] == "reference"
    assert payload["summary"]["total"] == len(payload["cases"])
    assert payload["summary"]["pass"] == payload["summary"]["total"]
    required = {"id", "category", "status", "observed", "expected", "error"}
    assert required <= set(payload["cases"][0])
    assert "reference" in completed.stdout
    assert "pass" in completed.stdout


def test_renderer_does_not_invent_frameworks(tmp_path: Path) -> None:
    document = {
        "framework": "example",
        "framework_version": "1.2.3",
        "python": "3.12.0",
        "summary": {"pass": 1, "fail": 1, "n/a": 0, "skipped": 0, "total": 2},
        "cases": [
            {
                "id": "sig_ok",
                "category": "signature",
                "status": "pass",
                "observed": {},
                "expected": {},
                "error": None,
            },
            {
                "id": "sig_bad",
                "category": "signature",
                "status": "fail",
                "observed": {"name": "wrong"},
                "expected": {"name": "right"},
                "error": "name mismatch",
            },
        ],
    }
    (tmp_path / "example.json").write_text(json.dumps(document), encoding="utf-8")
    markdown = render_directory(tmp_path)
    assert "example" in markdown
    assert "1.2.3" in markdown
    assert "`sig_bad`" in markdown
    assert "dspy" not in markdown
    assert "langchain" not in markdown
    assert "openai-agents" not in markdown


def test_committed_reference_matches_a_fresh_run(tmp_path: Path) -> None:
    committed_path = _ROOT / "results" / "reference.json"
    assert committed_path.is_file(), "results/reference.json must be produced by toolcompat run"
    committed = json.loads(committed_path.read_text(encoding="utf-8"))
    fresh = subprocess.run(
        [
            sys.executable,
            "-m",
            "toolcompat",
            "run",
            "--framework",
            "reference",
            "--out",
            str(tmp_path),
        ],
        check=False,
        capture_output=True,
        text=True,
        cwd=_ROOT,
    )
    assert fresh.returncode == 0, fresh.stderr
    reloaded = json.loads((tmp_path / "reference.json").read_text(encoding="utf-8"))
    assert [(case["id"], case["status"]) for case in committed["cases"]] == [
        (case["id"], case["status"]) for case in reloaded["cases"]
    ]
    assert reloaded["summary"]["pass"] == committed["summary"]["pass"]
