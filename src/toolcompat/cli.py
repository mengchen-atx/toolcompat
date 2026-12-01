"""``toolcompat run`` writes per-framework JSON and prints a summary table."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from toolcompat.adapters.registry import (
    FrameworkUnavailableError,
    UnknownFrameworkError,
    available_frameworks,
    load_adapter,
    optional_frameworks,
)
from toolcompat.check import format_findings, lint_callable, load_callable
from toolcompat.reporting import format_report
from toolcompat.runner import run_adapter


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="toolcompat")
    subparsers = parser.add_subparsers(dest="command", required=True)
    run = subparsers.add_parser("run", help="score one or all installed frameworks")
    run.add_argument(
        "--framework",
        help="Framework name. Defaults to every installed adapter.",
    )
    run.add_argument("--out", default="results", help="directory for per-framework JSON")
    check = subparsers.add_parser("check", help="lint your own function for tool-schema compatibility")
    check.add_argument("target", nargs="+", help="module:function or path.py:function")
    args = parser.parse_args(argv)
    if args.command == "run":
        return _run(args.framework, Path(args.out))
    if args.command == "check":
        return _check(args.target)
    return 2


def _check(targets: list[str]) -> int:
    exit_code = 0
    for target in targets:
        try:
            fn = load_callable(target)
        except (ImportError, ModuleNotFoundError, ValueError, TypeError, OSError) as exc:
            print(f"{target}: {exc}", file=sys.stderr)
            return 2
        findings = lint_callable(fn)
        print(format_findings(target, findings))
        if any(item.severity == "error" for item in findings):
            exit_code = 1
    return exit_code


def _run(framework: str | None, out_dir: Path) -> int:
    if framework:
        names = [framework]
    else:
        names = available_frameworks()
        missing = [name for name in optional_frameworks() if name not in names]
        for name in missing:
            print(f"{name} extra is not installed; skipping", file=sys.stderr)
    out_dir.mkdir(parents=True, exist_ok=True)
    exit_code = 0
    for name in names:
        try:
            adapter = load_adapter(name)
        except UnknownFrameworkError as exc:
            print(str(exc), file=sys.stderr)
            return 2
        except FrameworkUnavailableError as exc:
            print(str(exc), file=sys.stderr)
            return 2
        report = run_adapter(adapter)
        path = out_dir / f"{adapter.name}.json"
        path.write_text(json.dumps(report.to_dict(), indent=2) + "\n", encoding="utf-8")
        print(format_report(report))
        print(f"wrote {path}")
    return exit_code
