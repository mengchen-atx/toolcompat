#!/usr/bin/env python3
"""Write or verify the frozen published-results snapshot.

The snapshot records framework versions, Python version, case count, and a
content hash of ``results/*.json``. ``--check`` fails when the live JSON, the
frozen copies, the manifest, or the README results table drift apart.

Usage:
    python scripts/freeze_results.py --write
    python scripts/freeze_results.py --check
"""

from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any

_ROOT = Path(__file__).resolve().parents[1]
_RESULTS = _ROOT / "results"
_FROZEN = _RESULTS / "frozen"
_MANIFEST = _FROZEN / "manifest.json"
_README = _ROOT / "README.md"
_SITE_SCRIPT = _ROOT / "scripts" / "render_site.py"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--write", action="store_true", help="rewrite results/frozen from results/*.json")
    mode.add_argument("--check", action="store_true", help="fail if the snapshot or README table drifted")
    args = parser.parse_args(argv)
    try:
        if args.write:
            write_snapshot()
            print(f"wrote {_MANIFEST.relative_to(_ROOT)}")
            return 0
        check_snapshot()
        print("frozen snapshot matches results/*.json and the README table")
        return 0
    except SnapshotError as exc:
        print(str(exc), file=sys.stderr)
        return 2


class SnapshotError(Exception):
    """The published snapshot cannot be trusted."""


def live_result_files(results_dir: Path = _RESULTS) -> list[Path]:
    paths = sorted(path for path in results_dir.glob("*.json") if path.is_file())
    if not paths:
        raise SnapshotError(f"{results_dir} has no JSON result files")
    return paths


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def combined_sha256(paths: list[Path]) -> str:
    digest = hashlib.sha256()
    for path in paths:
        digest.update(path.name.encode("utf-8"))
        digest.update(b"\0")
        digest.update(path.read_bytes())
    return digest.hexdigest()


def load_payload(path: Path) -> dict[str, Any]:
    payload = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(payload, dict):
        raise SnapshotError(f"{path.name} is not a JSON object")
    return payload


def summarize(path: Path) -> dict[str, Any]:
    payload = load_payload(path)
    cases = payload.get("cases")
    if not isinstance(cases, list) or not cases:
        raise SnapshotError(f"{path.name} has no cases array")
    counts = {"pass": 0, "fail": 0, "n/a": 0, "skipped": 0}
    for case in cases:
        status = case.get("status") if isinstance(case, dict) else None
        if status not in counts:
            raise SnapshotError(f"{path.name} has a case with unknown status {status!r}")
        counts[status] += 1
    applicable = counts["pass"] + counts["fail"]
    framework = str(payload.get("framework") or path.stem)
    return {
        "framework": framework,
        "framework_version": str(payload.get("framework_version") or ""),
        "python": str(payload.get("python") or ""),
        "toolcompat_version": str(payload.get("toolcompat_version") or ""),
        "generated_at": str(payload.get("generated_at") or ""),
        "case_count": len(cases),
        "pass": counts["pass"],
        "fail": counts["fail"],
        "n/a": counts["n/a"],
        "skipped": counts["skipped"],
        "applicable": applicable,
        "pass_rate": (counts["pass"] / applicable) if applicable else None,
        "sha256": sha256_bytes(path.read_bytes()),
        "oracle": framework == "reference",
    }


def build_manifest(paths: list[Path]) -> dict[str, Any]:
    rows = [summarize(path) for path in paths]
    case_counts = {row["case_count"] for row in rows}
    python_versions = {row["python"] for row in rows}
    toolcompat_versions = {row["toolcompat_version"] for row in rows}
    if len(case_counts) != 1:
        raise SnapshotError(f"result files disagree on case count: {sorted(case_counts)}")
    if len(python_versions) != 1:
        raise SnapshotError(f"result files disagree on Python version: {sorted(python_versions)}")
    if len(toolcompat_versions) != 1:
        raise SnapshotError(f"result files disagree on ToolCompat version: {sorted(toolcompat_versions)}")
    scored = [row for row in rows if not row["oracle"]]
    scored.sort(key=lambda row: (0.0 if row["pass_rate"] is None else -row["pass_rate"], row["framework"]))
    return {
        "source_commit": _git_head(),
        "toolcompat_version": next(iter(toolcompat_versions)),
        "python": next(iter(python_versions)),
        "case_count": next(iter(case_counts)),
        "framework_count": len(scored),
        "results_sha256": combined_sha256(paths),
        "ranking": {
            "formula": "pass_rate = pass / (pass + fail)",
            "excluded": ["n/a", "skipped"],
            "tie_break": "framework name ascending",
            "oracle": "reference is listed first and is not scored",
        },
        "files": {
            path.name: {
                "sha256": row["sha256"],
                "framework": row["framework"],
                "framework_version": row["framework_version"],
                "generated_at": row["generated_at"],
                "pass": row["pass"],
                "fail": row["fail"],
                "n/a": row["n/a"],
                "skipped": row["skipped"],
                "applicable": row["applicable"],
                "pass_rate": row["pass_rate"],
            }
            for path, row in zip(paths, rows, strict=True)
        },
        "leaderboard": [
            {
                "framework": row["framework"],
                "framework_version": row["framework_version"],
                "pass": row["pass"],
                "fail": row["fail"],
                "n/a": row["n/a"],
                "skipped": row["skipped"],
                "applicable": row["applicable"],
                "pass_rate": row["pass_rate"],
            }
            for row in scored
        ],
    }


def write_snapshot() -> None:
    paths = live_result_files()
    manifest = build_manifest(paths)
    if _FROZEN.exists():
        for stale in _FROZEN.glob("*.json"):
            stale.unlink()
    _FROZEN.mkdir(parents=True, exist_ok=True)
    for path in paths:
        shutil.copy2(path, _FROZEN / path.name)
    _MANIFEST.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")


def check_snapshot() -> None:
    if not _MANIFEST.is_file():
        raise SnapshotError(f"missing {_MANIFEST.relative_to(_ROOT)}")
    live_paths = live_result_files()
    expected = build_manifest(live_paths)
    recorded = json.loads(_MANIFEST.read_text(encoding="utf-8"))
    recorded_cmp = dict(recorded)
    expected_cmp = dict(expected)
    source_commit = recorded_cmp.pop("source_commit", None)
    expected_cmp.pop("source_commit", None)
    if not isinstance(source_commit, str) or len(source_commit) < 7:
        raise SnapshotError("results/frozen/manifest.json is missing source_commit")
    if recorded_cmp != expected_cmp:
        raise SnapshotError(
            "results/frozen/manifest.json disagrees with results/*.json; "
            "re-run python scripts/freeze_results.py --write after regenerating results"
        )
    frozen_json = sorted(path.name for path in _FROZEN.glob("*.json") if path.name != "manifest.json")
    live_names = [path.name for path in live_paths]
    if frozen_json != live_names:
        raise SnapshotError(f"frozen JSON files {frozen_json} disagree with live results {live_names}")
    mismatches = []
    for path in live_paths:
        frozen = _FROZEN / path.name
        if not frozen.is_file():
            mismatches.append(f"missing frozen copy of {path.name}")
            continue
        if frozen.read_bytes() != path.read_bytes():
            mismatches.append(f"{path.name} differs from results/frozen/{path.name}")
    if mismatches:
        raise SnapshotError("frozen copies drifted from results/*.json:\n" + "\n".join(mismatches))
    _check_readme(live_paths)


def _git_head() -> str:
    try:
        completed = subprocess.run(
            ["git", "rev-parse", "HEAD"],
            check=False,
            capture_output=True,
            text=True,
            cwd=_ROOT,
        )
    except OSError:
        return ""
    if completed.returncode != 0:
        return ""
    return completed.stdout.strip()


def _check_readme(live_paths: list[Path]) -> None:
    spec = importlib.util.spec_from_file_location("render_site", _SITE_SCRIPT)
    if spec is None or spec.loader is None:
        raise SnapshotError("could not load scripts/render_site.py")
    site = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(site)
    reports = site.load_reports(_RESULTS)
    live_names = [path.name for path in live_paths]
    report_names = sorted(f"{report['framework']}.json" for report in reports)
    if report_names != live_names:
        raise SnapshotError(f"leaderboard files {report_names} disagree with results {live_names}")
    try:
        site.check_readme_matches(reports, _README.read_text(encoding="utf-8"), _README)
    except site.SiteError as exc:
        raise SnapshotError(str(exc)) from exc


if __name__ == "__main__":
    raise SystemExit(main())
