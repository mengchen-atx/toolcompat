#!/usr/bin/env python3
"""Build the static ToolCompat leaderboard from committed results.

Every score is recomputed from ``results/*.json``. The script does not invent
frameworks, cases, or counts. If ``README.md`` is present and its generated
results table disagrees with the JSON, the script exits rather than picking
one source.

Usage:
    python scripts/render_site.py results FINDINGS.md _site
    python scripts/render_site.py results FINDINGS.md _site README.md
"""

from __future__ import annotations

import html
import json
import re
import sys
from pathlib import Path
from typing import Any

_STATUSES = ("pass", "fail", "n/a", "skipped")
_CATEGORY_ORDER = ("signature", "schema_validity", "loop", "error_feedback")
_STATUS_LABEL = {"pass": "pass", "fail": "fail", "n/a": "n/a", "skipped": "skipped"}
_STATUS_SHORT = {"pass": "P", "fail": "F", "n/a": "n/a", "skipped": "S"}
_REPO = "https://github.com/mengchen-atx/toolcompat"
_PAGES = "https://mengchen-atx.github.io/toolcompat/"
_README_START = "<!-- toolcompat:results:start -->"
_README_END = "<!-- toolcompat:results:end -->"
_FINDING_HEADING = re.compile(r"^### `([^`]+)` `([^`]+)`\s*$")
_TABLE_ROW = re.compile(
    r"^\| (?P<framework>[^|]+) \| (?P<version>[^|]+) \| (?P<python>[^|]+) \| "
    r"(?P<pass>\d+) \| (?P<fail>\d+) \| (?P<na>\d+) \| (?P<skipped>\d+) \| (?P<total>\d+) \|$"
)


