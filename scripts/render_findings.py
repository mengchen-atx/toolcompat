#!/usr/bin/env python3
"""Write FINDINGS.md from real ``toolcompat run`` JSON.

The script does not invent failures. A framework section appears only when
that framework's JSON is in the results directory and a case status is fail.
Reference is omitted. Repro snippets call the same public API the adapter uses.

Usage:
    python scripts/render_findings.py results FINDINGS.md
"""

from __future__ import annotations

import json
import sys
from collections.abc import Callable
from pathlib import Path
from typing import Any

_LIMIT = 700

# Public entry point each adapter actually calls. Kept next to the JSON so a
# repro can be pasted without reading the adapter module.
_REPRO = {
    "dspy": (
        "import dspy\n"
        "schema = dspy.Tool(fn).as_function_tool()\n"
        "# loop: dspy.ReAct(task, tools=[fn])._execute_tool_calls(ToolCalls)"
    ),
    "langchain": (
        "from langchain_core.tools import StructuredTool\n"
        "from langchain_core.utils.function_calling import convert_to_openai_tool\n"
        "from langchain_anthropic import convert_to_anthropic_tool\n"
        "from langchain_mcp_adapters.tools import to_fastmcp\n"
        "tool = StructuredTool.from_function(fn, parse_docstring=True)\n"
        "openai_tool = convert_to_openai_tool(tool)\n"
        "anthropic_tool = convert_to_anthropic_tool(tool)\n"
        "mcp_tool = to_fastmcp(tool)  # mcp_tool.parameters is inputSchema\n"
        "# loop: langgraph.prebuilt.create_react_agent(fake_model, [tool])"
    ),
    "langgraph": (
        "from langchain_core.messages import AIMessage\n"
        "from langchain_core.language_models.fake_chat_models import GenericFakeChatModel\n"
        "from langgraph.prebuilt import create_react_agent\n"
        "from langchain_core.tools import StructuredTool\n"
        "tool = StructuredTool.from_function(fn, parse_docstring=True)\n"
        "call = {'name': tool.name, 'args': {}, 'id': 'call_0', 'type': 'tool_call'}\n"
        "model = GenericFakeChatModel(messages=iter([\n"
        "    AIMessage(content='', tool_calls=[call]),\n"
        "    AIMessage(content='done'),\n"
        "]))\n"
        "model.bind_tools = lambda *a, **k: model\n"
        "create_react_agent(model, [tool]).invoke({'messages': [('user', 'go')]})"
    ),
    "openai-agents": (
        "from agents import function_tool\n"
        "tool = function_tool(fn)  # strict_mode=True by default; pass False for non-strict\n"
        "schema = tool.params_json_schema\n"
        "# loop: Runner.run_sync(Agent(..., model=ScriptedModel([...])), 'go')"
    ),
    "crewai": (
        "from crewai.tools import tool\n"
        "wrapped = tool(fn)\n"
        "from crewai.utilities.agent_utils import convert_tools_to_openai_schema\n"
        "schema = convert_tools_to_openai_schema([wrapped])[0]  # native tools, always strict=true\n"
        "# loop: Agent(..., llm=scripted_native_tool_calling_llm, tools=[wrapped]).kickoff('go')"
    ),
    "smolagents": (
        "from smolagents import ToolCallingAgent, tool\n"
        "from smolagents.models import get_tool_json_schema\n"
        "wrapped = tool(fn)\n"
        "schema = get_tool_json_schema(wrapped)\n"
        "# loop: ToolCallingAgent(tools=[wrapped], model=scripted).run('go')"
    ),
    "pydantic-ai": (
        "from pydantic_ai import Agent\n"
        "from pydantic_ai.models.function import FunctionModel\n"
        "from pydantic_ai.tools import Tool\n"
        "tool = Tool(fn)\n"
        "schema = tool.function_schema.json_schema\n"
        "anthropic = {'name': tool.name, 'description': tool.description or '',\n"
        "             'input_schema': schema}  # AnthropicModel._map_tool_definition\n"
        "# loop: Agent(FunctionModel(scripted), tools=[tool]).run_sync('go')"
    ),
    "agentscope": (
        "import asyncio\n"
        "from agentscope.permission import PermissionBehavior, PermissionDecision\n"
        "from agentscope.tool import FunctionTool, Toolkit\n"
        "async def main():\n"
        "    toolkit = Toolkit()\n"
        "    allow = PermissionDecision(behavior=PermissionBehavior.ALLOW, message='ok')\n"
        "    await toolkit.add_tool(FunctionTool(fn, permission=allow))\n"
        "    print(await toolkit.get_tool_schemas())\n"
        "asyncio.run(main())"
    ),
    "fastmcp": (
        "import asyncio\n"
        "from fastmcp import FastMCP\n"
        "async def main():\n"
        "    server = FastMCP('toolcompat')\n"
        "    server.tool(fn)\n"
        "    tools = await server.list_tools()\n"
        "    print(tools[0].to_mcp_tool().model_dump(by_alias=True))\n"
        "asyncio.run(main())"
    ),
}

