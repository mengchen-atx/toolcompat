#!/usr/bin/env python3
"""Compare the frozen published scores with a latest-stable rerun.

Counts are recomputed from case statuses in ``results/frozen/*.json`` and
``results/latest/*.json``. The script does not invent scores. It does not
rewrite the frozen snapshot or the README results table.

Usage:
    python scripts/compare_latest.py --write
    python scripts/compare_latest.py --check
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

_ROOT = Path(__file__).resolve().parents[1]
_FROZEN = _ROOT / "results" / "frozen"
_LATEST = _ROOT / "results" / "latest"
_MANIFEST = _LATEST / "manifest.json"
_REPORT = _ROOT / "docs" / "latest-release-comparison.md"
_STATUSES = ("pass", "fail", "n/a", "skipped")
_ERROR_LIMIT = 220
_FRAMEWORKS = (
    "agentscope",
    "crewai",
    "dspy",
    "fastmcp",
    "langchain",
    "langgraph",
    "openai-agents",
    "pydantic-ai",
    "smolagents",
)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--write", action="store_true", help="rewrite the comparison markdown")
    mode.add_argument("--check", action="store_true", help="fail if the comparison markdown drifted")
    args = parser.parse_args(argv)
    try:
        markdown = render_comparison()
        if args.write:
            _REPORT.parent.mkdir(parents=True, exist_ok=True)
            _REPORT.write_text(markdown, encoding="utf-8")
            print(f"wrote {_REPORT.relative_to(_ROOT)}")
            return 0
        if not _REPORT.is_file():
            raise CompareError(f"missing {_REPORT.relative_to(_ROOT)}")
        recorded = _REPORT.read_text(encoding="utf-8")
        if recorded != markdown:
            raise CompareError(
                "docs/latest-release-comparison.md disagrees with results/frozen and results/latest; "
                "re-run python scripts/compare_latest.py --write"
            )
        print("latest-release comparison matches frozen and latest JSON")
        return 0
    except CompareError as exc:
        print(str(exc), file=sys.stderr)
        return 2


class CompareError(Exception):
    """The latest-release comparison cannot be trusted."""


def load_json(path: Path) -> dict[str, Any]:
    if not path.is_file():
        raise CompareError(f"missing {path.relative_to(_ROOT)}")
    payload = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(payload, dict):
        raise CompareError(f"{path.relative_to(_ROOT)} is not a JSON object")
    return payload


def summarize(payload: dict[str, Any], filename: str) -> dict[str, Any]:
    cases = payload.get("cases")
    if not isinstance(cases, list) or not cases:
        raise CompareError(f"{filename} has no cases array")
    counts = {status: 0 for status in _STATUSES}
    by_id: dict[str, dict[str, Any]] = {}
    for case in cases:
        if not isinstance(case, dict):
            raise CompareError(f"{filename} has a case that is not an object")
        case_id = case.get("id")
        status = case.get("status")
        if not isinstance(case_id, str) or not case_id:
            raise CompareError(f"{filename} has a case without an id")
        if status not in counts:
            raise CompareError(f"{filename} case {case_id} has unknown status {status!r}")
        counts[status] += 1
        by_id[case_id] = case
    applicable = counts["pass"] + counts["fail"]
    return {
        "framework": str(payload.get("framework") or filename.removesuffix(".json")),
        "version": str(payload.get("framework_version") or ""),
        "python": str(payload.get("python") or ""),
        "counts": counts,
        "total": len(cases),
        "applicable": applicable,
        "pass_rate": (counts["pass"] / applicable) if applicable else None,
        "cases": by_id,
    }


def case_changes(pinned: dict[str, Any], latest: dict[str, Any]) -> list[dict[str, str]]:
    ids = sorted(set(pinned["cases"]) | set(latest["cases"]))
    changes = []
    for case_id in ids:
        before = pinned["cases"].get(case_id)
        after = latest["cases"].get(case_id)
        if before is None or after is None:
            changes.append(
                {
                    "id": case_id,
                    "pinned_status": "missing" if before is None else str(before.get("status")),
                    "latest_status": "missing" if after is None else str(after.get("status")),
                    "pinned_error": "" if before is None else str(before.get("error") or ""),
                    "latest_error": "" if after is None else str(after.get("error") or ""),
                }
            )
            continue
        if before.get("status") != after.get("status") or (before.get("error") or "") != (
            after.get("error") or ""
        ):
            changes.append(
                {
                    "id": case_id,
                    "pinned_status": str(before.get("status")),
                    "latest_status": str(after.get("status")),
                    "pinned_error": str(before.get("error") or ""),
                    "latest_error": str(after.get("error") or ""),
                }
            )
    return changes


def render_comparison() -> str:
    manifest = load_json(_MANIFEST)
    frameworks = manifest.get("frameworks")
    if not isinstance(frameworks, dict):
        raise CompareError("results/latest/manifest.json is missing frameworks")
    rows = []
    changed_failures: list[tuple[str, dict[str, str]]] = []
    could_not_run = []
    for name in _FRAMEWORKS:
        meta = frameworks.get(name)
        if not isinstance(meta, dict):
            raise CompareError(f"results/latest/manifest.json is missing {name}")
        pinned = summarize(load_json(_FROZEN / f"{name}.json"), f"frozen/{name}.json")
        status = str(meta.get("status") or "")
        if status != "ran":
            could_not_run.append((name, meta, pinned))
            rows.append((name, meta, pinned, None, []))
            continue
        latest_path = _LATEST / f"{name}.json"
        latest = summarize(load_json(latest_path), f"latest/{name}.json")
        recorded_latest = str(meta.get("latest_version") or "")
        if latest["version"] != recorded_latest:
            raise CompareError(
                f"{name} latest JSON version {latest['version']!r} "
                f"disagrees with manifest {recorded_latest!r}"
            )
        if pinned["version"] != str(meta.get("pinned_version") or ""):
            raise CompareError(
                f"{name} frozen version {pinned['version']!r} disagrees with manifest pinned version"
            )
        changes = case_changes(pinned, latest)
        rows.append((name, meta, pinned, latest, changes))
        fail_changes = [
            change
            for change in changes
            if change["pinned_status"] == "fail" or change["latest_status"] == "fail"
        ]
        if fail_changes:
            changed_failures.extend((name, change) for change in fail_changes)

    lines = [
        "# Latest-stable rerun versus the frozen published snapshot",
        "",
        "This comparison records a real `toolcompat run` of each scored framework at the",
        "latest stable PyPI release on 2026-12-19. The published snapshot stays in",
        "[`results/frozen/`](../results/frozen/), and the README results table stays frozen.",
        "Verify the published snapshot with `python scripts/freeze_results.py --check`.",
        "Regenerate this document with `python scripts/compare_latest.py --write`.",
        "",
        "Counts below are recomputed from case statuses. Pass rate uses the published",
        "formula `pass / (pass + fail)`. `n/a` and `skipped` stay excluded. The ranking",
        "method is unchanged.",
        "",
        "## Method",
        "",
        f"- ToolCompat {manifest.get('toolcompat_version')}.",
        (
            f"- Latest reruns used Python {manifest.get('python')}. "
            f"The frozen snapshot used Python {manifest.get('published_python')}."
        ),
        (
            f"- {manifest.get('pydantic_policy')} "
            f"Every latest environment resolved pydantic {manifest.get('pydantic_used')}."
        ),
        "- Each framework ran in its own virtual environment because latest dependency pins conflict.",
        "- Companion packages required by the existing adapters used the latest compatible stable release.",
        "- The `langchain` row is scored as `langchain-core`. PyPI `langchain` 1.7.0 is a separate package.",
        "- Adapters, cases, and ranking were not changed for this rerun.",
        "",
        "## Scores",
        "",
        (
            "| Framework | Pinned | Latest | Pinned pass | Pinned fail | Pinned n/a | "
            "Pinned skipped | Latest pass | Latest fail | Latest n/a | Latest skipped |"
        ),
        "| --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |",
    ]
    for name, meta, pinned, latest, _changes in rows:
        latest_version = str(meta.get("latest_version") or "")
        if latest is None:
            lines.append(
                "| {name} | {pinned_ver} | {latest_ver} | {pp} | {pf} | {pn} | {ps} | "
                "could not run | could not run | could not run | could not run |".format(
                    name=name,
                    pinned_ver=pinned["version"],
                    latest_ver=latest_version or "unknown",
                    pp=pinned["counts"]["pass"],
                    pf=pinned["counts"]["fail"],
                    pn=pinned["counts"]["n/a"],
                    ps=pinned["counts"]["skipped"],
                )
            )
            continue
        lines.append(
            (
                "| {name} | {pinned_ver} | {latest_ver} | {pp} | {pf} | {pn} | {ps} | "
                "{lp} | {lf} | {ln} | {ls} |"
            ).format(
                name=name,
                pinned_ver=pinned["version"],
                latest_ver=latest["version"],
                pp=pinned["counts"]["pass"],
                pf=pinned["counts"]["fail"],
                pn=pinned["counts"]["n/a"],
                ps=pinned["counts"]["skipped"],
                lp=latest["counts"]["pass"],
                lf=latest["counts"]["fail"],
                ln=latest["counts"]["n/a"],
                ls=latest["counts"]["skipped"],
            )
        )

    lines.extend(["", "## Failing cases that changed", ""])
    if not changed_failures:
        lines.append("No failing case changed status or error text.")
    else:
        lines.extend(
            [
                "| Framework | Case | Pinned status | Latest status | Pinned error | Latest error |",
                "| --- | --- | --- | --- | --- | --- |",
            ]
        )
        for name, change in changed_failures:
            lines.append(
                "| {name} | `{case}` | {ps} | {ls} | {pe} | {le} |".format(
                    name=name,
                    case=change["id"],
                    ps=change["pinned_status"],
                    ls=change["latest_status"],
                    pe=_cell(change["pinned_error"]),
                    le=_cell(change["latest_error"] or "—"),
                )
            )

    lines.extend(["", "## Frameworks whose case statuses and errors held", ""])
    held = []
    for name, _meta, _pinned, latest, changes in rows:
        if latest is not None and not changes:
            held.append(name)
    if held:
        lines.append(
            "These latest releases reproduced the frozen case statuses and error strings: "
            + ", ".join(f"`{name}`" for name in held)
            + "."
        )
    else:
        lines.append("No latest release reproduced every frozen case status and error string.")

    lines.extend(["", "## Could not install or run", ""])
    if not could_not_run:
        lines.append("Every latest stable framework installed and completed `toolcompat run`.")
    else:
        for name, meta, _pinned in could_not_run:
            reason = str(meta.get("reason") or meta.get("status") or "unknown")
            lines.append(f"- `{name}`: {reason}")

    lines.extend(["", "## Notes from the rerun", ""])
    for name, meta, _pinned, latest, changes in rows:
        notes = meta.get("notes") or []
        if isinstance(notes, list):
            for note in notes:
                lines.append(f"- `{name}`: {note}")
        if latest is not None and changes:
            status_changes = [
                change for change in changes if change["pinned_status"] != change["latest_status"]
            ]
            if status_changes:
                ids = ", ".join(f"`{change['id']}`" for change in status_changes)
                lines.append(f"- `{name}`: case status changed for {ids}.")
    lines.append(
        "- DSPy error and loop observations still include interpreter traceback paths. "
        "Those paths differ from the frozen files because the rerun used a different virtualenv. "
        "Case statuses and scored error strings did not change."
    )
    lines.append(
        "- `n/a` reason strings still name the pinned versions because the adapters were left "
        "unchanged for this comparison."
    )
    lines.append("")
    return "\n".join(lines)


def _cell(value: str) -> str:
    text = value.replace("\n", " ").replace("|", "\\|")
    if len(text) > _ERROR_LIMIT:
        return text[: _ERROR_LIMIT - 1] + "…"
    return text or "—"


if __name__ == "__main__":
    raise SystemExit(main())