def main(argv: list[str] | None = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    if len(args) not in {3, 4}:
        print(
            "usage: render_site.py RESULTS_DIR FINDINGS.md OUT_DIR [README.md]",
            file=sys.stderr,
        )
        return 2
    results_dir = Path(args[0])
    findings_path = Path(args[1])
    out_dir = Path(args[2])
    readme_path = Path(args[3]) if len(args) == 4 else None
    try:
        reports = load_reports(results_dir)
        findings_text = findings_path.read_text(encoding="utf-8")
        findings = parse_findings(findings_text)
        check_findings_cover_failures(reports, findings)
        if readme_path is not None:
            check_readme_matches(reports, readme_path.read_text(encoding="utf-8"), readme_path)
    except SiteError as exc:
        print(str(exc), file=sys.stderr)
        return 2
    write_site(out_dir, reports, findings_text, findings)
    return 0


class SiteError(Exception):
    """The committed inputs cannot be published as a leaderboard."""


def load_reports(results_dir: Path) -> list[dict[str, Any]]:
    paths = sorted(results_dir.glob("*.json"))
    if not paths:
        raise SiteError(f"{results_dir} has no JSON result files")
    reports = [_normalize(json.loads(path.read_text(encoding="utf-8")), path.name) for path in paths]
    _check_suite_alignment(reports)
    reports.sort(key=_leaderboard_key)
    return reports


def _normalize(payload: dict[str, Any], filename: str) -> dict[str, Any]:
    cases = payload.get("cases")
    if not isinstance(cases, list) or not cases:
        raise SiteError(f"{filename} has no cases array")
    counts = {status: 0 for status in _STATUSES}
    normalized_cases = []
    seen: set[str] = set()
    for case in cases:
        if not isinstance(case, dict):
            raise SiteError(f"{filename} has a case that is not an object")
        case_id = case.get("id")
        status = case.get("status")
        category = case.get("category")
        if not isinstance(case_id, str) or not case_id:
            raise SiteError(f"{filename} has a case without an id")
        if case_id in seen:
            raise SiteError(f"{filename} repeats case {case_id}")
        seen.add(case_id)
        if status not in counts:
            raise SiteError(f"{filename} case {case_id} has unknown status {status!r}")
        if not isinstance(category, str) or not category:
            raise SiteError(f"{filename} case {case_id} has no category")
        counts[status] += 1
        normalized_cases.append(
            {
                "id": case_id,
                "category": category,
                "status": status,
                "error": case.get("error"),
                "spec": case.get("spec") or case.get("description") or "",
            }
        )
    counts["total"] = len(normalized_cases)
    declared = payload.get("summary")
    if isinstance(declared, dict):
        for key in ("pass", "fail", "n/a", "skipped", "total"):
            if key in declared and declared[key] != counts[key]:
                raise SiteError(
                    f"{filename}: summary.{key} is {declared[key]} but cases sum to {counts[key]}"
                )
    applicable = counts["pass"] + counts["fail"]
    framework = str(payload.get("framework") or filename.removesuffix(".json"))
    return {
        "framework": framework,
        "version": str(payload.get("framework_version") or ""),
        "python": str(payload.get("python") or ""),
        "toolcompat_version": str(payload.get("toolcompat_version") or ""),
        "generated_at": str(payload.get("generated_at") or ""),
        "counts": counts,
        "applicable": applicable,
        "pass_rate": (counts["pass"] / applicable) if applicable else None,
        "cases": normalized_cases,
        "oracle": framework == "reference",
    }


def _check_suite_alignment(reports: list[dict[str, Any]]) -> None:
    baseline = [(case["id"], case["category"]) for case in reports[0]["cases"]]
    for report in reports[1:]:
        current = [(case["id"], case["category"]) for case in report["cases"]]
        if current != baseline:
            raise SiteError(
                f"{report['framework']} cases do not match {reports[0]['framework']}: "
                "the leaderboard requires one shared suite"
            )


def _leaderboard_key(report: dict[str, Any]) -> tuple:
    rate = report["pass_rate"]
    # Oracle stays first. Scored frameworks sort by pass rate, then name.
    return (
        0 if report["oracle"] else 1,
        0.0 if rate is None else -rate,
        report["framework"],
    )


def parse_findings(text: str) -> dict[tuple[str, str], dict[str, str]]:
    findings: dict[tuple[str, str], dict[str, str]] = {}
    current: tuple[str, str] | None = None
    block: list[str] = []

    def flush() -> None:
        if current is None:
            return
        body = "\n".join(block).strip()
        findings[current] = {"body": body, "anchor": finding_anchor(*current)}

    for line in text.splitlines():
        match = _FINDING_HEADING.match(line)
        if match:
            flush()
            current = (match.group(1), match.group(2))
            block = []
            continue
        if current is not None and line.startswith("## "):
            flush()
            current = None
            block = []
            continue
        if current is not None:
            block.append(line)
    flush()
    return findings


def finding_anchor(framework: str, case_id: str) -> str:
    return f"finding-{framework}-{case_id}"


def check_findings_cover_failures(
    reports: list[dict[str, Any]], findings: dict[tuple[str, str], dict[str, str]]
) -> None:
    missing = []
    expected = set()
    for report in reports:
        if report["oracle"]:
            continue
        for case in report["cases"]:
            if case["status"] != "fail":
                continue
            key = (report["framework"], case["id"])
            expected.add(key)
            if key not in findings:
                missing.append(f"{report['framework']} {case['id']}")
    extra = sorted(
        f"{framework} {case_id}" for framework, case_id in findings if (framework, case_id) not in expected
    )
    if missing or extra:
        parts = []
        if missing:
            parts.append("FINDINGS.md is missing failure explanations: " + ", ".join(missing))
        if extra:
            parts.append("FINDINGS.md has explanations with no matching JSON failure: " + ", ".join(extra))
        raise SiteError("; ".join(parts))


def check_readme_matches(reports: list[dict[str, Any]], readme: str, path: Path) -> None:
    if _README_START not in readme or _README_END not in readme:
        raise SiteError(f"{path} is missing {_README_START} markers")
    block = readme.split(_README_START, 1)[1].split(_README_END, 1)[0]
    rows = []
    for line in block.splitlines():
        match = _TABLE_ROW.match(line.strip())
        if match:
            rows.append(match.groupdict())
    if not rows:
        raise SiteError(f"{path} has no generated results table to compare with the JSON")
    by_name = {report["framework"]: report for report in reports}
    readme_names = [row["framework"].strip() for row in rows]
    json_names = [
        report["framework"]
        for report in sorted(reports, key=lambda item: (not item["oracle"], item["framework"]))
    ]
    # README lists reference first, then alphabetical framework names.
    if readme_names != json_names:
        raise SiteError(f"{path} frameworks {readme_names} disagree with results JSON {json_names}")
    mismatches = []
    for row in rows:
        report = by_name[row["framework"].strip()]
        counts = report["counts"]
        observed = {
            "version": report["version"],
            "python": report["python"],
            "pass": str(counts["pass"]),
            "fail": str(counts["fail"]),
            "n/a": str(counts["n/a"]),
            "skipped": str(counts["skipped"]),
            "total": str(counts["total"]),
        }
        claimed = {
            "version": row["version"].strip(),
            "python": row["python"].strip(),
            "pass": row["pass"],
            "fail": row["fail"],
            "n/a": row["na"],
            "skipped": row["skipped"],
            "total": row["total"],
        }
        if claimed != observed:
            mismatches.append(f"{report['framework']}: README {claimed} vs JSON {observed}")
    if mismatches:
        raise SiteError(
            f"{path} disagrees with results JSON; refusing to publish a leaderboard:\n"
            + "\n".join(mismatches)
        )


def write_site(
    out_dir: Path,
    reports: list[dict[str, Any]],
    findings_text: str,
    findings: dict[tuple[str, str], dict[str, str]],
) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "styles.css").write_text(_CSS, encoding="utf-8")
    (out_dir / "index.html").write_text(render_index(reports), encoding="utf-8")
    (out_dir / "findings.html").write_text(render_findings_page(findings_text, findings), encoding="utf-8")
    (out_dir / "scores.json").write_text(
        json.dumps(scores_payload(reports), indent=2) + "\n", encoding="utf-8"
    )
    (out_dir / ".nojekyll").write_text("", encoding="utf-8")