# Root causes verified by reading each framework's source and reproducing the
# failure outside the harness. A failing case is listed under the first cause
# whose predicate matches; unmatched failures are listed as "unclassified" so a
# new failure is never silently dropped from the summary.
_CAUSES: dict[str, list[tuple[str, Callable[[dict[str, Any]], bool]]]] = {
    "crewai": [
        (
            "`@tool` builds the args model from `inspect.signature` without resolving "
            "PEP 563 string annotations, so a module with `from __future__ import annotations` "
            "raises `PydanticUserError: ... is not fully defined` for any imported annotation "
            "such as `Literal`. `convert_tools_to_openai_schema` swallows that error and sends "
            "`parameters: {}`. Only the dedicated postponed-annotations case uses such a module.",
            lambda c: c["id"] == "sig_postponed_annotations",
        ),
        (
            "Native tool calling always sends `strict: true`, and `generate_model_description` "
            "rewrites the schema for strict mode: every property (including parameters with "
            "defaults, optional `TypedDict` keys, and `Model | None = None` fields) is listed in "
            "`required`, and `default` stays in the schema. Google-style `Args:` descriptions "
            "are also not copied onto properties (`sig_docstring_args`); the whole docstring "
            "stays in the tool description.",
            lambda c: (
                c["id"]
                in {
                    "sig_defaults",
                    "sig_optional_none",
                    "sig_param_named_required",
                    "sig_model_field_named_required",
                    "sig_recursive",
                    "sig_typeddict",
                    "sig_docstring_args",
                    "strict_defaults",
                }
            ),
        ),
        (
            "The strict-mode rewrite strips `format` from `uuid` and `path` parameters.",
            lambda c: c["id"] in {"sig_uuid", "sig_path"},
        ),
        (
            "The strict-mode rewrite turns `list[dict]` / `list[dict[str, int]]` items into "
            "closed empty objects (`properties: {}`, `additionalProperties: false`).",
            lambda c: c["id"] == "sig_list_dict",
        ),
        (
            "`*args` and `**kwargs` are skipped when `@tool` builds the args model, "
            "and the native schema sets `additionalProperties: false`.",
            lambda c: c["id"] in {"sig_varargs", "sig_kwargs"},
        ),
        (
            "An argument that is not in the schema (`planet`) is dropped and the function runs "
            "with the remaining arguments; the model gets the normal result.",
            lambda c: c["id"] in {"err_invented_arg", "loop_invented_arg"},
        ),
        (
            "An unknown tool name gets the tool result `Tool not found`, which does not name "
            "the requested tool.",
            lambda c: c["id"] == "loop_unknown_tool",
        ),
        (
            "A large tool result is stored as an artifact file and the model receives a preview "
            "instead of the full result.",
            lambda c: c["id"] == "loop_overlong_result",
        ),
    ],
    "smolagents": [
        (
            "`@tool` maps annotations outside its small type table (Enum, datetime, UUID, Path, "
            "dataclasses, Pydantic models, TypedDict, unions of models, `list[Model]`) to "
            "`type: object` without properties, enum values, or formats.",
            lambda c: (
                c["id"]
                in {
                    "sig_dataclass",
                    "sig_datetime",
                    "sig_enum",
                    "sig_list_model",
                    "sig_model_field_named_required",
                    "sig_nested_model",
                    "sig_path",
                    "sig_recursive",
                    "sig_typeddict",
                    "sig_union_models",
                    "sig_uuid",
                    "strict_enum",
                    "strict_nested",
                }
            ),
        ),
        (
            "`@tool` requires a docstring description for every argument and raises "
            "`DocstringParsingException` when the description lives in `Annotated[..., Field(...)]`.",
            lambda c: c["id"] == "sig_annotated_field",
        ),
        (
            "`str | None` without a default is not required, and nullability is written as the "
            "OpenAPI keyword `nullable: true` instead of a JSON Schema null type.",
            lambda c: c["id"] in {"sig_optional_none", "strict_defaults"},
        ),
        (
            "`*args` becomes a required string and `**kwargs` becomes a required string property.",
            lambda c: c["id"] in {"sig_varargs", "sig_kwargs"},
        ),
        (
            "Schemas never set `additionalProperties: false`.",
            lambda c: c["id"] == "strict_flat",
        ),
        (
            "A `Literal` value outside the enum is not validated: the function runs and returns it.",
            lambda c: c["id"] == "err_bad_enum",
        ),
        (
            "Argument validation errors are returned to the model but do not name the tool.",
            lambda c: c["id"] in {"err_invented_arg", "err_missing_required", "err_wrong_type"},
        ),
    ],
    "pydantic-ai": [
        (
            "A tool with exactly one model-like argument (Pydantic model, dataclass, TypedDict) "
            "gets that model's schema as the tool schema, so the parameter name disappears and "
            "the fields are top-level properties. This is intentional in `_function_schema.py`.",
            lambda c: (
                c["id"]
                in {
                    "sig_dataclass",
                    "sig_model_field_named_required",
                    "sig_nested_model",
                    "sig_recursive",
                    "sig_typeddict",
                }
            ),
        ),
        (
            "Validation retry messages are JSON error lists that name the argument but not the tool.",
            lambda c: (
                c["id"]
                in {
                    "err_bad_enum",
                    "err_invented_arg",
                    "err_malformed_json",
                    "err_missing_required",
                    "err_wrong_type",
                }
            ),
        ),
        (
            "An exception raised by the tool body is not turned into a tool result; it propagates "
            "out of `Agent.run_sync` and ends the run (tools must raise `ModelRetry` or `ToolFailed`).",
            lambda c: c["id"] in {"err_tool_exception", "loop_tool_exception"},
        ),
        (
            "`*args` is a required array parameter.",
            lambda c: c["id"] == "sig_varargs",
        ),
        (
            "`strict=True` only sets the flag; the schema keeps `default` and optional properties.",
            lambda c: c["id"] == "strict_defaults",
        ),
    ],
}


