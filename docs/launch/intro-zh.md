# ToolCompat：给智能体框架的工具 schema 与工具循环打分

ToolCompat 是一个确定性基准，评测对象是**智能体框架**，不是模型。它检查框架是否把 Python 函数转换成它声称会发给模型的工具 schema，以及脚本化的工具循环能否扛住一次错误调用。全程不调用模型，不需要 API key，也没有 token 费用。

本文描述 [`results/frozen/`](../../results/frozen/) 中的已发布快照。下面每一个数字都来自 [`results/*.json`](../../results/) 或 [`FINDINGS.md`](../../FINDINGS.md)。

## 测什么

套件共 **46** 个用例，分为四类。分类计数来自 `results/reference.json`：

| 类别 | 用例数 | 通过意味着什么 |
| --- | ---: | --- |
| `signature` | 23 | 非严格模式的 Chat Completions 参数与 Python 签名一致：名称、必填/选填、可空、枚举、嵌套模型、`*args` / `**kwargs`。 |
| `schema_validity` | 9 | 框架产出的文档符合 OpenAI strict 模式、Draft 2020-12、Anthropic `input_schema` 或 MCP `inputSchema`。框架没有对应转换器时记为 `n/a`。 |
| `loop` | 8 | 脚本化模型发出未知工具、虚构参数、缺失参数、错误类型、畸形 JSON、超长结果、并行调用，或让工具抛错。 |
| `error_feedback` | 6 | 模型能看到的文本点名工具和出错参数，并说明如何改正。 |

同一组函数会走各框架公开的转换和工具执行 API。`reference` 行是本仓库自带的规格对照实现，46 个用例全部通过。它不是智能体框架，也不参与排名。

已发布结果使用 ToolCompat **0.2.0** 和 Python **3.12.15**。框架版本来自 `pyproject.toml` 的钉扎，以及各 JSON 文件中的 `framework_version` 字段。

## 为什么框架的工具 schema 缺陷要紧

模型的函数调用分数，默认框架已经给出忠实的 schema，并且能处理一次错误的工具调用。实际决定这些事情的是框架：`limit: int = 10` 是选填还是必填，schema 里有没有 `**kwargs`，OpenAI strict 模式是否接受该文档，以及虚构参数是回传给模型，还是被悄悄丢掉。

这类问题通常不会表现为“模型答错了”。它们表现为工具没收到某个字段、调用方以为可选的参数变成了必填，或者函数在参数不完整时仍然执行了。

## 排名规则

排行榜通过率是：

```text
pass_rate = pass / (pass + fail)
```

计入分母的是状态为 `pass` 或 `fail` 的用例。`n/a` 和 `skipped` 既不进分子，也不进分母。`n/a` 表示该框架没有这条 API。`skipped` 表示适配器的循环钩子仍是 TODO。二者都不算通过。通过率相同则并列，名称再按升序排列。本快照的 `skipped` 为 **0**。

通过率高但 `n/a` 很多，并不等于整套用例都通过。看排名时要同时看 `n/a` 列。

## 已发布分数

计数由 `results/*.json` 里的用例状态重新计算。通过率使用上面的公式。

| 排名 | 框架 | 版本 | Pass | Fail | n/a | 计入用例 | 通过率 |
| ---: | --- | --- | ---: | ---: | ---: | ---: | --- |
| — | reference（对照实现） | 0.2.0 | 46 | 0 | 0 | 46 | 不参与排名 |
| 1 | fastmcp | 4.2.6 | 34 | 2 | 10 | 36 | 94.4% (34/36) |
| 2 | langchain | 1.8.5 | 38 | 8 | 0 | 46 | 82.6% (38/46) |
| 2 | langgraph | 1.2.24 | 38 | 8 | 0 | 46 | 82.6% (38/46) |
| 4 | dspy | 3.5.0 | 31 | 11 | 4 | 42 | 73.8% (31/42) |
| 5 | agentscope | 2.0.12 | 30 | 12 | 4 | 42 | 71.4% (30/42) |
| 6 | pydantic-ai | 2.77.0 | 30 | 14 | 2 | 44 | 68.2% (30/44) |
| 7 | openai-agents | 0.26.1 | 28 | 14 | 4 | 42 | 66.7% (28/42) |
| 8 | crewai | 1.15.47 | 24 | 18 | 4 | 42 | 57.1% (24/42) |
| 9 | smolagents | 1.26.0 | 19 | 23 | 4 | 42 | 45.2% (19/42) |

FastMCP 按通过率排第一，同时有 **10** 个 `n/a`：其中 2 个是 Anthropic schema 用例，因为 FastMCP 4.2.6 没有 Anthropic `input_schema` 转换器；另外 8 个是 loop 用例，因为 FastMCP 是 MCP 服务器，不承载模型工具循环。这 10 个用例不计入它的 34/36。FastMCP 的 2 个失败是 `err_malformed_json` 和 `strict_defaults`。

LangChain 1.8.5 与 LangGraph 1.2.24 并列，成绩都是 38/46。它们在全部 46 个用例上计分（`n/a` = 0）。

`FINDINGS.md` 记录了 9 个框架合计 **110** 条失败用例。

## 主要发现

下列条目来自 `FINDINGS.md` 的根因表和用例记录。它们是候选的上游问题。本仓库不会去提交这些 issue。

