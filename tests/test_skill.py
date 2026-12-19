"""The Agent Skill is installable and its documented check commands are real."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[1]
_SKILL = _ROOT / "skills" / "toolcompat" / "SKILL.md"
_COPIES = (
    _ROOT / ".claude" / "skills" / "toolcompat" / "SKILL.md",
    _ROOT / ".cursor" / "skills" / "toolcompat" / "SKILL.md",
)


def test_skill_copies_match_canonical_skill() -> None:
    canonical = _SKILL.read_text(encoding="utf-8")
    assert canonical.startswith("---\nname: toolcompat\n")
    assert "description:" in canonical.split("---", 2)[1]
    for copy in _COPIES:
        assert copy.is_file(), f"missing {copy.relative_to(_ROOT)}"
        assert copy.read_text(encoding="utf-8") == canonical


def test_documented_check_commands_match_live_cli() -> None:
    skill = _SKILL.read_text(encoding="utf-8")
    passing = subprocess.run(
        [sys.executable, "-m", "toolcompat", "check", "examples/check_tools.py:get_weather"],
        check=False,
        capture_output=True,
        text=True,
        cwd=_ROOT,
    )
    failing = subprocess.run(
        [sys.executable, "-m", "toolcompat", "check", "examples/check_tools.py:broken_annotation"],
        check=False,
        capture_output=True,
        text=True,
        cwd=_ROOT,
    )
    assert passing.returncode == 0, passing.stderr + passing.stdout
    assert failing.returncode == 1, failing.stderr + failing.stdout
    assert passing.stdout.strip() in skill
    assert failing.stdout.strip() in skill
    assert "0 error(s), 13 note(s)" in passing.stdout
    assert "4 error(s), 9 note(s)" in failing.stdout
    assert "FAIL" not in passing.stdout
    assert "MissingType" in failing.stdout