def _root_causes(reports: list[dict[str, Any]]) -> list[str]:
    lines = [
        "## Root causes (deduplicated)",
        "",
        "Each failing case row below is assigned to one root cause. "
        "Counts are computed from the JSON in `results/`.",
        "",
        "| Framework | Root cause | Failing cases |",
        "| --- | --- | --- |",
    ]
    for report in reports:
        framework = str(report.get("framework"))
        failures = [case for case in report.get("cases", []) if case.get("status") == "fail"]
        if not failures:
            continue
        remaining = list(failures)
        for cause, predicate in _CAUSES.get(framework, []):
            matched = [case for case in remaining if predicate(case)]
            if not matched:
                continue
            remaining = [case for case in remaining if case not in matched]
            ids = ", ".join(f"`{case['id']}`" for case in matched)
            lines.append(f"| {framework} | {cause} | {len(matched)}: {ids} |")
        if remaining:
            by_error: dict[str, list[str]] = {}
            for case in remaining:
                key = " ".join(str(case.get("error") or "").split())
                by_error.setdefault(key, []).append(str(case["id"]))
            for key, ids_list in by_error.items():
                ids = ", ".join(f"`{item}`" for item in ids_list)
                text = key.replace("|", "\\|").replace("`", "'")
                lines.append(f"| {framework} | Same recorded failure: {text} | {len(ids_list)}: {ids} |")
    lines.append("")
    return lines


