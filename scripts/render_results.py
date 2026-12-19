#!/usr/bin/env python3
"""Render a markdown results table from ``toolcompat run`` JSON.

Counts are recomputed from case statuses. The script does not invent rows:
a framework appears only when its JSON file is in the input directory.

Usage:
    python scripts/render_results.py results README.md
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

_START = "<!-- toolcompat:results:start -->"
_END = "<!-- toolcompat:results:end -->"
_STATUSES = ("pass", "fail", "n/a", "skipped")
_ERROR_LIMIT = 220


def main(argv: list[str] | None = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    if not args:
        print("usage: render_results.py RESULTS_DIR [README]", file=sys.stderr)
        return 2
    results_dir = Path(args[0])
    markdown = render_directory(results_dir)
    if len(args) == 1:
        print(markdown)
        return 0
    readme = Path(args[1])
    original = readme.read_text(encoding="utf-8")
    if _START not in original or _END not in original:
        print(f"{readme} is missing {_START} markers", file=sys.stderr)
        return 2
    before, rest = original.split(_START, 1)
    _, after = rest.split(_END, 1)
    updated = f"{before}{_START}\n{markdown}\n{_END}{after}"
    readme.write_text(updated, encoding="utf-8")
    return 0


def render_directory(results_dir: Path) -> str:
    reports = []
    for path in sorted(results_dir.glob("*.json")):
        payload = json.loads(path.read_text(encoding="utf-8"))
        reports.append(_normalize(payload, path.name))
    reports.sort(key=lambda item: (item["framework"] != "reference", item["framework"]))
    if not reports:
        return "_No result files in this directory._"
    lines = [
        "| Framework | Version | Python | Pass | Fail | n/a | Skipped | Total |",
        "| --- | --- | --- | ---: | ---: | ---: | ---: | ---: |",
    ]
    for report in reports:
        counts = report["counts"]
        lines.append(
            "| {framework} | {version} | {python} | {pass} | {fail} | {na} | {skipped} | {total} |".format(
                framework=report["framework"],
                version=report["version"],
                python=report["python"],
                **counts,
                na=counts["n/a"],
            )
        )
    failures = [
        (report["framework"], case)
        for report in reports
        for case in report["cases"]
        if case["status"] == "fail"
    ]
    lines.extend(["", "### Failures", ""])
    if not failures:
        lines.append("No failing cases in these files.")
        return "\n".join(lines)
    lines.extend(
        [
            "| Framework | Case | Category | Error |",
            "| --- | --- | --- | --- |",
        ]
    )
    for framework, case in failures:
        error = (case.get("error") or "").replace("\n", " ").replace("|", "\\|")
        if len(error) > _ERROR_LIMIT:
            error = error[: _ERROR_LIMIT - 1] + "…"
        lines.append(f"| {framework} | `{case['id']}` | {case['category']} | {error} |")
    lines.extend(["", "### Not applicable", ""])
    grouped: dict[tuple[str, str], list[str]] = {}
    for report in reports:
        for case in report["cases"]:
            if case.get("status") != "n/a":
                continue
            reason = (case.get("error") or "").replace("\n", " ").replace("|", "\\|")
            grouped.setdefault((report["framework"], reason), []).append(str(case["id"]))
    if not grouped:
        lines.append("No n/a cases in these files.")
        return "\n".join(lines)
    lines.extend(
        [
            "| Framework | Cases | Why the framework has no such path |",
            "| --- | --- | --- |",
        ]
    )
    for (framework, reason), ids in sorted(grouped.items()):
        shown = ", ".join(f"`{case_id}`" for case_id in ids)
        if len(reason) > _ERROR_LIMIT:
            reason = reason[: _ERROR_LIMIT - 1] + "…"
        lines.append(f"| {framework} | {shown} | {reason} |")
    return "\n".join(lines)


def _normalize(payload: dict, filename: str) -> dict:
    cases = payload.get("cases")
    if not isinstance(cases, list):
        raise SystemExit(f"{filename} has no cases array")
    counts = {status: 0 for status in _STATUSES}
    for case in cases:
        status = case.get("status")
        if status not in counts:
            raise SystemExit(f"{filename} case {case.get('id')} has unknown status {status!r}")
        counts[status] += 1
    counts["total"] = len(cases)
    declared = payload.get("summary")
    if isinstance(declared, dict):
        for key in ("pass", "fail", "n/a", "skipped", "total"):
            if key in declared and declared[key] != counts[key]:
                print(
                    f"{filename}: summary.{key} is {declared[key]} but cases sum to {counts[key]}; "
                    "the table uses the case statuses",
                    file=sys.stderr,
                )
    return {
        "framework": str(payload.get("framework") or filename.removesuffix(".json")),
        "version": str(payload.get("framework_version") or ""),
        "python": str(payload.get("python") or ""),
        "counts": counts,
        "cases": cases,
    }


if __name__ == "__main__":
    raise SystemExit(main())
