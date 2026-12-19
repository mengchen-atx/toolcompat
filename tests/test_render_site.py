"""The leaderboard site may only echo committed JSON and FINDINGS.md."""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[1]
_SPEC = importlib.util.spec_from_file_location("render_site", _ROOT / "scripts" / "render_site.py")
assert _SPEC is not None and _SPEC.loader is not None
_SITE = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(_SITE)


def _write_report(directory: Path, framework: str, cases: list[dict], version: str = "1.0.0") -> None:
    counts = {"pass": 0, "fail": 0, "n/a": 0, "skipped": 0}
    for case in cases:
        counts[case["status"]] += 1
    payload = {
        "framework": framework,
        "framework_version": version,
        "python": "3.12.0",
        "toolcompat_version": "0.2.0",
        "generated_at": "2026-12-13T00:00:00+00:00",
        "summary": {**counts, "total": len(cases)},
        "cases": cases,
    }
    (directory / f"{framework}.json").write_text(json.dumps(payload), encoding="utf-8")


def test_site_counts_match_committed_json(tmp_path: Path) -> None:
    out = tmp_path / "site"
    reports = _SITE.load_reports(_ROOT / "results")
    findings_text = (_ROOT / "FINDINGS.md").read_text(encoding="utf-8")
    findings = _SITE.parse_findings(findings_text)
    _SITE.check_findings_cover_failures(reports, findings)
    _SITE.check_readme_matches(
        reports, (_ROOT / "README.md").read_text(encoding="utf-8"), _ROOT / "README.md"
    )
    _SITE.write_site(out, reports, findings_text, findings)

    scores = json.loads((out / "scores.json").read_text(encoding="utf-8"))
    html = (out / "index.html").read_text(encoding="utf-8")
    findings_html = (out / "findings.html").read_text(encoding="utf-8")
    by_name = {item["framework"]: item for item in scores["frameworks"]}

    for path in sorted((_ROOT / "results").glob("*.json")):
        payload = json.loads(path.read_text(encoding="utf-8"))
        counts = {"pass": 0, "fail": 0, "n/a": 0, "skipped": 0}
        for case in payload["cases"]:
            counts[case["status"]] += 1
        row = by_name[payload["framework"]]
        assert row["version"] == payload["framework_version"]
        assert row["pass"] == counts["pass"]
        assert row["fail"] == counts["fail"]
        assert row["n/a"] == counts["n/a"]
        assert row["skipped"] == counts["skipped"]
        applicable = counts["pass"] + counts["fail"]
        assert row["applicable"] == applicable
        assert row["pass_rate"] == counts["pass"] / applicable
        marker = (
            f'data-framework="{payload["framework"]}" data-version="{payload["framework_version"]}" '
            f'data-python="{payload["python"]}" data-pass="{counts["pass"]}" data-fail="{counts["fail"]}" '
            f'data-na="{counts["n/a"]}" data-skipped="{counts["skipped"]}" '
            f'data-total="{len(payload["cases"])}" '
            f'data-applicable="{applicable}"'
        )
        assert marker in html
        for case in payload["cases"]:
            cell = (
                f'data-framework="{payload["framework"]}" data-case="{case["id"]}" '
                f'data-status="{case["status"]}"'
            )
            assert cell in html
            if case["status"] == "fail" and payload["framework"] != "reference":
                href = f"findings.html#finding-{payload['framework']}-{case['id']}"
                assert href in html
                assert f'id="finding-{payload["framework"]}-{case["id"]}"' in findings_html

    assert "pass rate = pass / (pass + fail)" in html.lower() or "Pass rate = pass / (pass + fail)" in html
    assert "spec oracle, not scored" in html
    assert "cdn." not in html.lower()
    assert "https://" not in (out / "styles.css").read_text(encoding="utf-8")
    assert "Model | None = None" in findings_html
    assert "str | None" in findings_html


def test_readme_mismatch_stops_the_build(tmp_path: Path) -> None:
    results = tmp_path / "results"
    results.mkdir()
    _write_report(
        results,
        "reference",
        [{"id": "sig_ok", "category": "signature", "status": "pass", "error": None, "spec": "ok"}],
        version="0.2.0",
    )
    reports = _SITE.load_reports(results)
    readme = (
        "<!-- toolcompat:results:start -->\n"
        "| Framework | Version | Python | Pass | Fail | n/a | Skipped | Total |\n"
        "| --- | --- | --- | ---: | ---: | ---: | ---: | ---: |\n"
        "| reference | 0.2.0 | 3.12.0 | 0 | 1 | 0 | 0 | 1 |\n"
        "<!-- toolcompat:results:end -->\n"
    )
    try:
        _SITE.check_readme_matches(reports, readme, tmp_path / "README.md")
    except _SITE.SiteError as exc:
        assert "disagrees with results JSON" in str(exc)
    else:
        raise AssertionError("expected README mismatch to stop the build")


def test_findings_must_cover_every_failure(tmp_path: Path) -> None:
    results = tmp_path / "results"
    results.mkdir()
    _write_report(
        results,
        "example",
        [{"id": "sig_bad", "category": "signature", "status": "fail", "error": "nope", "spec": "x"}],
    )
    reports = _SITE.load_reports(results)
    try:
        _SITE.check_findings_cover_failures(reports, {})
    except _SITE.SiteError as exc:
        assert "example sig_bad" in str(exc)
    else:
        raise AssertionError("expected missing findings to stop the build")
