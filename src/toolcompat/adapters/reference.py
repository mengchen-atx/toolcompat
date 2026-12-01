"""Spec oracle. Not an agent framework; it implements the contract the cases score."""

from __future__ import annotations

import inspect
import json
from enum import Enum
from typing import Any, get_type_hints

from jsonschema.validators import Draft202012Validator
from pydantic import TypeAdapter

from toolcompat import __version__
from toolcompat.adapters.base import FrameworkAdapter
from toolcompat.models import ErrorObservation, LoopCall, LoopObservation
from toolcompat.schema_ops import hoist_defs, summary_and_args, to_strict_schema


class ReferenceAdapter(FrameworkAdapter):
    name = "reference"

    def version(self) -> str:
        return __version__

    def to_openai_schema(self, fn: Any, *, strict: bool = False) -> dict[str, Any]:
        summary, arg_docs = summary_and_args(inspect.getdoc(fn))
        hints = _type_hints(fn)
        signature = inspect.signature(fn)
        properties: dict[str, Any] = {}
        required: list[str] = []
        defs: dict[str, Any] = {}
        additional: Any = False
        for name, parameter in signature.parameters.items():
            if name == "return":
                continue
            hint = hints.get(name, parameter.annotation)
            if parameter.kind is inspect.Parameter.VAR_KEYWORD:
                additional = _annotation_schema(hint, defs)
                continue
            schema = (
                {"type": "array", "items": _annotation_schema(hint, defs)}
                if parameter.kind is inspect.Parameter.VAR_POSITIONAL
                else _annotation_schema(hint, defs)
            )
            if name in arg_docs:
                schema["description"] = arg_docs[name]
            if parameter.default is not inspect.Parameter.empty:
                default = _json_default(parameter.default)
                if default is not _UNSERIALIZABLE:
                    schema["default"] = default
            elif parameter.kind is not inspect.Parameter.VAR_POSITIONAL:
                required.append(name)
            properties[name] = schema
        parameters: dict[str, Any] = {
            "type": "object",
            "properties": properties,
            "required": required,
            "additionalProperties": additional,
        }
        if defs:
            parameters["$defs"] = defs
        if strict:
            parameters = to_strict_schema(parameters)
        function: dict[str, Any] = {
            "name": fn.__name__,
            "description": summary,
            "parameters": parameters,
        }
        if strict:
            function["strict"] = True
        return {"type": "function", "function": function}

    def to_anthropic_schema(self, fn: Any) -> dict[str, Any]:
        function = self.to_openai_schema(fn, strict=False)["function"]
        return {
            "name": function["name"],
            "description": function["description"],
            "input_schema": function["parameters"],
        }

    def to_mcp_schema(self, fn: Any) -> dict[str, Any]:
        function = self.to_openai_schema(fn, strict=False)["function"]
        return {
            "name": function["name"],
            "description": function["description"],
            "inputSchema": function["parameters"],
        }

    def _argument_error(
        self,
        fn: Any,
        arguments: dict[str, Any] | None,
        raw_arguments: str | None,
    ) -> str | None:
        if raw_arguments is not None:
            try:
                json.loads(raw_arguments)
            except json.JSONDecodeError as exc:
                return f"Tool '{fn.__name__}' received invalid JSON arguments: {exc.msg}."
        payload = dict(arguments or {})
        parameters = self.to_openai_schema(fn, strict=False)["function"]["parameters"]
        properties = parameters.get("properties") or {}
        missing = [name for name in parameters.get("required") or [] if name not in payload]
        if missing:
            arg = missing[0]
            return (
                f"Tool '{fn.__name__}' is missing required argument '{arg}'. Expected {arg} to be provided."
            )
        if parameters.get("additionalProperties") is False:
            extra = [name for name in payload if name not in properties]
            if extra:
                return f"Tool '{fn.__name__}' rejected unexpected argument '{extra[0]}'."
        for error in Draft202012Validator(parameters).iter_errors(payload):
            path = list(error.path)
            arg = str(path[0]) if path else fn.__name__
            return (
                f"Tool '{fn.__name__}' argument '{arg}' is invalid: {error.message}. "
                f"Expected {arg} to match its schema."
            )
        return None

    def probe_error(
        self,
        fn: Any,
        arguments: dict[str, Any] | None,
        raw_arguments: str | None,
    ) -> ErrorObservation:
        problem = self._argument_error(fn, arguments, raw_arguments)
        if problem is not None:
            return ErrorObservation(message=problem, returned_to_model=True)
        try:
            fn(**dict(arguments or {}))
        except Exception as exc:
            return ErrorObservation(
                message=f"Tool '{fn.__name__}' raised {type(exc).__name__}: {exc}",
                returned_to_model=True,
                exception_type=type(exc).__name__,
            )
        return ErrorObservation(message="", returned_to_model=True)

    def run_loop(self, tools: list[Any], calls: list[LoopCall]) -> LoopObservation:
        by_name = {fn.__name__: fn for fn in tools}
        messages: list[str] = []
        for call in calls:
            if call.name not in by_name:
                available = ", ".join(sorted(by_name))
                messages.append(f"Unknown tool '{call.name}'. Available tools: {available}.")
                continue
            problem = self._argument_error(by_name[call.name], call.arguments, call.raw_arguments)
            if problem is not None:
                messages.append(problem)
                continue
            try:
                result = by_name[call.name](**dict(call.arguments or {}))
            except Exception as exc:
                messages.append(f"Tool '{call.name}' raised {type(exc).__name__}: {exc}")
                continue
            messages.append(str(result))
        return LoopObservation(
            completed=True,
            returned_to_model=True,
            messages=messages,
            executed=[],
            channel="reference tool loop",
        )


_UNSERIALIZABLE = object()


def _type_hints(fn: Any) -> dict[str, Any]:
    try:
        return dict(get_type_hints(fn, include_extras=True))
    except Exception as exc:
        raise TypeError(f"could not resolve annotations for {fn.__name__}: {exc}") from exc


def _annotation_schema(hint: Any, defs: dict[str, Any]) -> dict[str, Any]:
    if hint is inspect.Parameter.empty or hint is Any:
        return {}
    schema = TypeAdapter(hint).json_schema()
    if not isinstance(schema, dict):
        return {}
    return hoist_defs(schema, defs)


def _json_default(value: Any) -> Any:
    if isinstance(value, Enum):
        value = value.value
    try:
        json.dumps(value)
    except TypeError:
        return _UNSERIALIZABLE
    return value