- **CrewAI 1.15.47。** `@tool` 用 `inspect.signature` 构建参数模型时不解析 PEP 563 字符串注解，因此带有 `from __future__ import annotations` 的模块在遇到 `Literal` 这类导入类型时会抛出 `PydanticUserError`。`convert_tools_to_openai_schema` 吞掉该错误并发送 `parameters: {}`（`sig_postponed_annotations`）。原生工具调用始终发送 `strict: true`，strict 改写会把带默认值的参数标成必填（8 个失败用例，包括 `sig_defaults` 和 `strict_defaults`）。不在 schema 中的参数（`planet`）会被丢掉，函数仍会执行（`err_invented_arg`、`loop_invented_arg`）。
- **smolagents 1.26.0。** `@tool` 把其小型类型表之外的注解（Enum、datetime、UUID、Path、dataclass、Pydantic 模型、TypedDict、模型联合、`list[Model]`）映射成没有 properties、枚举值或 format 的 `type: object`（13 个失败用例）。`*args` 变成必填字符串，`**kwargs` 变成必填字符串属性。
- **Pydantic AI 2.77.0。** 如果工具恰好只有一个模型类参数，工具 schema 会直接使用该模型的 schema，参数名消失，字段变成顶层属性（5 个失败用例）。`_function_schema.py` 里这是有意为之。工具函数抛出的异常会从 `Agent.run_sync` 传出（`err_tool_exception`、`loop_tool_exception`）。校验重试消息点了参数名，但没有点工具名（5 个 error-feedback 用例）。
- **LangChain 1.8.5 与 LangGraph 1.2.24。** 畸形 JSON 参数被接受（`err_malformed_json` 的记录是 “no error was produced; the tool call was accepted”）。虚构参数 `planet` 没有产生可执行的错误说明，`get_weather` 仍被调用（`err_invented_arg`、`loop_invented_arg`）。工具抛出的 `RuntimeError` 会中止循环（`loop_tool_exception`）。
- **openai-agents 0.26.1。** 6 个 error-feedback 用例全部失败，因为模型可见文本没有点名工具和/或参数。`loop_unknown_tool` 以 `ModelBehaviorError: Tool not_a_real_tool not found in agent toolcompat` 中止。
- **DSPy 3.5.0。** 畸形 JSON 参数会从工具调用路径抛出 `ValidationError`，而不是把错误返回给模型（`err_malformed_json`、`loop_malformed_json`）。`sig_recursive` 触发 `RecursionError`。文档字符串里的 `Args:` 文本没有写到属性上（`sig_docstring_args`）。
- **AgentScope 2.0.12。** 若干错误字符串无法据此改正：`err_bad_enum` 返回 `purple`，`err_wrong_type` 返回 `many`。`loop_wrong_type` 在参数是字符串时仍执行了 `set_limit`。`sig_varargs` 漏掉了 `words`。
- **FastMCP 4.2.6。** 非法 JSON 参数没有返回给模型（`err_malformed_json`）。`strict_defaults` 仍保留 `default`，并且没有把每个属性列入 `required`。

`FINDINGS.md` 的 harness audit 还记录了公布这些分数之前已经修掉的适配器问题，包括共享 fixture 里的 CrewAI 延迟注解、CrewAI 循环路径、smolagents 的脚本化结束方式，以及 LangChain 畸形 JSON 的消息构造。

## 如何复现

本仓库没有发布到 PyPI。PyPI 上的 `toolcompat` 是另一个无关软件包。

```bash
pip install "git+https://github.com/mengchen-atx/toolcompat.git"
```

如果从检出目录安装，先装基准本身，再一次只装一个框架 extra。各框架的依赖钉扎互相冲突，需要分开的环境。

```bash
pip install -e ".[dev]"
toolcompat run --framework reference --out results/

pip install -e ".[dev,langchain]"
toolcompat run --framework langchain --out results/
```

用已提交的 JSON 重新生成 README 表格和静态排行榜：

```bash
python scripts/render_results.py results README.md
python scripts/render_site.py results FINDINGS.md _site README.md
python scripts/freeze_results.py --check
```

冻结快照记录了 Python 3.12.15、46 个用例、各框架版本，以及 `results/*.json` 的 SHA-256。如果这些文件、冻结副本或 README 表格发生漂移，检查会失败。

仓库目前没有启用 GitHub Pages，因此 `https://mengchen-atx.github.io/toolcompat/` 现在返回 404。排行榜 HTML 仍可由 `scripts/render_site.py` 在本地生成。

## 检查你自己的工具

```bash
toolcompat check my_package.tools:get_weather
toolcompat check path/to/tools.py:get_weather
toolcompat check examples/check_tools.py:get_weather
```

当每个已安装的转换器都产出合法 schema，并且在属性名、必填名和 JSON 类型上与对照实现一致时，`toolcompat check` 退出码为 0。schema 有问题则退出 1；目标无法导入则退出 2。即使没装框架 extra，命令仍会给对照实现打分，并注明各个 extra 未安装。

`check` 不运行工具循环。循环和错误回传由 `toolcompat run` 评分。

用于执行这些命令并解释报告的 Agent Skill 在 [`skills/toolcompat/SKILL.md`](../../skills/toolcompat/SKILL.md)。安装说明见 [README](../../README.md)。

## 范围限制

- 分数只适用于本快照钉扎的版本，不代表之后的发行版。
- 通过率排除了 `n/a`。在把第 1 名理解成“通过用例最多”之前，先比较计入用例数。
- 套件是确定性、脚本化的，不衡量模型质量。
- 失败记录在本仓库中。本仓库不会把它们提交为上游 issue。