def scores_payload(reports: list[dict[str, Any]]) -> dict[str, Any]:
    return {
        "formula": "pass_rate = pass / (pass + fail)",
        "applicable": "pass + fail; n/a and skipped are excluded",
        "frameworks": [
            {
                "framework": report["framework"],
                "version": report["version"],
                "python": report["python"],
                "oracle": report["oracle"],
                "pass": report["counts"]["pass"],
                "fail": report["counts"]["fail"],
                "n/a": report["counts"]["n/a"],
                "skipped": report["counts"]["skipped"],
                "total": report["counts"]["total"],
                "applicable": report["applicable"],
                "pass_rate": report["pass_rate"],
                "cases": [
                    {"id": case["id"], "category": case["category"], "status": case["status"]}
                    for case in report["cases"]
                ],
            }
            for report in reports
        ],
    }


def render_index(reports: list[dict[str, Any]]) -> str:
    python_versions = sorted({report["python"] for report in reports if report["python"]})
    toolcompat_versions = sorted(
        {report["toolcompat_version"] for report in reports if report["toolcompat_version"]}
    )
    case_count = reports[0]["counts"]["total"]
    scored = [report for report in reports if not report["oracle"]]
    body = "\n".join(
        [
            _header("leaderboard"),
            "<main>",
            '<section class="hero">',
            "<h1>ToolCompat leaderboard</h1>",
            '<p class="lede">Deterministic scores for agent-framework tool schemas and '
            "tool-loop reliability. No model calls and no API key.</p>",
            f'<p class="meta">{len(scored)} frameworks · {case_count} cases · '
            f"ToolCompat {_escape(', '.join(toolcompat_versions) or 'unknown')} · "
            f"Python {_escape(', '.join(python_versions) or 'unknown')}</p>",
            "</section>",
            _leaderboard_section(reports),
            _grid_section(reports),
            _methodology_section(reports),
            "</main>",
            _footer(),
        ]
    )
    return _document("ToolCompat leaderboard", body)


