# ToolCompat: scoring agent frameworks on tool schemas and tool loops

ToolCompat is a deterministic benchmark for **agent frameworks**, not models. It asks whether a framework turns a Python function into the tool schema it claims to send, and whether a scripted tool loop survives a bad call. There is no model call, no API key, and no token cost.

This note describes the published snapshot in [`results/frozen/`](../../results/frozen/). Every count below is taken from [`results/*.json`](../../results/) or from [`FINDINGS.md`](../../FINDINGS.md).

## What it measures

The suite has **46** cases in four categories, counted from `results/reference.json`:

| Category | Cases | What a pass means |
| --- | ---: | --- |
| `signature` | 23 | Non-strict Chat Completions parameters match the Python signature: names, required vs optional, nullability, enums, nested models, `*args` / `**kwargs`. |
| `schema_validity` | 9 | The emitted document is valid for OpenAI strict mode, Draft 2020-12, Anthropic `input_schema`, or MCP `inputSchema`. A missing converter is `n/a`. |
| `loop` | 8 | A scripted model emits an unknown tool, an invented argument, a missing argument, a wrong type, malformed JSON, an oversized result, parallel calls, or a tool that raises. |
| `error_feedback` | 6 | The text the model would see names the tool and the bad argument and says what to fix. |

The same functions go through each framework's public conversion and tool-execution APIs. The `reference` row is the spec oracle shipped in this repository. It passed 46 of 46 cases. It is not an agent framework and is not ranked.

Published runs used ToolCompat **0.2.0** and Python **3.12.15**. Framework versions are the pins in `pyproject.toml` and the `framework_version` field in each JSON file.

## Why framework tool-schema bugs matter

A function-calling score for a model assumes the framework in front of the model emitted a faithful schema and will survive a bad tool call. The framework decides whether `limit: int = 10` is optional, whether `**kwargs` exists in the schema, whether OpenAI strict mode accepts the document, and whether an invented argument is handed back to the model or silently dropped.

Those failures do not show up as a model error. They show up as a tool that never sees a field, a required argument the caller thought was optional, or a loop that continues after the function ran with incomplete input.

## Ranking rule

The leaderboard pass rate is:

```text
pass_rate = pass / (pass + fail)
```

Applicable cases are those with status `pass` or `fail`. Status `n/a` and `skipped` are excluded from the numerator and the denominator. `n/a` means the framework has no such API. `skipped` means an adapter loop hook is still a TODO. Neither counts as a pass. Tied pass rates keep the same rank; names then sort ascending. The published snapshot has **0** skipped cases.

A high pass rate with many `n/a` cases is not the same as passing the whole suite. Read the `n/a` column with the rank.

## Published scores

Counts are recomputed from case statuses in `results/*.json`. Pass rates use the formula above.

| Rank | Framework | Version | Pass | Fail | n/a | Applicable | Pass rate |
| ---: | --- | --- | ---: | ---: | ---: | ---: | --- |
| — | reference (oracle) | 0.2.0 | 46 | 0 | 0 | 46 | not scored |
| 1 | fastmcp | 4.2.6 | 34 | 2 | 10 | 36 | 94.4% (34/36) |
| 2 | langchain | 1.8.5 | 38 | 8 | 0 | 46 | 82.6% (38/46) |
| 2 | langgraph | 1.2.24 | 38 | 8 | 0 | 46 | 82.6% (38/46) |
| 4 | dspy | 3.5.0 | 31 | 11 | 4 | 42 | 73.8% (31/42) |
| 5 | agentscope | 2.0.12 | 30 | 12 | 4 | 42 | 71.4% (30/42) |
| 6 | pydantic-ai | 2.77.0 | 30 | 14 | 2 | 44 | 68.2% (30/44) |
| 7 | openai-agents | 0.26.1 | 28 | 14 | 4 | 42 | 66.7% (28/42) |
| 8 | crewai | 1.15.47 | 24 | 18 | 4 | 42 | 57.1% (24/42) |
| 9 | smolagents | 1.26.0 | 19 | 23 | 4 | 42 | 45.2% (19/42) |

FastMCP ranks first by pass rate and has **10** `n/a` cases: two Anthropic schema cases, because FastMCP 4.2.6 has no Anthropic `input_schema` converter, and eight loop cases, because FastMCP is an MCP server and does not host a model tool loop. Those 10 cases are excluded from its 34/36 rate. FastMCP's two failures are `err_malformed_json` and `strict_defaults`.

LangChain 1.8.5 and LangGraph 1.2.24 tie at 38/46. They are scored on all 46 cases (`n/a` = 0).

`FINDINGS.md` records **110** failing case rows across the 9 frameworks.

## Main findings

These items are copied from the root-cause table and case records in `FINDINGS.md`. They are candidate upstream issues. This repository does not file those issues.

