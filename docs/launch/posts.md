# Launch post drafts

These are drafts only. Do not post them from this repository. Every number comes from `results/*.json` or `FINDINGS.md`. Ranking uses `pass / (pass + fail)`; `n/a` and `skipped` are excluded. FastMCP ranks first by pass rate and has 10 `n/a` cases.

GitHub: https://github.com/mengchen-atx/toolcompat

Install (not PyPI; the PyPI name `toolcompat` is an unrelated package):

```bash
pip install "git+https://github.com/mengchen-atx/toolcompat.git"
```

## Show HN

**Title:** Show HN: ToolCompat – deterministic scores for agent-framework tool schemas

**Body:**

ToolCompat scores agent frameworks, not models. It converts the same Python functions through each framework's public tool APIs and checks two things: whether the emitted schema matches the signature, and whether a scripted tool loop returns an actionable error instead of crashing or calling the function anyway. No model call, no API key.

The published suite has 46 cases and 9 frameworks, plus a reference oracle that passed 46/46 and is not ranked. Runs used ToolCompat 0.2.0 and Python 3.12.15.

Pass rate = pass / (pass + fail). `n/a` is excluded. FastMCP 4.2.6 ranks first at 94.4% (34/36) and has 10 `n/a` cases, including 8 loop cases because it does not host a model tool loop. LangChain 1.8.5 and LangGraph 1.2.24 tie at 82.6% (38/46) with 0 `n/a`. smolagents 1.26.0 is at 45.2% (19/42). FINDINGS.md records 110 failing case rows.

You can also lint your own functions:

```bash
pip install "git+https://github.com/mengchen-atx/toolcompat.git"
toolcompat check my_package.tools:get_weather
```

The PyPI name `toolcompat` is an unrelated package. GitHub Pages is enabled, and the live leaderboard is at https://mengchen-atx.github.io/toolcompat/. The published scores still come from the committed `results/*.json` and the README table generated from those files.

Write-up: docs/launch/intro-en.md
Findings: FINDINGS.md

## X

ToolCompat scores agent frameworks on tool-schema correctness and tool-loop reliability. Deterministic, no model calls.

46 cases, 9 frameworks. Pass rate = pass/(pass+fail); n/a excluded. FastMCP 4.2.6 ranks first at 94.4% (34/36) with 10 n/a. LangChain and LangGraph tie at 82.6% (38/46). 110 failing rows in FINDINGS.md.

Lint your own tools: `toolcompat check module:func`
Install from git, not PyPI: https://github.com/mengchen-atx/toolcompat

## LinkedIn

Most function-calling discussion is about models. The framework in front of the model still decides whether a default stays optional, whether `**kwargs` exists in the schema, and whether a bad tool call comes back as an error the model can fix.

ToolCompat is a deterministic benchmark for that layer. It sends the same Python functions through each framework's public conversion and tool-execution APIs. No model call and no API key.

Published snapshot: 46 cases, 9 frameworks, ToolCompat 0.2.0, Python 3.12.15. The leaderboard pass rate is pass / (pass + fail). Cases marked `n/a` are excluded because the framework has no such API.

FastMCP 4.2.6 ranks first by that rate at 94.4% (34/36) and has 10 `n/a` cases. LangChain 1.8.5 and LangGraph 1.2.24 tie at 82.6% (38/46) with every case scored. FINDINGS.md records 110 failing case rows, including schema rewrites that mark defaults required, dropped arguments, and tool exceptions that abort the loop.

The same package can lint a function in your own code with `toolcompat check`. Install from GitHub; the PyPI name `toolcompat` belongs to an unrelated package.

https://github.com/mengchen-atx/toolcompat

## r/MachineLearning

**Title:** [P] ToolCompat: a deterministic benchmark for agent-framework tool schemas and tool loops (46 cases, 9 frameworks, no model calls)

**Body:**

I built ToolCompat to score agent frameworks on two questions that sit under function-calling evals:

1. Does the framework turn a Python function into the tool schema it claims to send?
2. When a scripted model misbehaves, does the framework return an actionable error, or does it crash, swallow the error, or call the function anyway?

The run is deterministic. There is no model call, no API key, and no token cost. The reference oracle passed 46/46 and is not ranked.

**Ranking.** Pass rate = pass / (pass + fail). `n/a` and `skipped` are excluded. This snapshot has 0 skipped cases.

| Framework | Version | Pass | Fail | n/a | Pass rate |
| --- | --- | ---: | ---: | ---: | --- |
| fastmcp | 4.2.6 | 34 | 2 | 10 | 94.4% (34/36) |
| langchain | 1.8.5 | 38 | 8 | 0 | 82.6% (38/46) |
| langgraph | 1.2.24 | 38 | 8 | 0 | 82.6% (38/46) |
| dspy | 3.5.0 | 31 | 11 | 4 | 73.8% (31/42) |
| agentscope | 2.0.12 | 30 | 12 | 4 | 71.4% (30/42) |
| pydantic-ai | 2.77.0 | 30 | 14 | 2 | 68.2% (30/44) |
| openai-agents | 0.26.1 | 28 | 14 | 4 | 66.7% (28/42) |
| crewai | 1.15.47 | 24 | 18 | 4 | 57.1% (24/42) |
| smolagents | 1.26.0 | 19 | 23 | 4 | 45.2% (19/42) |

FastMCP ranks first by pass rate and has 10 `n/a` cases (no Anthropic converter; no model tool loop). LangChain and LangGraph are scored on all 46 cases.

FINDINGS.md records 110 failing case rows. Examples that are in that file: CrewAI postponed annotations can collapse the schema to `parameters: {}`; smolagents maps several annotations to `type: object` without properties; Pydantic AI flattens a single model argument so the parameter name disappears; LangChain and LangGraph accepted malformed JSON in `err_malformed_json`.

Reproduce from the committed JSON, or re-run one framework extra at a time. `toolcompat check module:func` lints a function in your own code.

Repo: https://github.com/mengchen-atx/toolcompat
English write-up: docs/launch/intro-en.md

Not on PyPI: `pip install toolcompat` installs an unrelated package. Use the git URL in the README.

## Zhihu

**标题：** ToolCompat：不调用模型，给智能体框架的工具 schema 和工具循环打分

**正文：**

函数调用评测通常看模型会不会选对工具、填对参数。模型和工具之间还有一层框架：它决定默认参数是不是选填、schema 里有没有 `**kwargs`、一次错误调用是回传给模型，还是直接把函数跑掉。

ToolCompat 评的是框架，不是模型。同一组 Python 函数走各框架公开的转换和执行 API。全程不调用模型，不需要 API key。

已发布快照：46 个用例，9 个框架，外加一个 46/46 通过、不参与排名的 reference 对照实现。运行环境是 ToolCompat 0.2.0 和 Python 3.12.15。

排名规则：通过率 = pass / (pass + fail)。`n/a` 不计入分子和分母。`n/a` 表示该框架没有这条 API，不算通过。

- FastMCP 4.2.6 按通过率排第一，94.4%（34/36），同时有 10 个 `n/a`，其中包括 8 个 loop 用例，因为它不承载模型工具循环。
- LangChain 1.8.5 与 LangGraph 1.2.24 并列，82.6%（38/46），46 个用例全部计分。
- smolagents 1.26.0 为 45.2%（19/42）。
- FINDINGS.md 记录了 110 条失败用例。

也可以检查自己代码里的函数：

```bash
pip install "git+https://github.com/mengchen-atx/toolcompat.git"
toolcompat check my_package.tools:get_weather
```

不要用 `pip install toolcompat`。PyPI 上的同名包与本项目无关。

仓库：https://github.com/mengchen-atx/toolcompat
中文说明：docs/launch/intro-zh.md