def _leaderboard_section(reports: list[dict[str, Any]]) -> str:
    rows = []
    rank = 0
    previous_rate: float | None = None
    scored_seen = 0
    for report in reports:
        counts = report["counts"]
        rate = report["pass_rate"]
        if report["oracle"]:
            rank_cell = "—"
            row_class = "oracle"
            name = f'{_escape(report["framework"])} <span class="badge">spec oracle, not scored</span>'
        else:
            scored_seen += 1
            if previous_rate is None or rate != previous_rate:
                rank = scored_seen
                previous_rate = rate
            rank_cell = str(rank)
            row_class = "scored"
            name = _escape(report["framework"])
        rows.append(
            '<tr class="{row_class}" data-framework="{framework}" data-version="{version}" '
            'data-python="{python}" data-pass="{pass_}" data-fail="{fail}" data-na="{na}" '
            'data-skipped="{skipped}" data-total="{total}" data-applicable="{applicable}" '
            'data-pass-rate="{rate}">'
            "<td>{rank}</td>"
            '<td class="name">{name}</td>'
            "<td>{version}</td>"
            '<td class="num">{pass_}</td>'
            '<td class="num">{fail}</td>'
            '<td class="num">{na}</td>'
            '<td class="num">{skipped}</td>'
            '<td class="num">{applicable}</td>'
            '<td class="rate">{rate_label}<span class="bar" style="--rate: {rate_pct}"></span></td>'
            "</tr>".format(
                row_class=row_class,
                framework=_escape(report["framework"]),
                version=_escape(report["version"]),
                python=_escape(report["python"]),
                pass_=counts["pass"],
                fail=counts["fail"],
                na=counts["n/a"],
                skipped=counts["skipped"],
                total=counts["total"],
                applicable=report["applicable"],
                rate="" if rate is None else f"{rate:.6f}",
                rank=rank_cell,
                name=name,
                rate_label=_rate_label(report),
                rate_pct="0%" if rate is None else f"{rate * 100:.2f}%",
            )
        )
    return "\n".join(
        [
            '<section id="leaderboard">',
            "<h2>Leaderboard</h2>",
            "<p>Pass rate = pass / (pass + fail). Applicable cases are those with status "
            "<code>pass</code> or <code>fail</code>. <code>n/a</code> and <code>skipped</code> "
            "are excluded from the numerator and the denominator. The reference row is the "
            "spec oracle shipped in this repository; it is not an agent framework.</p>",
            '<div class="table-wrap">',
            '<table class="scores">',
            "<thead><tr>"
            "<th>Rank</th><th>Framework</th><th>Version</th>"
            "<th>Pass</th><th>Fail</th><th>n/a</th><th>Skipped</th>"
            "<th>Applicable</th><th>Pass rate</th>"
            "</tr></thead>",
            "<tbody>",
            *rows,
            "</tbody></table></div></section>",
        ]
    )


def _grid_section(reports: list[dict[str, Any]]) -> str:
    categories = _categories(reports[0]["cases"])
    parts = [
        '<section id="grid">',
        "<h2>Per-case results</h2>",
        "<p>Each cell is the status recorded in <code>results/*.json</code>. "
        "A failing cell links to that case's explanation in the findings.</p>",
        '<p class="legend">'
        '<span class="cell pass">P</span> pass '
        '<span class="cell fail">F</span> fail '
        '<span class="cell na">n/a</span> not applicable '
        '<span class="cell skipped">S</span> skipped'
        "</p>",
    ]
    cases_by_id = {case["id"]: case for case in reports[0]["cases"]}
    for category in categories:
        case_ids = [case["id"] for case in reports[0]["cases"] if case["category"] == category]
        header_cells = "".join(
            f'<th scope="col" title="{_escape(cases_by_id[case_id]["spec"])}">'
            f"<span>{_escape(case_id)}</span></th>"
            for case_id in case_ids
        )
        rows = []
        for report in reports:
            by_id = {case["id"]: case for case in report["cases"]}
            cells = []
            for case_id in case_ids:
                case = by_id[case_id]
                cells.append(_grid_cell(report, case))
            row_class = "oracle" if report["oracle"] else "scored"
            rows.append(
                f'<tr class="{row_class}"><th scope="row">{_escape(report["framework"])}</th>'
                + "".join(cells)
                + "</tr>"
            )
        parts.extend(
            [
                f'<h3 id="category-{_escape(category)}">{_escape(category)}</h3>',
                '<div class="table-wrap grid-wrap">',
                '<table class="grid">',
                f'<thead><tr><th scope="col">Framework</th>{header_cells}</tr></thead>',
                "<tbody>",
                *rows,
                "</tbody></table></div>",
            ]
        )
    parts.append("</section>")
    return "\n".join(parts)


