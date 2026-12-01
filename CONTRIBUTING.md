# Contributing to ToolCompat

ToolCompat compares agent frameworks on tool-schema translation and tool-loop behavior. A change is useful when it makes that comparison more accurate. It is not useful when it hides a real framework bug to make a row greener.

## Setup

```bash
uv venv
uv pip install -e ".[dev]"
pytest
ruff check src tests scripts
ruff format src tests scripts
```

Python 3.10+ is required. The `langchain` extra requires Python 3.11+ because that is what `langchain-core==1.8.5` requires. Install framework extras separately when you touch an adapter:

```bash
uv pip install -e ".[dev,dspy]"
uv pip install -e ".[dev,langchain]"
uv pip install -e ".[dev,openai-agents]"
```

Versions in `pyproject.toml` are pinned on purpose. Bump a pin in its own change and regenerate `results/<framework>.json` with `toolcompat run`.

## The contract

Cases live in `src/toolcompat/cases/suite/`. The `reference` adapter is the spec oracle: `pytest` requires it to pass the whole suite. Do not weaken a case because a framework fails it. Record the failure.

- **signature** — non-strict Chat Completions parameters. Required vs optional follows "no default" vs "has a default". `T | None` is nullable. `*args` is an array, or conversion raises an error that names the parameter. `**kwargs` sets `additionalProperties` to the value schema, or conversion raises an error that names it. Enum **values** are expected, not member names. Docstring checks look at Google-style `Args:` text.
- **schema_validity** — structural acceptance only. OpenAI strict mode is `src/toolcompat/validators/strict_openai.py` (closed objects, every property required, the subset documented for Structured Outputs). Anthropic and MCP checks run only when the adapter returns a document; `None` is `n/a`.
- **loop** — one scripted turn. `skipped` with a `TODO:` reason when the adapter has no loop hook. A skipped case must not be reported as a pass.
- **error_feedback** — the model-facing string must name the tool and the argument and be actionable (`missing`, `invalid`, `expected`, …). An uncaught exception is a fail (`returned_to_model=False`).

`toolcompat run` exits 0 when it finishes writing JSON, including when cases fail. A non-zero exit means the harness itself broke or the requested extra is not installed.

## Add a case

1. Put the function or model in `src/toolcompat/cases/fixtures.py` if it is not already there.
2. Add a module under `src/toolcompat/cases/suite/` exporting `CASE` or `CASES`.
3. Use a new lowercase id. The loader rejects duplicates and a suite under 30 cases.
4. If the body must be observed, append the function name to `fixtures.CALLS`.
5. Confirm `reference` still passes: `toolcompat run --framework reference --out results/`.

## Add a framework

1. New module in `src/toolcompat/adapters/` with `adapter()`.
2. Register it in `src/toolcompat/adapters/registry.py`.
3. Pin the package in `[project.optional-dependencies]`.
4. Add a row to the CI matrix in `.github/workflows/ci.yml`. The job installs only that extra and runs `toolcompat run --framework <name>`.
5. Return `None` from converters you do not have. Set `loop_skip_reason` starting with `TODO:` rather than faking a loop in the adapter.

Normalized OpenAI output is always:

```json
{"type": "function", "function": {"name": "", "description": "", "parameters": {}}}
```

## Results

`results/*.json` in git are the output of a local `toolcompat run`. Refresh them when the suite or an adapter changes, then:

```bash
python scripts/render_results.py results README.md
```

The renderer recomputes pass/fail/`n/a`/skipped from case statuses. Do not type numbers into the README by hand.

## Tests

`tests/` covers the harness: the strict checker, provider validators, the loader, the reference oracle, status accounting, the CLI, and the renderer. Framework jobs in CI are what execute the adapters. Keep harness tests free of optional imports so they run on a bare `pip install -e ".[dev]"`.

## Reporting issues

Use the issue templates. A framework bug report should include the case id and the `error` string from the JSON, not a paraphrase of the score.
