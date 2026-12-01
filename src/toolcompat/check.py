"""Lint one Python callable for tool-schema compatibility.

``toolcompat check module:function`` converts the callable with the reference
oracle and every installed framework, then reports:

- invalid OpenAI (Draft 2020-12), OpenAI strict, Anthropic, or MCP documents
- non-strict schemas that disagree with the reference on property names,
  required names, or JSON types

Frameworks that are not installed are notes. Converters a framework does not
have are notes. The command exits 1 when any installed converter produces an
error, so it can run in CI on the caller's own tools.
"""

from __future__ import annotations

import importlib
import importlib.util
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Literal

from toolcompat.adapters.base import FrameworkAdapter
from toolcompat.adapters.registry import available_frameworks, load_adapter, optional_frameworks
from toolcompat.schema_ops import json_types, resolve_refs
from toolcompat.validators import (
    check_openai_strict,
    validate_anthropic_tool,
    validate_json_schema,
    validate_mcp_tool,
)

Severity = Literal["error", "note"]


@dataclass(frozen=True)
class Finding:
    framework: str
    surface: str
    severity: Severity
    message: str


def load_callable(target: str) -> Any:
    """Import ``module:func`` or ``path.py:func``."""
    if ":" not in target:
        raise ValueError(f"expected module:function, got {target!r}")
    module_part, qualname = target.split(":", 1)
    if not qualname:
        raise ValueError(f"expected module:function, got {target!r}")
    module = _import_module(module_part)
    obj: Any = module
    for part in qualname.split("."):
        if not part:
            raise ValueError(f"empty attribute in {target!r}")
        try:
            obj = getattr(obj, part)
        except AttributeError as exc:
            raise ValueError(f"{module_part!r} has no attribute {qualname!r}") from exc
    if not callable(obj):
        raise TypeError(f"{target} resolved to {type(obj).__name__}, which is not callable")
    return obj


def lint_callable(fn: Any, adapters: list[FrameworkAdapter] | None = None) -> list[Finding]:
    selected = adapters if adapters is not None else [load_adapter(name) for name in available_frameworks()]
    reference = next((adapter for adapter in selected if adapter.name == "reference"), None)
    findings: list[Finding] = []
    reference_shape: tuple[set[str], set[str], dict[str, tuple[str, ...]]] | None = None
    if reference is not None:
        reference_shape = _openai_shape(reference, fn, strict=False, findings=findings)
        _openai_shape(reference, fn, strict=True, findings=findings)
        _provider(reference, fn, "anthropic", findings)
        _provider(reference, fn, "mcp", findings)
    installed = {adapter.name for adapter in selected}
    for name in optional_frameworks():
        if name not in installed:
            findings.append(Finding(name, "install", "note", "extra is not installed"))
    for adapter in selected:
        if adapter.name == "reference":
            continue
        shape = _openai_shape(adapter, fn, strict=False, findings=findings)
        _openai_shape(adapter, fn, strict=True, findings=findings)
        _provider(adapter, fn, "anthropic", findings)
        _provider(adapter, fn, "mcp", findings)
        if reference_shape is not None and shape is not None:
            findings.extend(_compare(adapter.name, reference_shape, shape))
    return findings


def format_findings(target: str, findings: list[Finding]) -> str:
    errors = [item for item in findings if item.severity == "error"]
    lines = [
        f"{target}: {len(errors)} error(s), {len(findings) - len(errors)} note(s)",
        f"{'framework':<16} {'surface':<16} {'status':<6} message",
    ]
    for item in findings:
        status = "FAIL" if item.severity == "error" else "note"
        lines.append(f"{item.framework:<16} {item.surface:<16} {status:<6} {item.message}")
    return "\n".join(lines)


def _import_module(module_part: str) -> Any:
    path = Path(module_part)
    if path.suffix == ".py":
        if not path.is_file():
            raise ValueError(f"file not found: {path}")
        sys.path.insert(0, str(path.parent.resolve()))
        spec = importlib.util.spec_from_file_location(path.stem, path.resolve())
        if spec is None or spec.loader is None:
            raise ValueError(f"could not import {path}")
        module = importlib.util.module_from_spec(spec)
        sys.modules[spec.name] = module
        spec.loader.exec_module(module)
        return module
    sys.path.insert(0, str(Path.cwd()))
    return importlib.import_module(module_part)