def _grid_cell(report: dict[str, Any], case: dict[str, Any]) -> str:
    status = case["status"]
    css = {"pass": "pass", "fail": "fail", "n/a": "na", "skipped": "skipped"}[status]
    label = _STATUS_SHORT[status]
    title = f"{report['framework']} {case['id']}: {status}"
    if case.get("error"):
        title = f"{title}. {case['error']}"
    attrs = (
        f'data-framework="{_escape(report["framework"])}" '
        f'data-case="{_escape(case["id"])}" '
        f'data-status="{_escape(status)}"'
    )
    inner = f'<span class="cell {css}">{_escape(label)}</span>'
    if status == "fail" and not report["oracle"]:
        href = f"findings.html#{finding_anchor(report['framework'], case['id'])}"
        inner = f'<a href="{_escape(href)}" title="{_escape(title)}">{inner}</a>'
    else:
        inner = f'<span title="{_escape(title)}">{inner}</span>'
    return f"<td {attrs}>{inner}</td>"


def _methodology_section(reports: list[dict[str, Any]]) -> str:
    version_items = []
    for report in sorted(reports, key=lambda item: (not item["oracle"], item["framework"])):
        role = "spec oracle" if report["oracle"] else "framework"
        version_items.append(
            f"<li><code>{_escape(report['framework'])}</code> {_escape(report['version'])} ({role})</li>"
        )
    python_versions = sorted({report["python"] for report in reports if report["python"]})
    generated = sorted({report["generated_at"] for report in reports if report["generated_at"]})
    return "\n".join(
        [
            '<section id="methodology">',
            "<h2>Methodology</h2>",
            "<p>ToolCompat scores agent frameworks, not models. Each case sends the same "
            "Python function through a framework's public conversion and tool-execution APIs "
            "and records whether the emitted schema or the tool loop matches the spec.</p>",
            "<ul>",
            "<li><strong>Schema correctness.</strong> Non-strict Chat Completions parameters, "
            "plus OpenAI strict mode, Draft 2020-12, Anthropic <code>input_schema</code>, and "
            "MCP <code>inputSchema</code> when the framework emits those documents.</li>",
            "<li><strong>Tool-loop reliability.</strong> A scripted model emits an unknown tool, "
            "an invented argument, a missing argument, a wrong type, malformed JSON, an oversized "
            "result, parallel calls, or a tool that raises. The framework must surface an "
            "actionable error, or deliver the full result, without calling a function that "
            "should have been rejected.</li>",
            "<li><strong>Deterministic runs.</strong> There is no model call, no API key, and "
            "no token cost. The same checkout produces the same JSON.</li>",
            "<li><strong>Statuses.</strong> <code>pass</code> and <code>fail</code> are scored. "
            "<code>n/a</code> means the framework has no such API. <code>skipped</code> means "
            "the adapter's loop hook is still a TODO. Neither <code>n/a</code> nor "
            "<code>skipped</code> counts as a pass.</li>",
            "</ul>",
            "<h3>Versions in these results</h3>",
            f"<p>Python {_escape(', '.join(python_versions) or 'unknown')}. "
            "Framework pins are recorded in each JSON file:</p>",
            "<ul>",
            *version_items,
            "</ul>",
            f"<p>Result timestamps in the JSON: {_escape(', '.join(generated) or 'not recorded')}.</p>",
            "<h3>Reproduce</h3>",
            "<p>Rebuild this page from the committed JSON with one command:</p>",
            "<pre><code>python scripts/render_site.py results FINDINGS.md _site README.md</code></pre>",
            "<p>Re-run the reference oracle with one command after installing the package:</p>",
            "<pre><code>toolcompat run --framework reference --out results/</code></pre>",
            "<p>A full framework row needs that framework's extra, matching CI. Example:</p>",
            '<pre><code>pip install -e ".[dev,langchain]"\n'
            "toolcompat run --framework langchain --out results/</code></pre>",
            f'<p>Source, findings, and the install that works today: <a href="{_REPO}">{_REPO}</a>. '
            f'This site: <a href="{_PAGES}">{_PAGES}</a>.</p>',
            "</section>",
        ]
    )


