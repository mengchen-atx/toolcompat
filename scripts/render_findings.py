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
from pathlib import Path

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
        "schema = wrapped.args_schema.model_json_schema()\n"
        "# loop: LiteAgent(..., llm=scripted_react_llm, tools=[wrapped]).kickoff('go')"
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
    lines.insert(7, f"{total} failing case rows across {len(reports)} frameworks.")
    lines.insert(8, "")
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
