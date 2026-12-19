---
name: toolcompat
description: Check a user's Python tool functions with the ToolCompat CLI, read the schema report, and explain or fix tool-schema problems. Use when the user asks to lint tools, debug function-calling schemas, compare a tool to OpenAI, Anthropic, or MCP schema rules, or run toolcompat check.
license: MIT
compatibility: Requires Python 3.10+ and the toolcompat CLI. Install from git; the PyPI name toolcompat is an unrelated package.
metadata:
  author: mengchen-atx
  version: "0.2.0"
---

# ToolCompat

ToolCompat checks whether a Python callable can be turned into a tool schema. `toolcompat check` converts the function with the reference oracle and with every installed framework extra, then reports schema errors. It does not call a model and does not need an API key.

`toolcompat check` scores **schemas**. It does not run a tool loop. Loop and error-feedback failures live in the benchmark (`toolcompat run`) and in `FINDINGS.md`.

## When to use this skill

- The user wants to lint their own tool functions before wiring them into an agent.
- A framework is dropping arguments, marking defaults required, or emitting a schema a provider rejects.
- The user asks what `toolcompat check` printed, or how to fix a `FAIL` row.

## Install the CLI

This project is not published on PyPI. `pip install toolcompat` installs an unrelated package.

```bash
pip install "git+https://github.com/mengchen-atx/toolcompat.git"
```

From a checkout:

```bash
pip install -e .
```

Framework extras are optional. Without them, `check` still scores the reference oracle and prints a `note` that each extra is not installed. Install **one** extra at a time; the pins conflict if several frameworks share one environment. From a checkout:

```bash
pip install -e ".[langchain]"
```

The `langchain`, `langgraph`, `pydantic-ai`, `agentscope`, and `fastmcp` extras need Python 3.11+.

## Check a function

Target syntax is `module:function` or `path/to/file.py:function`. Several targets can be passed in one command. The process exits 0 when every installed converter is clean, 1 on a schema problem, and 2 when the target cannot be imported.

From a clone of this repository:

```bash
toolcompat check examples/check_tools.py:get_weather
toolcompat check examples/check_tools.py:broken_annotation
toolcompat check my_package.tools:get_weather
```

Run the command from the directory that can import the module. For a file path, the CLI loads that `.py` file directly.

## Example output

These transcripts are from ToolCompat 0.2.0 with only the harness installed (no framework extras).

Passing function, exit 0:

```text
examples/check_tools.py:get_weather: 0 error(s), 13 note(s)
framework        surface          status message
reference        openai           note   valid
reference        openai-strict    note   valid
reference        anthropic        note   valid
reference        mcp              note   valid
dspy             install          note   extra is not installed
langchain        install          note   extra is not installed
langgraph        install          note   extra is not installed
openai-agents    install          note   extra is not installed
crewai           install          note   extra is not installed
smolagents       install          note   extra is not installed
pydantic-ai      install          note   extra is not installed
agentscope       install          note   extra is not installed
fastmcp          install          note   extra is not installed
```

Unresolved annotation, exit 1:

```text
examples/check_tools.py:broken_annotation: 4 error(s), 9 note(s)
framework        surface          status message
reference        openai           FAIL   TypeError: could not resolve annotations for broken_annotation: name 'MissingType' is not defined
reference        openai-strict    FAIL   TypeError: could not resolve annotations for broken_annotation: name 'MissingType' is not defined
reference        anthropic        FAIL   TypeError: could not resolve annotations for broken_annotation: name 'MissingType' is not defined
reference        mcp              FAIL   TypeError: could not resolve annotations for broken_annotation: name 'MissingType' is not defined
dspy             install          note   extra is not installed
langchain        install          note   extra is not installed
langgraph        install          note   extra is not installed
openai-agents    install          note   extra is not installed
crewai           install          note   extra is not installed
smolagents       install          note   extra is not installed
pydantic-ai      install          note   extra is not installed
agentscope       install          note   extra is not installed
fastmcp          install          note   extra is not installed
```

Import failure, exit 2 (message on stderr):

```text
not_a_real_module:missing: No module named 'not_a_real_module'
```

## Read the report

The first line is `target: N error(s), M note(s)`. Then one row per converter surface:

| Column | Meaning |
| --- | --- |
| `framework` | `reference` is the spec oracle in this repo, not an agent framework. Other names are installed extras. |
| `surface` | `openai` (non-strict Chat Completions parameters), `openai-strict`, `anthropic`, `mcp`, `openai-diff` (disagrees with the oracle), or `install`. |
| `status` | `FAIL` is an error. `note` is informational. |
| `message` | `valid`, the validator text, a conversion exception, a diff against the oracle, or `extra is not installed`. |

Rules for the reply:

1. Quote the `FAIL` rows. Do not invent extra failures.
2. Treat `extra is not installed` as a coverage gap, not a pass for that framework.
3. `openai-diff` means the framework schema's property names, required names, or JSON types disagree with the oracle.
4. Exit 2 means the function never ran. Fix the import path before talking about schemas.
5. Re-run `toolcompat check` after a fix and quote the new first line and any remaining `FAIL` rows.

## Fix schema problems

Work from the message text.

- `could not resolve annotations` / `name 'X' is not defined`: import `X`, or stop using `from __future__ import annotations` until the names exist at runtime. CrewAI's converter has a related postponed-annotation failure in the benchmark; see `FINDINGS.md`.
- Anthropic `properties key '...' must match ^[a-zA-Z0-9_.-]{1,64}$`: shorten or rename the parameter.
- `additionalProperties must be false`, `required must equal properties`, `unsupported keywords ['default']`: the schema is not valid OpenAI strict mode. Either emit a strict schema (closed objects, every property required, no `default`) or do not send `strict: true`.
- `properties missing [...]` or `required extra [...]`: the framework dropped a parameter, treated a default as required, or flattened a nested model. Compare the function signature with the emitted schema.
- `**kwargs` / `*args` missing or given the wrong type: represent them, or fail conversion with an error that names them. Silent omission is a benchmark failure.

Prefer a change to the user's function (annotations, names, defaults) when the oracle itself fails. When only one framework `FAIL`s, say that the function is acceptable to the oracle and that framework's converter is the mismatch. Do not weaken the user's types just to silence a framework bug.

## Loop and error-feedback problems

`toolcompat check` does not call the tool and does not simulate a model. If the user reports that a bad argument was accepted, an exception aborted the run, or the model never saw the error:

1. Say that `check` cannot confirm loop behavior.
2. If they are scoring a supported framework, point them at `toolcompat run --framework <name>` in an environment with that extra installed.
3. If they are reading published results, cite `FINDINGS.md` and `results/<framework>.json`. Do not invent case ids, scores, or upstream issue links.

## What not to do

- Do not run `pip install toolcompat`.
- Do not install every framework extra into one environment.
- Do not report a framework as passing `check` when its extra was not installed.
- Do not change published `results/*.json` scores while helping a user lint their own tools.
