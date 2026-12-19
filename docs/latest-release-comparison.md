# Latest-stable rerun versus the frozen published snapshot

This comparison records a real `toolcompat run` of each scored framework at the
latest stable PyPI release on 2026-12-19. The published snapshot stays in
[`results/frozen/`](../results/frozen/), and the README results table stays frozen.
Verify the published snapshot with `python scripts/freeze_results.py --check`.
Regenerate this document with `python scripts/compare_latest.py --write`.

Counts below are recomputed from case statuses. Pass rate uses the published
formula `pass / (pass + fail)`. `n/a` and `skipped` stay excluded. The ranking
method is unchanged.

## Method

- ToolCompat 0.2.0.
- Latest reruns used Python 3.12.3. The frozen snapshot used Python 3.12.15.
- Install the published harness pin pydantic==2.12.5 first. Retry without that pin only if the latest framework cannot install with it. Every latest environment resolved pydantic 2.12.5.
- Each framework ran in its own virtual environment because latest dependency pins conflict.
- Companion packages required by the existing adapters used the latest compatible stable release.
- The `langchain` row is scored as `langchain-core`. PyPI `langchain` 1.7.0 is a separate package.
- Adapters, cases, and ranking were not changed for this rerun.

## Scores

| Framework | Pinned | Latest | Pinned pass | Pinned fail | Pinned n/a | Pinned skipped | Latest pass | Latest fail | Latest n/a | Latest skipped |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| agentscope | 2.0.12 | 2.0.13 | 30 | 12 | 4 | 0 | 30 | 12 | 4 | 0 |
| crewai | 1.15.47 | 1.15.54 | 24 | 18 | 4 | 0 | 25 | 17 | 4 | 0 |
| dspy | 3.5.0 | 3.5.1 | 31 | 11 | 4 | 0 | 31 | 11 | 4 | 0 |
| fastmcp | 4.2.6 | 4.2.10 | 34 | 2 | 10 | 0 | 34 | 2 | 10 | 0 |
| langchain | 1.8.5 | 1.9.5 | 38 | 8 | 0 | 0 | 38 | 8 | 0 | 0 |
| langgraph | 1.2.24 | 1.3.5 | 38 | 8 | 0 | 0 | 38 | 8 | 0 | 0 |
| openai-agents | 0.26.1 | 0.28.0 | 28 | 14 | 4 | 0 | 28 | 14 | 4 | 0 |
| pydantic-ai | 2.77.0 | 2.83.0 | 30 | 14 | 2 | 0 | 30 | 14 | 2 | 0 |
| smolagents | 1.26.0 | 1.26.1 | 19 | 23 | 4 | 0 | 19 | 23 | 4 | 0 |

## Failing cases that changed

| Framework | Case | Pinned status | Latest status | Pinned error | Latest error |
| --- | --- | --- | --- | --- | --- |
| crewai | `sig_list_dict` | fail | pass | labeled.items.additionalProperties does not declare integer (observed False) | — |

## Frameworks whose case statuses and errors held

These latest releases reproduced the frozen case statuses and error strings: `agentscope`, `dspy`, `fastmcp`, `langchain`, `langgraph`, `openai-agents`, `pydantic-ai`, `smolagents`.

## Could not install or run

Every latest stable framework installed and completed `toolcompat run`.

## Notes from the rerun

- `crewai`: The first toolcompat run wrote results/latest/crewai.json and then the interpreter aborted on shutdown with exit 134.
- `crewai`: A second run with stdin closed exited 0 and reproduced the same case statuses and errors. The committed JSON is that second run.
- `crewai`: sig_list_dict passed on 1.15.54. The observed schema for that case set function.strict to false and kept labeled.items.additionalProperties as integer. Other previously failing CrewAI signature cases still emitted the pinned strict rewrite.
- `crewai`: case status changed for `sig_list_dict`.
- `langchain`: The published langchain row is labeled with the langchain-core version.
- `langchain`: PyPI langchain 1.7.0 is a separate distribution. The adapter scores langchain-core, LangGraph, langchain-anthropic, and langchain-mcp-adapters.
- DSPy error and loop observations still include interpreter traceback paths. Those paths differ from the frozen files because the rerun used a different virtualenv. Case statuses and scored error strings did not change.
- `n/a` reason strings still name the pinned versions because the adapters were left unchanged for this comparison.
