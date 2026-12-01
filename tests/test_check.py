"""toolcompat check lints a caller's own function without a framework extra."""

from __future__ import annotations

import subprocess
import sys
import textwrap
from pathlib import Path

from toolcompat.check import lint_callable, load_callable


def test_check_accepts_a_plain_function(tmp_path: Path) -> None:
    module = tmp_path / "sample_tool.py"
    module.write_text(
        textwrap.dedent(
            '''
            def ping(name: str) -> str:
                """Ping a host.

                Args:
                    name: Host name.
                """
                return name
            '''
        ),
        encoding="utf-8",
    )
    fn = load_callable(f"{module}:ping")
    findings = lint_callable(fn)
    errors = [item for item in findings if item.severity == "error"]
    assert errors == []
    assert any(item.framework == "reference" and item.surface == "mcp" for item in findings)


def test_check_cli_exits_nonzero_for_a_bad_target(tmp_path: Path) -> None:
    completed = subprocess.run(
        [sys.executable, "-m", "toolcompat", "check", "not_a_real_module:missing"],
        check=False,
        capture_output=True,
        text=True,
        cwd=tmp_path,
    )
    assert completed.returncode == 2
    assert "not_a_real_module" in completed.stderr


def test_check_cli_lints_a_file(tmp_path: Path) -> None:
    module = tmp_path / "sample_tool.py"
    module.write_text(
        textwrap.dedent(
            '''
            def ping(name: str) -> str:
                """Ping a host.

                Args:
                    name: Host name.
                """
                return name
            '''
        ),
        encoding="utf-8",
    )
    completed = subprocess.run(
        [sys.executable, "-m", "toolcompat", "check", f"{module}:ping"],
        check=False,
        capture_output=True,
        text=True,
        cwd=tmp_path,
    )
    assert completed.returncode == 0, completed.stderr + completed.stdout
    payload = completed.stdout
    assert "ping" in payload
    assert "reference" in payload
    assert "FAIL" not in payload
