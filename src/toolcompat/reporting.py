"""Plain-text summary for the CLI."""

from __future__ import annotations

from toolcompat.models import summarize
from toolcompat.runner import FrameworkReport


def format_report(report: FrameworkReport) -> str:
    summary = summarize(report.results)
    header = f"{'framework':<16} {'version':<16} {'pass':>5} {'fail':>5} {'n/a':>5} {'skip':>5} {'total':>5}"
    row = (
        f"{report.framework:<16} {report.framework_version:<16} {summary['pass']:>5} "
        f"{summary['fail']:>5} {summary['n/a']:>5} {summary['skipped']:>5} {summary['total']:>5}"
    )
    lines = [header, row]
    failures = [result for result in report.results if result.status == "fail"]
    if failures:
        lines.append("")
        lines.append("failures:")
        for result in failures:
            lines.append(f"  {result.id} [{result.category}] {result.error}")
    skipped = [result for result in report.results if result.status == "skipped"]
    if skipped:
        lines.append("")
        lines.append(f"skipped: {', '.join(result.id for result in skipped)}")
    return "\n".join(lines)