- **CrewAI 1.15.47.** `@tool` builds the args model from `inspect.signature` without resolving PEP 563 string annotations, so a module with `from __future__ import annotations` raises `PydanticUserError` for an imported annotation such as `Literal`. `convert_tools_to_openai_schema` swallows that error and sends `parameters: {}` (`sig_postponed_annotations`). Native tool calling always sends `strict: true`, and the strict rewrite lists parameters with defaults as required (8 failing cases, including `sig_defaults` and `strict_defaults`). An argument that is not in the schema (`planet`) is dropped and the function runs (`err_invented_arg`, `loop_invented_arg`).
- **smolagents 1.26.0.** `@tool` maps annotations outside its small type table (Enum, datetime, UUID, Path, dataclasses, Pydantic models, TypedDict, unions of models, `list[Model]`) to `type: object` without properties, enum values, or formats (13 failing cases). `*args` becomes a required string and `**kwargs` becomes a required string property.
- **Pydantic AI 2.77.0.** A tool with exactly one model-like argument gets that model's schema as the tool schema, so the parameter name disappears and the fields are top-level properties (5 failing cases). That flattening is intentional in `_function_schema.py`. An exception raised by the tool body propagates out of `Agent.run_sync` (`err_tool_exception`, `loop_tool_exception`). Validation retry messages name the argument but not the tool (5 error-feedback cases).
- **LangChain 1.8.5 and LangGraph 1.2.24.** Malformed JSON arguments were accepted (`err_malformed_json`: "no error was produced; the tool call was accepted"). An invented argument `planet` did not produce an actionable error, and `get_weather` ran (`err_invented_arg`, `loop_invented_arg`). A tool `RuntimeError` aborted the loop (`loop_tool_exception`).
- **openai-agents 0.26.1.** All 6 error-feedback cases failed because the model-visible text did not name the tool and/or the argument. `loop_unknown_tool` aborted with `ModelBehaviorError: Tool not_a_real_tool not found in agent toolcompat`.
- **DSPy 3.5.0.** Malformed JSON arguments raise `ValidationError` out of the tool-call path instead of returning an error to the model (`err_malformed_json`, `loop_malformed_json`). `sig_recursive` hits `RecursionError`. Docstring `Args:` text is not copied onto properties (`sig_docstring_args`).
- **AgentScope 2.0.12.** Several error strings are not actionable: `err_bad_enum` returns `purple`, `err_wrong_type` returns `many`. `loop_wrong_type` ran `set_limit` with a string. `sig_varargs` omitted `words`.
- **FastMCP 4.2.6.** Invalid JSON arguments are not returned to the model (`err_malformed_json`). `strict_defaults` keeps `default` and does not list every property in `required`.

The harness audit in `FINDINGS.md` also records adapter bugs that were fixed before these scores were published, including CrewAI postponed annotations in the shared fixtures, the CrewAI loop path, the smolagents scripted stop, and LangChain malformed-JSON message construction.

## How to reproduce

This repository is not published on PyPI. The name `toolcompat` on PyPI belongs to an unrelated package.

```bash
pip install "git+https://github.com/mengchen-atx/toolcompat.git"
```

From a checkout, install the harness, then one framework extra at a time. Frameworks need separate environments because of dependency pins.

```bash
pip install -e ".[dev]"
toolcompat run --framework reference --out results/

pip install -e ".[dev,langchain]"
toolcompat run --framework langchain --out results/
```

Regenerate the README table and the static leaderboard from the committed JSON:

```bash
python scripts/render_results.py results README.md
python scripts/render_site.py results FINDINGS.md _site README.md
python scripts/freeze_results.py --check
```

The frozen snapshot records Python 3.12.15, 46 cases, each framework version, and the SHA-256 of `results/*.json`. The check fails if those files, the frozen copies, or the README table drift.

GitHub Pages is enabled on the repository, and the live leaderboard is at `https://mengchen-atx.github.io/toolcompat/`. The leaderboard HTML can also be generated locally by `scripts/render_site.py`.

## Check your own tools

```bash
toolcompat check my_package.tools:get_weather
toolcompat check path/to/tools.py:get_weather
toolcompat check examples/check_tools.py:get_weather
```

`toolcompat check` exits 0 when every installed converter emits a valid schema that agrees with the reference oracle on property names, required names, and JSON types. It exits 1 on a schema problem and 2 when the target cannot be imported. Without framework extras, the command still scores the oracle and notes that each extra is not installed.

`check` does not run a tool loop. Loop and error-feedback behavior is what `toolcompat run` scores.

An Agent Skill that runs these commands and explains the report is in [`skills/toolcompat/SKILL.md`](../../skills/toolcompat/SKILL.md). Install notes are in the [README](../../README.md).

## Limits

- Scores apply to the pinned versions in this snapshot, not to later releases.
- Pass rate excludes `n/a`. Compare applicable counts before treating rank 1 as "passed the most cases."
- The suite is deterministic and scripted. It does not measure model quality.
- Failures are recorded here. They are not filed as upstream issues by this repository.