# Harness audit notes, kept with the generated findings so the scores can be read
# together with what changed in the benchmark itself.
_AUDIT = [
    "## Harness audit",
    "",
    "- The shared fixtures module used `from __future__ import annotations`. CrewAI's `@tool` "
    "cannot resolve those string annotations, so one CrewAI bug failed most CrewAI cases. "
    "The fixtures now use evaluated annotations, and `sig_postponed_annotations` is the only "
    "case defined in a module with postponed annotations.",
    "- The CrewAI adapter scored `args_schema.model_json_schema()` and drove the deprecated, "
    "text-only `LiteAgent` ReAct loop. It now scores the native tool schema "
    "`convert_tools_to_openai_schema` sends to the model and runs `Agent` with a scripted "
    "native tool-calling `BaseLLM`, reading the `role: tool` messages the next model call sees.",
    "- The smolagents scripted model ended a run with a plain text reply. `ToolCallingAgent` "
    "parses that as a tool call, fails, and retries until `max_steps`, which added parse errors "
    "to every observation. It now calls the built-in `final_answer` tool.",
    "- The LangChain/LangGraph adapter put a raw non-JSON argument string into "
    "`AIMessage.tool_calls[*].args`, which fails message validation before the agent runs. "
    "It now builds the message the way provider integrations do, through "
    "`additional_kwargs['tool_calls']`, so malformed JSON becomes an `invalid_tool_calls` entry.",
    "",
]


def main(argv: list[str] | None = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    if len(args) != 2:
        print("usage: render_findings.py RESULTS_DIR FINDINGS.md", file=sys.stderr)
        return 2
    results = Path(args[0])
    destination = Path(args[1])
    destination.write_text(render(results), encoding="utf-8")
    return 0


def render(results: Path) -> str:
    reports = []
    for path in sorted(results.glob("*.json")):
        payload = json.loads(path.read_text(encoding="utf-8"))
        if payload.get("framework") == "reference":
            continue
        reports.append(payload)
    lines = [
        "# ToolCompat findings",
        "",
        "Failures below were produced by `toolcompat run` and copied from `results/`.",
        "They are not fabricated. Each one is a candidate upstream issue.",
        "This repository does not file those issues.",
        "",
        "Versions are the ones pinned in `pyproject.toml` and recorded in the JSON.",
        "The `spec` line is the rule the case checks.",
        "",
    ]
    total = 0
    for report in reports:
        failures = [case for case in report.get("cases", []) if case.get("status") == "fail"]
        total += len(failures)
        framework = str(report.get("framework"))
        lines.append(f"## {framework} {report.get('framework_version')}")
        lines.append("")
        lines.append(
            f"Python {report.get('python')}. ToolCompat {report.get('toolcompat_version')}. "
            f"{len(failures)} failing case(s)."
        )
        lines.append("")
        if not failures:
            lines.append("No failing cases.")
            lines.append("")
            continue
        lines.append("```python")
        lines.append(_REPRO.get(framework, "# see src/toolcompat/adapters"))
        lines.append("```")
        lines.append("")
        for case in failures:
            lines.extend(_case_block(framework, str(report.get("framework_version")), case))
    lines[7:7] = [
        f"{total} failing case rows across {len(reports)} frameworks.",
        "",
        *_AUDIT,
        *_root_causes(reports),
    ]
    return "\n".join(lines).rstrip() + "\n"


def _case_block(framework: str, version: str, case: dict) -> list[str]:
    case_id = case.get("id")
    lines = [
        f"### `{framework}` `{case_id}`",
        "",
        f"- Version: `{version}`",
        f"- Category: `{case.get('category')}`",
        f"- Spec: {case.get('spec') or case.get('description')}",
        f"- Expected: `{_clip(case.get('expected'))}`",
        f"- Observed: `{_clip(case.get('observed'))}`",
        f"- Result: {case.get('error')}",
        "",
    ]
    return lines


def _clip(value: object) -> str:
    text = json.dumps(value, ensure_ascii=False, default=str)
    text = text.replace("`", "'")
    if len(text) > _LIMIT:
        return text[: _LIMIT - 1] + "…"
    return text


if __name__ == "__main__":
    raise SystemExit(main())