def _openai_shape(
    adapter: FrameworkAdapter,
    fn: Any,
    *,
    strict: bool,
    findings: list[Finding],
) -> tuple[set[str], set[str], dict[str, tuple[str, ...]]] | None:
    surface = "openai-strict" if strict else "openai"
    try:
        schema = adapter.to_openai_schema(fn, strict=strict)
    except Exception as exc:
        findings.append(Finding(adapter.name, surface, "error", f"{type(exc).__name__}: {exc}"))
        return None
    parameters = _parameters(schema)
    if parameters is None:
        findings.append(Finding(adapter.name, surface, "error", "schema has no function.parameters object"))
        return None
    checker = check_openai_strict if strict else validate_json_schema
    problems = checker(parameters)
    if problems:
        findings.append(Finding(adapter.name, surface, "error", "; ".join(problems)))
    else:
        findings.append(Finding(adapter.name, surface, "note", "valid"))
    if strict:
        return None
    return _shape(parameters)


def _provider(adapter: FrameworkAdapter, fn: Any, surface: str, findings: list[Finding]) -> None:
    method = adapter.to_anthropic_schema if surface == "anthropic" else adapter.to_mcp_schema
    try:
        document = method(fn)
    except Exception as exc:
        findings.append(Finding(adapter.name, surface, "error", f"{type(exc).__name__}: {exc}"))
        return
    if document is None:
        reason = adapter.anthropic_unavailable if surface == "anthropic" else adapter.mcp_unavailable
        findings.append(Finding(adapter.name, surface, "note", reason or "converter is not implemented"))
        return
    problems = validate_anthropic_tool(document) if surface == "anthropic" else validate_mcp_tool(document)
    if problems:
        findings.append(Finding(adapter.name, surface, "error", "; ".join(problems)))
    else:
        findings.append(Finding(adapter.name, surface, "note", "valid"))


def _parameters(schema: Any) -> dict[str, Any] | None:
    if not isinstance(schema, dict):
        return None
    function = schema.get("function")
    if not isinstance(function, dict):
        return None
    parameters = function.get("parameters")
    if not isinstance(parameters, dict):
        return None
    return parameters


def _shape(parameters: dict[str, Any]) -> tuple[set[str], set[str], dict[str, tuple[str, ...]]]:
    resolved = resolve_refs(parameters)
    properties = resolved.get("properties") if isinstance(resolved.get("properties"), dict) else {}
    required = {item for item in (resolved.get("required") or []) if isinstance(item, str)}
    types = {name: tuple(sorted(json_types(schema))) for name, schema in properties.items()}
    return set(properties), required, types


def _compare(
    framework: str,
    reference: tuple[set[str], set[str], dict[str, tuple[str, ...]]],
    observed: tuple[set[str], set[str], dict[str, tuple[str, ...]]],
) -> list[Finding]:
    ref_names, ref_required, ref_types = reference
    names, required, types = observed
    findings: list[Finding] = []
    missing = sorted(ref_names - names)
    extra = sorted(names - ref_names)
    if missing or extra:
        findings.append(
            Finding(
                framework,
                "openai-diff",
                "error",
                f"properties missing {missing or '[]'}, unexpected {extra or '[]'}",
            )
        )
    required_missing = sorted(ref_required - required)
    required_extra = sorted(required - ref_required)
    if required_missing or required_extra:
        findings.append(
            Finding(
                framework,
                "openai-diff",
                "error",
                f"required missing {required_missing or '[]'}, extra {required_extra or '[]'}",
            )
        )
    for name in sorted(ref_names & names):
        if ref_types.get(name) != types.get(name):
            findings.append(
                Finding(
                    framework,
                    "openai-diff",
                    "error",
                    f"{name}: types {list(types.get(name) or ())}, "
                    f"reference {list(ref_types.get(name) or ())}",
                )
            )
    return findings