def render_findings_page(findings_text: str, findings: dict[tuple[str, str], dict[str, str]]) -> str:
    body = "\n".join(
        [
            _header("findings"),
            "<main>",
            '<section class="hero">',
            "<h1>Findings</h1>",
            '<p class="lede">Each failing case below is copied from FINDINGS.md, which is '
            "generated from the committed JSON. Failures are candidate upstream issues. "
            "This repository does not file those issues.</p>",
            "</section>",
            '<article class="findings">',
            _findings_html(findings_text, findings),
            "</article>",
            "</main>",
            _footer(),
        ]
    )
    return _document("ToolCompat findings", body)


def _findings_html(text: str, findings: dict[tuple[str, str], dict[str, str]]) -> str:
    lines = text.splitlines()
    out: list[str] = []
    i = 0
    while i < len(lines):
        line = lines[i]
        heading = _FINDING_HEADING.match(line)
        if heading:
            framework, case_id = heading.group(1), heading.group(2)
            anchor = findings[(framework, case_id)]["anchor"]
            out.append(
                f'<h3 id="{_escape(anchor)}"><code>{_escape(framework)}</code> '
                f"<code>{_escape(case_id)}</code></h3>"
            )
            i += 1
            continue
        if line.startswith("# "):
            out.append(f"<h1>{_inline(line[2:])}</h1>")
            i += 1
            continue
        if line.startswith("## "):
            slug = _slug(line[3:])
            out.append(f'<h2 id="{_escape(slug)}">{_inline(line[3:])}</h2>')
            i += 1
            continue
        if line.startswith("```"):
            fence = []
            i += 1
            while i < len(lines) and not lines[i].startswith("```"):
                fence.append(lines[i])
                i += 1
            i += 1
            out.append("<pre><code>" + _escape("\n".join(fence)) + "</code></pre>")
            continue
        if line.startswith("| ") and i + 1 < len(lines) and re.match(r"^\|[-: |]+\|$", lines[i + 1]):
            table = [line]
            i += 1
            table.append(lines[i])
            i += 1
            while i < len(lines) and lines[i].startswith("| "):
                table.append(lines[i])
                i += 1
            out.append(_table_html(table))
            continue
        if line.startswith("- "):
            items = []
            while i < len(lines) and lines[i].startswith("- "):
                items.append(f"<li>{_inline(lines[i][2:])}</li>")
                i += 1
            out.append("<ul>" + "".join(items) + "</ul>")
            continue
        if not line.strip():
            i += 1
            continue
        para = [line]
        i += 1
        while i < len(lines) and lines[i].strip() and not _is_block_start(lines[i]):
            para.append(lines[i])
            i += 1
        out.append("<p>" + _inline(" ".join(para)) + "</p>")
    return "\n".join(out)


def _is_block_start(line: str) -> bool:
    return bool(
        line.startswith("#")
        or line.startswith("```")
        or line.startswith("| ")
        or line.startswith("- ")
        or _FINDING_HEADING.match(line)
    )


def _table_html(rows: list[str]) -> str:
    def cells(line: str, expected: int | None = None) -> list[str]:
        raw = [cell.strip() for cell in line.strip().strip("|").split("|")]
        if expected is None or len(raw) <= expected:
            return raw
        # FINDINGS.md root-cause rows can contain an unescaped pipe, as in
        # `Model | None`. Keep the first and last columns and rejoin the middle.
        tail = expected - 2
        middle = " | ".join(raw[1 : len(raw) - tail])
        return [raw[0], middle, *raw[len(raw) - tail :]]

    header = cells(rows[0])
    body_rows = [cells(row, expected=len(header)) for row in rows[2:]]
    thead = "".join(f"<th>{_inline(cell)}</th>" for cell in header)
    body = []
    for row in body_rows:
        body.append("<tr>" + "".join(f"<td>{_inline(cell)}</td>" for cell in row) + "</tr>")
    return (
        '<div class="table-wrap"><table class="findings-table"><thead><tr>'
        + thead
        + "</tr></thead><tbody>"
        + "".join(body)
        + "</tbody></table></div>"
    )


def _inline(text: str) -> str:
    escaped = _escape(text)
    escaped = re.sub(r"`([^`]+)`", r"<code>\1</code>", escaped)
    escaped = re.sub(r"\*\*([^*]+)\*\*", r"<strong>\1</strong>", escaped)
    return escaped


def _slug(text: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")
    return slug or "section"


def _categories(cases: list[dict[str, Any]]) -> list[str]:
    present = []
    for category in _CATEGORY_ORDER:
        if any(case["category"] == category for case in cases):
            present.append(category)
    extras = sorted({case["category"] for case in cases if case["category"] not in _CATEGORY_ORDER})
    return present + extras


def _rate_label(report: dict[str, Any]) -> str:
    rate = report["pass_rate"]
    if rate is None:
        return "n/a"
    counts = report["counts"]
    return f"{rate * 100:.1f}% ({counts['pass']}/{report['applicable']})"


def _header(active: str) -> str:
    def link(href: str, name: str, key: str) -> str:
        current = ' aria-current="page"' if active == key else ""
        return f'<a href="{href}"{current}>{name}</a>'

    return (
        '<header class="site">'
        '<a class="brand" href="index.html">ToolCompat</a>'
        "<nav>"
        + link("index.html#leaderboard", "Leaderboard", "leaderboard")
        + '<a href="index.html#grid">Cases</a>'
        + '<a href="index.html#methodology">Methodology</a>'
        + link("findings.html", "Findings", "findings")
        + f'<a href="{_REPO}">GitHub</a>'
        + "</nav></header>"
    )


def _footer() -> str:
    return (
        "<footer>"
        "<p>Scores on this page are generated from committed <code>results/*.json</code>. "
        "They are not typed by hand. The reference oracle is not a scored framework.</p>"
        "</footer>"
    )


def _document(title: str, body: str) -> str:
    return (
        "<!DOCTYPE html>\n"
        '<html lang="en">\n'
        "<head>\n"
        '<meta charset="utf-8">\n'
        '<meta name="viewport" content="width=device-width, initial-scale=1">\n'
        f"<title>{_escape(title)}</title>\n"
        '<link rel="stylesheet" href="styles.css">\n'
        "</head>\n"
        "<body>\n"
        f"{body}\n"
        "</body>\n"
        "</html>\n"
    )


def _escape(value: object) -> str:
    return html.escape(str(value), quote=True)


_CSS = """\
:root {
  --bg: #f6f4ef;
  --paper: #fffdf8;
  --ink: #1c1915;
  --muted: #5c564c;
  --line: #d9d2c5;
  --oracle: #1f4d3a;
  --oracle-bg: #e5f2ea;
  --pass: #1f7a3a;
  --pass-bg: #d9f2e1;
  --fail: #a32020;
  --fail-bg: #f8d6d6;
  --na: #5c564c;
  --na-bg: #ece7dc;
  --skip: #8a5a00;
  --skip-bg: #f8e8c4;
  --link: #0b4f8a;
}
* { box-sizing: border-box; }
html, body { margin: 0; padding: 0; }
body {
  font-family: "Iowan Old Style", "Palatino Linotype", Palatino, "Times New Roman", serif;
  background: var(--bg);
  color: var(--ink);
  line-height: 1.45;
}
a { color: var(--link); }
code, pre, .scores, .grid, nav, .badge, .meta, th, td.num, td.rate {
  font-family: "IBM Plex Sans", "Segoe UI", sans-serif;
}
.site {
  display: flex;
  flex-wrap: wrap;
  gap: 0.75rem 1.25rem;
  align-items: baseline;
  justify-content: space-between;
  padding: 0.9rem 1rem;
  background: var(--paper);
  border-bottom: 1px solid var(--line);
}
.brand {
  font-weight: 700;
  color: var(--ink);
  text-decoration: none;
  font-size: 1.15rem;
}
nav { display: flex; flex-wrap: wrap; gap: 0.75rem; }
nav a { text-decoration: none; }
nav a[aria-current="page"] { font-weight: 700; color: var(--ink); }
main { max-width: 1180px; margin: 0 auto; padding: 1rem; }
.hero h1 { margin: 0.4rem 0; font-size: 1.8rem; }
.lede { font-size: 1.05rem; max-width: 46rem; }
.meta { color: var(--muted); }
h2 { margin-top: 2rem; }
h3 { margin-top: 1.4rem; }
.table-wrap {
  overflow-x: auto;
  background: var(--paper);
  border: 1px solid var(--line);
  border-radius: 8px;
}
table { border-collapse: collapse; width: 100%; }
th, td { padding: 0.45rem 0.55rem; border-bottom: 1px solid var(--line); text-align: left; }
th { font-size: 0.82rem; color: var(--muted); font-weight: 600; }
td.num, th:nth-child(n+4) { text-align: right; }
.scores td.name { white-space: nowrap; }
.scores tr.oracle { background: var(--oracle-bg); }
.scores tr.oracle td.name { color: var(--oracle); font-weight: 700; }
.badge {
  display: inline-block;
  margin-left: 0.35rem;
  padding: 0.05rem 0.4rem;
  border-radius: 999px;
  background: var(--oracle);
  color: white;
  font-size: 0.72rem;
  font-weight: 600;
}
.rate { min-width: 9.5rem; }
.bar {
  display: block;
  height: 0.35rem;
  margin-top: 0.25rem;
  background: linear-gradient(to right, var(--oracle) var(--rate), var(--line) 0);
  border-radius: 99px;
}
.legend { display: flex; flex-wrap: wrap; gap: 0.6rem 1rem; align-items: center; }
.grid { width: max-content; min-width: 100%; }
.grid th, .grid td { text-align: center; padding: 0.28rem; }
.grid th[scope="row"], .grid th[scope="col"]:first-child {
  position: sticky;
  left: 0;
  background: var(--paper);
  text-align: left;
  z-index: 1;
}
.grid tr.oracle th[scope="row"] { background: var(--oracle-bg); color: var(--oracle); }
.grid thead th span {
  display: inline-block;
  writing-mode: vertical-rl;
  transform: rotate(180deg);
  max-height: 14rem;
  white-space: nowrap;
  font-size: 0.72rem;
  font-weight: 600;
  color: var(--ink);
}
.cell {
  display: inline-flex;
  min-width: 1.6rem;
  justify-content: center;
  border-radius: 4px;
  font-size: 0.75rem;
  font-weight: 700;
  padding: 0.12rem 0.2rem;
}
.cell.pass { background: var(--pass-bg); color: var(--pass); }
.cell.fail { background: var(--fail-bg); color: var(--fail); }
.cell.na { background: var(--na-bg); color: var(--na); }
.cell.skipped { background: var(--skip-bg); color: var(--skip); }
.grid a { text-decoration: none; }
.findings { background: var(--paper); border: 1px solid var(--line); border-radius: 8px; padding: 1rem; }
.findings h1 { display: none; }
.findings pre, .methodology pre, pre {
  overflow-x: auto;
  background: #211e1a;
  color: #f6f4ef;
  padding: 0.75rem;
  border-radius: 6px;
}
.findings-table td { vertical-align: top; }
footer { max-width: 1180px; margin: 0 auto; padding: 1rem 1rem 2rem; color: var(--muted); }
@media (max-width: 720px) {
  .hero h1 { font-size: 1.45rem; }
  main { padding: 0.75rem; }
  th, td { padding: 0.4rem 0.4rem; }
  .badge { display: block; margin: 0.2rem 0 0; width: fit-content; }
}
"""


if __name__ == "__main__":
    raise SystemExit(main())
