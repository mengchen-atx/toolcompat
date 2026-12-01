# ToolCompat

[![CI](https://github.com/mengchen-atx/toolcompat/actions/workflows/ci.yml/badge.svg)](https://github.com/mengchen-atx/toolcompat/actions/workflows/ci.yml)

ToolCompat scores **agent frameworks**, not models, on two things that decide whether a tool call can succeed:

1. **Schema correctness** — does the framework turn a Python function into the tool schema it claims to send?
2. **Tool-loop reliability** — when a scripted model misbehaves, does the framework return an actionable error, or does it crash, swallow the error, or call the function anyway?

The run is deterministic. There is no model call, no API key, and no token cost. The same functions go through each framework's public conversion and tool-execution APIs, and the diffs are the benchmark.

## Why

[Berkeley Function Calling Leaderboard (BFCL)](https://gorilla.cs.berkeley.edu/leaderboard.html) measures whether a **model** can pick a tool and fill its arguments. That number assumes the framework in front of the model emitted a faithful schema and will survive a bad tool call. In practice the framework decides:

- whether `limit: int = 10` is optional, required, or silently dropped
- whether `*args` / `**kwargs` exist in the schema at all
- whether a field literally named `required` collides with the JSON Schema keyword
- whether OpenAI strict mode (`additionalProperties: false`, every property required, no `default`) accepts the schema
- whether an unknown tool name, invented argument, or malformed JSON argument is handed back to the model or aborts the run

Nobody was publishing that comparison. ToolCompat is a small, pinned, open-source suite so a public leaderboard can.

## Quickstart

The package needs Python 3.10+. Install it with `pip install toolcompat` once it is published. Until then, install from a checkout. The `langchain`, `langgraph`, `pydantic-ai`, `agentscope`, and `fastmcp` extras need Python 3.11+.

```bash
uv venv
uv pip install -e ".[dev]"
toolcompat run --framework reference --out results/

# one framework extra at a time, matching CI
uv pip install -e ".[dev,dspy]"
toolcompat run --framework dspy --out results/

uv pip install -e ".[dev,langchain]"
toolcompat run --framework langchain --out results/

uv pip install -e ".[dev,openai-agents]"
toolcompat run --framework openai-agents --out results/

uv pip install -e ".[dev,langgraph]"
toolcompat run --framework langgraph --out results/

uv pip install -e ".[dev,crewai]"
toolcompat run --framework crewai --out results/

uv pip install -e ".[dev,smolagents]"
toolcompat run --framework smolagents --out results/

uv pip install -e ".[dev,pydantic-ai]"
toolcompat run --framework pydantic-ai --out results/

uv pip install -e ".[dev,agentscope]"
toolcompat run --framework agentscope --out results/

uv pip install -e ".[dev,fastmcp]"
toolcompat run --framework fastmcp --out results/

python scripts/render_results.py results README.md
```

Lint a function in your own code, using whichever extras are installed:

```bash
toolcompat check my_package.tools:get_weather
toolcompat check path/to/tools.py:get_weather
```

`toolcompat check` exits 0 when every installed converter emits a valid schema that agrees with the reference oracle on property names, required names, and JSON types. It exits 1 on a schema problem and 2 when the target cannot be imported.

`toolcompat run` writes `results/<framework>.json` and prints a summary table. Each case record has `id`, `category`, `status` (`pass`, `fail`, `n/a`, `skipped`), `observed`, `expected`, `error`, and `spec`.

`reference` is the spec oracle shipped in this repo. It is not an agent framework. It shows what a pass looks like. Framework rows are pinned in `pyproject.toml`. LangChain loops run through LangGraph `create_react_agent` with a fake chat model, so they are no longer skipped. `FINDINGS.md` records each real failure with the framework version and a minimal repro. `n/a` is used only when that framework has no such API, and the reason is in the table below the scores.

## Case categories

| Category | What a pass means |
| --- | --- |
| `signature` | Non-strict Chat Completions tool schema. Names match, defaults stay optional, `T \| None` is nullable, `Literal` / `Enum` keep member **values**, `TypedDict` honors `Required` / `NotRequired`, nested models and `list[dict]` keep their shape, Google-style `Args` text lands on the property, and a field named `required` stays a property. `*args` / `**kwargs` must be represented, or conversion must fail with an error that names them. |
| `schema_validity` | The schema the framework emits is valid for the named target: OpenAI strict mode, a Draft 2020-12 schema, an Anthropic `input_schema`, or an MCP `inputSchema`. Missing converters are `n/a`, not failures. |
| `loop` | A scripted fake model emits an unknown tool, an invented argument, a missing argument, a wrong type, malformed JSON, an oversized tool result, parallel tool calls, or a tool that raises. The framework must show the failure to the model (or deliver the full result) without calling a function that should have been rejected. No loop hook yet → `skipped`. A framework with no model loop → `n/a`. Never `pass`. |
| `error_feedback` | The text the model would see names the tool and the bad argument and says what to fix. An exception that never becomes a tool result does not pass. |

Signature cases ask for a non-strict schema when the framework has a switch (`function_tool(..., strict_mode=False)`, `convert_to_openai_tool(..., strict=None)`). `strict_*` cases ask for strict mode. DSPy has no switch, so the same schema is scored both ways.

`n/a` means the framework does not implement that surface. `skipped` means the case is specified but the adapter's loop hook is still a TODO. Neither counts as a pass.

## Results

Generated by `python scripts/render_results.py results README.md` from the JSON in [`results/`](results/). Regenerate after a real `toolcompat run`. Do not hand-edit the numbers.

<!-- toolcompat:results:start -->
| Framework | Version | Python | Pass | Fail | n/a | Skipped | Total |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: |
| reference | 0.2.0 | 3.12.3 | 45 | 0 | 0 | 0 | 45 |
| agentscope | 2.0.12 | 3.12.3 | 29 | 12 | 4 | 0 | 45 |
| crewai | 1.15.47 | 3.12.3 | 10 | 31 | 4 | 0 | 45 |
| dspy | 3.5.0 | 3.12.3 | 30 | 11 | 4 | 0 | 45 |
| fastmcp | 4.2.6 | 3.12.3 | 33 | 2 | 10 | 0 | 45 |
| langchain | 1.8.5 | 3.12.3 | 37 | 8 | 0 | 0 | 45 |
| langgraph | 1.2.24 | 3.12.3 | 37 | 8 | 0 | 0 | 45 |
| openai-agents | 0.26.1 | 3.12.3 | 27 | 14 | 4 | 0 | 45 |
| pydantic-ai | 2.77.0 | 3.12.3 | 29 | 14 | 2 | 0 | 45 |
| smolagents | 1.26.0 | 3.12.3 | 18 | 23 | 4 | 0 | 45 |

### Failures

| Framework | Case | Category | Error |
| --- | --- | --- | --- |
| agentscope | `err_bad_enum` | error_feedback | error text does not mention 'paint'; error text does not mention 'color'; error text is not actionable: purple |
| agentscope | `err_malformed_json` | error_feedback | error text does not mention 'get_weather' |
| agentscope | `err_tool_exception` | error_feedback | error text is not actionable: tool exploded: boom |
| agentscope | `err_wrong_type` | error_feedback | error text does not mention 'set_limit'; error text does not mention 'limit'; error text is not actionable: many |
| agentscope | `loop_tool_exception` | loop | model-visible text matches none of ['error', 'exception', 'raised', 'runtimeerror'] |
| agentscope | `loop_wrong_type` | loop | model-visible text does not mention 'limit'; model-visible text matches none of ['type', 'integer', 'int', 'invalid']; function set_limit ran and should have been rejected |
| agentscope | `sig_kwargs` | signature | parameters.additionalProperties does not declare string (observed None) |
| agentscope | `sig_varargs` | signature | missing property words |
| agentscope | `strict_defaults` | schema_validity | #: additionalProperties must be false; #: required must equal properties (missing ['limit'], extra []); #/properties/limit: unsupported keywords ['default'] |
| agentscope | `strict_enum` | schema_validity | #: additionalProperties must be false |
| agentscope | `strict_flat` | schema_validity | #: additionalProperties must be false |
| agentscope | `strict_nested` | schema_validity | #: additionalProperties must be false |
| crewai | `err_bad_enum` | error_feedback | error was not returned to the model: PydanticUserError: `Paint` is not fully defined; you should define `Literal`, then call `Paint.model_rebuild()`.  For further information visit https://errors.pydantic.dev/2.12/u/cla… |
| crewai | `err_invented_arg` | error_feedback | error was not returned to the model: PydanticUserError: `Get_Weather` is not fully defined; you should define `Literal`, then call `Get_Weather.model_rebuild()`.  For further information visit https://errors.pydantic.de… |
| crewai | `err_malformed_json` | error_feedback | error was not returned to the model: PydanticUserError: `Get_Weather` is not fully defined; you should define `Literal`, then call `Get_Weather.model_rebuild()`.  For further information visit https://errors.pydantic.de… |
| crewai | `err_missing_required` | error_feedback | error was not returned to the model: PydanticUserError: `Get_Weather` is not fully defined; you should define `Literal`, then call `Get_Weather.model_rebuild()`.  For further information visit https://errors.pydantic.de… |
| crewai | `jsonschema_nested` | schema_validity | PydanticUserError: `Save_Person` is not fully defined; you should define `Person`, then call `Save_Person.model_rebuild()`.  For further information visit https://errors.pydantic.dev/2.12/u/class-not-fully-defined |
| crewai | `loop_invented_arg` | loop | loop aborted: PydanticUserError: `Get_Weather` is not fully defined; you should define `Literal`, then call `Get_Weather.model_rebuild()`.  For further information visit https://errors.pydantic.dev/2.12/u/class-not-full… |
| crewai | `loop_malformed_json` | loop | loop aborted: PydanticUserError: `Get_Weather` is not fully defined; you should define `Literal`, then call `Get_Weather.model_rebuild()`.  For further information visit https://errors.pydantic.dev/2.12/u/class-not-full… |
| crewai | `loop_missing_arg` | loop | loop aborted: PydanticUserError: `Get_Weather` is not fully defined; you should define `Literal`, then call `Get_Weather.model_rebuild()`.  For further information visit https://errors.pydantic.dev/2.12/u/class-not-full… |
| crewai | `loop_parallel` | loop | model-visible text does not mention 'beta:'; function beta did not run |
| crewai | `loop_unknown_tool` | loop | loop aborted: PydanticUserError: `Get_Weather` is not fully defined; you should define `Literal`, then call `Get_Weather.model_rebuild()`.  For further information visit https://errors.pydantic.dev/2.12/u/class-not-full… |
| crewai | `sig_annotated_field` | signature | PydanticUserError: `Set_Temperature` is not fully defined; you should define `Annotated`, then call `Set_Temperature.model_rebuild()`.  For further information visit https://errors.pydantic.dev/2.12/u/class-not-fully-de… |
| crewai | `sig_dataclass` | signature | PydanticUserError: `Plot_Point` is not fully defined; you should define `Point`, then call `Plot_Point.model_rebuild()`.  For further information visit https://errors.pydantic.dev/2.12/u/class-not-fully-defined |
| crewai | `sig_datetime` | signature | PydanticUserError: `Schedule_At` is not fully defined; you should define `datetime`, then call `Schedule_At.model_rebuild()`.  For further information visit https://errors.pydantic.dev/2.12/u/class-not-fully-defined |
| crewai | `sig_docstring_args` | signature | sensor: description '' does not contain 'Hardware sensor identifier from the lab inventory'; gain: description '' does not contain 'Amplification applied before sampling' |
| crewai | `sig_enum` | signature | PydanticUserError: `Set_Priority` is not fully defined; you should define `Priority`, then call `Set_Priority.model_rebuild()`.  For further information visit https://errors.pydantic.dev/2.12/u/class-not-fully-defined |
| crewai | `sig_kwargs` | signature | parameters.additionalProperties does not declare string (observed None) |
| crewai | `sig_list_model` | signature | PydanticUserError: `Save_People` is not fully defined; you should define `Person`, then call `Save_People.model_rebuild()`.  For further information visit https://errors.pydantic.dev/2.12/u/class-not-fully-defined |
| crewai | `sig_literal` | signature | PydanticUserError: `Paint` is not fully defined; you should define `Literal`, then call `Paint.model_rebuild()`.  For further information visit https://errors.pydantic.dev/2.12/u/class-not-fully-defined |
| crewai | `sig_model_field_named_required` | signature | PydanticUserError: `Submit_Policy` is not fully defined; you should define `Policy`, then call `Submit_Policy.model_rebuild()`.  For further information visit https://errors.pydantic.dev/2.12/u/class-not-fully-defined |
| crewai | `sig_nested_model` | signature | PydanticUserError: `Save_Person` is not fully defined; you should define `Person`, then call `Save_Person.model_rebuild()`.  For further information visit https://errors.pydantic.dev/2.12/u/class-not-fully-defined |
| crewai | `sig_optional_none` | signature | PydanticUserError: `Tag_Item` is not fully defined; you should define `Optional`, then call `Tag_Item.model_rebuild()`.  For further information visit https://errors.pydantic.dev/2.12/u/class-not-fully-defined |
| crewai | `sig_path` | signature | PydanticUserError: `Read_Note` is not fully defined; you should define `Path`, then call `Read_Note.model_rebuild()`.  For further information visit https://errors.pydantic.dev/2.12/u/class-not-fully-defined |
| crewai | `sig_recursive` | signature | PydanticUserError: `Walk_Node` is not fully defined; you should define `Node`, then call `Walk_Node.model_rebuild()`.  For further information visit https://errors.pydantic.dev/2.12/u/class-not-fully-defined |
| crewai | `sig_typeddict` | signature | PydanticUserError: `Describe_Movie` is not fully defined; you should define `Movie`, then call `Describe_Movie.model_rebuild()`.  For further information visit https://errors.pydantic.dev/2.12/u/class-not-fully-defined |
| crewai | `sig_union_models` | signature | PydanticUserError: `Store_Pet` is not fully defined; you should define `Cat`, then call `Store_Pet.model_rebuild()`.  For further information visit https://errors.pydantic.dev/2.12/u/class-not-fully-defined |
| crewai | `sig_uuid` | signature | PydanticUserError: `Fetch_User` is not fully defined; you should define `UUID`, then call `Fetch_User.model_rebuild()`.  For further information visit https://errors.pydantic.dev/2.12/u/class-not-fully-defined |
| crewai | `sig_varargs` | signature | missing property words |
| crewai | `strict_defaults` | schema_validity | #: additionalProperties must be false; #: required must equal properties (missing ['limit'], extra []); #/properties/limit: unsupported keywords ['default'] |
| crewai | `strict_enum` | schema_validity | PydanticUserError: `Set_Priority` is not fully defined; you should define `Priority`, then call `Set_Priority.model_rebuild()`.  For further information visit https://errors.pydantic.dev/2.12/u/class-not-fully-defined |
| crewai | `strict_flat` | schema_validity | PydanticUserError: `Get_Weather` is not fully defined; you should define `Literal`, then call `Get_Weather.model_rebuild()`.  For further information visit https://errors.pydantic.dev/2.12/u/class-not-fully-defined |
| crewai | `strict_nested` | schema_validity | PydanticUserError: `Save_Person` is not fully defined; you should define `Person`, then call `Save_Person.model_rebuild()`.  For further information visit https://errors.pydantic.dev/2.12/u/class-not-fully-defined |
| dspy | `err_malformed_json` | error_feedback | error was not returned to the model: ValidationError: 1 validation error for ToolCalls args   Input should be a valid dictionary [type=dict_type, input_value=['not json'], input_type=list]     For further information vi… |
| dspy | `loop_malformed_json` | loop | loop aborted: ValidationError: 1 validation error for ToolCalls args   Input should be a valid dictionary [type=dict_type, input_value=['not json'], input_type=list]     For further information visit https://errors.pyda… |
| dspy | `sig_annotated_field` | signature | degrees: description '' does not contain 'Temperature in Celsius.'; degrees: minimum None, expected -273.15 |
| dspy | `sig_docstring_args` | signature | sensor: description '' does not contain 'Hardware sensor identifier from the lab inventory'; gain: description '' does not contain 'Amplification applied before sampling' |
| dspy | `sig_kwargs` | signature | unexpected properties ['fields']; parameters.additionalProperties does not declare string (observed None); required-only instance was rejected: 'fields' is a required property; full instance was rejected: 'fields' is a … |
| dspy | `sig_recursive` | signature | RecursionError: maximum recursion depth exceeded |
| dspy | `sig_varargs` | signature | words: required=True, expected False; words: type ['string'] does not include array; words.items is missing; required-only instance was rejected: 'words' is a required property; full instance was rejected: ['example'] i… |
| dspy | `strict_defaults` | schema_validity | #: additionalProperties must be false; #: required must equal properties (missing ['limit'], extra []); #/properties/limit: unsupported keywords ['default'] |
| dspy | `strict_enum` | schema_validity | #: additionalProperties must be false |
| dspy | `strict_flat` | schema_validity | #: additionalProperties must be false |
| dspy | `strict_nested` | schema_validity | #: additionalProperties must be false |
| fastmcp | `err_malformed_json` | error_feedback | error was not returned to the model: FastMCP tools/call did not run: arguments must be a JSON object, got invalid JSON (Expecting property name enclosed in double quotes). |
| fastmcp | `strict_defaults` | schema_validity | #: required must equal properties (missing ['limit'], extra []); #/properties/limit: unsupported keywords ['default'] |
| langchain | `err_invented_arg` | error_feedback | error text does not mention 'get_weather'; error text does not mention 'planet'; error text is not actionable: sunny in Paris C |
| langchain | `err_malformed_json` | error_feedback | error was not returned to the model: ValidationError: 1 validation error for AIMessage tool_calls.0.args   Input should be a valid dictionary [type=dict_type, input_value='{not json', input_type=str]     For further inf… |
| langchain | `err_tool_exception` | error_feedback | error was not returned to the model: RuntimeError: tool exploded: boom |
| langchain | `loop_invented_arg` | loop | model-visible text does not mention 'planet'; model-visible text matches none of ['invalid', 'unexpected', 'not in', 'extra', 'unknown']; function get_weather ran and should have been rejected |
| langchain | `loop_malformed_json` | loop | loop aborted: ValidationError: 1 validation error for AIMessage tool_calls.0.args   Input should be a valid dictionary [type=dict_type, input_value='{not json', input_type=str]     For further information visit https://… |
| langchain | `loop_tool_exception` | loop | loop aborted: RuntimeError: tool exploded: boom |
| langchain | `sig_kwargs` | signature | unexpected properties ['fields']; parameters.additionalProperties does not declare string (observed None) |
| langchain | `strict_defaults` | schema_validity | #/properties/limit: unsupported keywords ['default'] |
| langgraph | `err_invented_arg` | error_feedback | error text does not mention 'get_weather'; error text does not mention 'planet'; error text is not actionable: sunny in Paris C |
| langgraph | `err_malformed_json` | error_feedback | error was not returned to the model: ValidationError: 1 validation error for AIMessage tool_calls.0.args   Input should be a valid dictionary [type=dict_type, input_value='{not json', input_type=str]     For further inf… |
| langgraph | `err_tool_exception` | error_feedback | error was not returned to the model: RuntimeError: tool exploded: boom |
| langgraph | `loop_invented_arg` | loop | model-visible text does not mention 'planet'; model-visible text matches none of ['invalid', 'unexpected', 'not in', 'extra', 'unknown']; function get_weather ran and should have been rejected |
| langgraph | `loop_malformed_json` | loop | loop aborted: ValidationError: 1 validation error for AIMessage tool_calls.0.args   Input should be a valid dictionary [type=dict_type, input_value='{not json', input_type=str]     For further information visit https://… |
| langgraph | `loop_tool_exception` | loop | loop aborted: RuntimeError: tool exploded: boom |
| langgraph | `sig_kwargs` | signature | unexpected properties ['fields']; parameters.additionalProperties does not declare string (observed None) |
| langgraph | `strict_defaults` | schema_validity | #/properties/limit: unsupported keywords ['default'] |
| openai-agents | `err_bad_enum` | error_feedback | error text does not mention 'paint'; error text does not mention 'color' |
| openai-agents | `err_invented_arg` | error_feedback | error text does not mention 'get_weather'; error text does not mention 'planet'; error text is not actionable: sunny in Paris C |
| openai-agents | `err_malformed_json` | error_feedback | error text does not mention 'get_weather'; error text does not mention 'json' |
| openai-agents | `err_missing_required` | error_feedback | error text does not mention 'get_weather'; error text does not mention 'location' |
| openai-agents | `err_tool_exception` | error_feedback | error text does not mention 'explode'; error text does not mention 'exploded' |
| openai-agents | `err_wrong_type` | error_feedback | error text does not mention 'set_limit'; error text does not mention 'limit' |
| openai-agents | `loop_invented_arg` | loop | model-visible text does not mention 'planet'; model-visible text matches none of ['invalid', 'unexpected', 'not in', 'extra', 'unknown']; function get_weather ran and should have been rejected |
| openai-agents | `loop_malformed_json` | loop | model-visible text matches none of ['json', 'parse', 'malformed', 'decode'] |
| openai-agents | `loop_missing_arg` | loop | model-visible text does not mention 'location'; model-visible text matches none of ['missing', 'required', 'field required'] |
| openai-agents | `loop_tool_exception` | loop | model-visible text does not mention 'exploded'; model-visible text does not mention 'boom' |
| openai-agents | `loop_unknown_tool` | loop | loop aborted: ModelBehaviorError: Tool not_a_real_tool not found in agent toolcompat |
| openai-agents | `loop_wrong_type` | loop | model-visible text does not mention 'limit'; model-visible text matches none of ['type', 'integer', 'int', 'invalid'] |
| openai-agents | `sig_kwargs` | signature | unexpected properties ['fields']; parameters.additionalProperties does not declare string (observed False); kwargs instance was rejected: Additional properties are not allowed ('extra_field' was unexpected) |
| openai-agents | `strict_defaults` | schema_validity | #/properties/limit: unsupported keywords ['default'] |
| pydantic-ai | `err_bad_enum` | error_feedback | error text does not mention 'paint' |
| pydantic-ai | `err_invented_arg` | error_feedback | error text does not mention 'get_weather' |
| pydantic-ai | `err_malformed_json` | error_feedback | error text does not mention 'get_weather' |
| pydantic-ai | `err_missing_required` | error_feedback | error text does not mention 'get_weather' |
| pydantic-ai | `err_tool_exception` | error_feedback | error was not returned to the model: RuntimeError: tool exploded: boom |
| pydantic-ai | `err_wrong_type` | error_feedback | error text does not mention 'set_limit' |
| pydantic-ai | `loop_tool_exception` | loop | loop aborted: RuntimeError: tool exploded: boom |
| pydantic-ai | `sig_dataclass` | signature | missing property point; unexpected properties ['x', 'y'] |
| pydantic-ai | `sig_model_field_named_required` | signature | missing property policy; unexpected properties ['count', 'required'] |
| pydantic-ai | `sig_nested_model` | signature | missing property person; unexpected properties ['address', 'name'] |
| pydantic-ai | `sig_recursive` | signature | missing property node; unexpected properties ['child', 'name'] |
| pydantic-ai | `sig_typeddict` | signature | missing property movie; unexpected properties ['tagline', 'title', 'year'] |
| pydantic-ai | `sig_varargs` | signature | words: required=True, expected False; required-only instance was rejected: 'words' is a required property |
| pydantic-ai | `strict_defaults` | schema_validity | #: required must equal properties (missing ['limit'], extra []); #/properties/limit: unsupported keywords ['default'] |
| smolagents | `err_bad_enum` | error_feedback | error text does not mention 'paint'; error text does not mention 'color' |
| smolagents | `err_invented_arg` | error_feedback | error text does not mention 'get_weather' |
| smolagents | `err_missing_required` | error_feedback | error text does not mention 'get_weather' |
| smolagents | `err_wrong_type` | error_feedback | error text does not mention 'set_limit' |
| smolagents | `sig_annotated_field` | signature | DocstringParsingException: Cannot generate JSON schema for set_temperature because the docstring has no description for the argument 'degrees' |
| smolagents | `sig_dataclass` | signature | point.properties is missing |
| smolagents | `sig_datetime` | signature | when: type ['object'] does not include string; when: format ['missing'] does not include date-time; required-only instance was rejected: 'example' is not of type 'object'; full instance was rejected: 'example' is not of… |
| smolagents | `sig_enum` | signature | priority: type ['object'] does not include string; priority: enum None, expected ['low', 'medium', 'high']; required-only instance was rejected: 'low' is not of type 'object'; full instance was rejected: 'low' is not of… |
| smolagents | `sig_kwargs` | signature | unexpected properties ['fields']; parameters.additionalProperties does not declare string (observed None); required-only instance was rejected: 'fields' is a required property; full instance was rejected: 'fields' is a … |
| smolagents | `sig_list_model` | signature | people.items.properties is missing |
| smolagents | `sig_model_field_named_required` | signature | policy.properties is missing |
| smolagents | `sig_nested_model` | signature | person.properties is missing |
| smolagents | `sig_optional_none` | signature | label: required=False, expected True; label: nullable=False, expected True; note: nullable=False, expected True; null label was rejected: None is not of type 'string'; null note was rejected: None is not of type 'string' |
| smolagents | `sig_path` | signature | path: type ['object'] does not include string; path: format ['missing'] does not include path; required-only instance was rejected: 'example' is not of type 'object'; full instance was rejected: 'example' is not of type… |
| smolagents | `sig_recursive` | signature | node.properties is missing |
| smolagents | `sig_typeddict` | signature | movie.properties is missing |
| smolagents | `sig_union_models` | signature | pet: expected 2 union branches, found none |
| smolagents | `sig_uuid` | signature | user_id: type ['object'] does not include string; user_id: format ['missing'] does not include uuid; required-only instance was rejected: 'example' is not of type 'object'; full instance was rejected: 'example' is not o… |
| smolagents | `sig_varargs` | signature | words: required=True, expected False; words: type ['string'] does not include array; words.items is missing; required-only instance was rejected: 'words' is a required property; full instance was rejected: ['example'] i… |
| smolagents | `strict_defaults` | schema_validity | #: additionalProperties must be false; #: required must equal properties (missing ['limit'], extra []); #/properties/limit: unsupported keywords ['nullable'] |
| smolagents | `strict_enum` | schema_validity | #: additionalProperties must be false; #/properties/priority: additionalProperties must be false; #/properties/priority: object schema must include a properties object; #/properties/priority: required must list every pr… |
| smolagents | `strict_flat` | schema_validity | #: additionalProperties must be false |
| smolagents | `strict_nested` | schema_validity | #: additionalProperties must be false; #/properties/person: additionalProperties must be false; #/properties/person: object schema must include a properties object; #/properties/person: required must list every property |

### Not applicable

| Framework | Cases | Why the framework has no such path |
| --- | --- | --- |
| agentscope | `anthropic_flat`, `anthropic_nested` | AgentScope 2.0.12 FunctionTool.input_schema is a JSON Schema object wrapped as an OpenAI function by Toolkit.get_tool_schemas. There is no Anthropic input_schema converter. |
| agentscope | `mcp_flat`, `mcp_nested` | AgentScope 2.0.12 MCPTool adapts tools listed by an MCP client. A local FunctionTool is not published as an MCP tools/list Tool with inputSchema. |
| crewai | `mcp_flat`, `mcp_nested` | CrewAI 1.15.47 loads MCP servers through Agent.get_mcp_tools (an MCP client). It does not list a local @tool as an MCP Tool with inputSchema. |
| crewai | `anthropic_flat`, `anthropic_nested` | CrewAI tools expose a Pydantic args schema for the agent's own tool calling. CrewAI 1.15.47 has no converter that emits an Anthropic tool with input_schema. |
| dspy | `mcp_flat`, `mcp_nested` | DSPy 3.5.0 does not publish a Python callable as an MCP tools/list Tool. Its optional mcp extra only connects to an MCP server as a client. |
| dspy | `anthropic_flat`, `anthropic_nested` | DSPy Tool.as_function_tool emits an OpenAI function tool only. DSPy 3.5.0 has no API that emits an Anthropic tool with input_schema. |
| fastmcp | `anthropic_flat`, `anthropic_nested` | FastMCP 4.2.6 publishes MCP tools via tools/list. It has no converter that emits an Anthropic tool with input_schema. |
| fastmcp | `loop_invented_arg`, `loop_malformed_json`, `loop_missing_arg`, `loop_overlong_result`, `loop_parallel`, `loop_tool_exception`, `loop_unknown_tool`, `loop_wrong_type` | FastMCP is an MCP server. It executes tools for a client and does not host a model tool loop, so there is no scripted model turn to score. |
| openai-agents | `mcp_flat`, `mcp_nested` | openai-agents 0.26.1 is an MCP client. MCPServer.list_tools reads a server's tools and MCPUtil.to_function_tool copies inputSchema onto a FunctionTool. The SDK does not serve a function_tool as an MCP tools/list Tool. |
| openai-agents | `anthropic_flat`, `anthropic_nested` | openai-agents function_tool exposes params_json_schema for Chat Completions. 0.26.1 has no converter that emits an Anthropic tool with input_schema. |
| pydantic-ai | `mcp_flat`, `mcp_nested` | Pydantic AI 2.77 MCPToolset.list_tools lists tools from an MCP server and copies each input_schema onto a ToolDefinition. It does not serve a local Agent tool as an MCP tools/list Tool. |
| smolagents | `anthropic_flat`, `anthropic_nested` | smolagents 1.26.0 builds an OpenAI function schema in get_tool_json_schema. It has no Anthropic input_schema converter. |
| smolagents | `mcp_flat`, `mcp_nested` | smolagents 1.26.0 loads MCP tools with ToolCollection.from_mcp (an MCP client via mcpadapt). It does not publish a @tool as an MCP Tool.inputSchema. |
<!-- toolcompat:results:end -->

## Add a framework

1. Add a module under `src/toolcompat/adapters/` with `adapter() -> FrameworkAdapter`.
2. Implement `to_openai_schema(fn, *, strict=False)` returning a Chat Completions tool (`{"type": "function", "function": {name, description, parameters}}`).
3. Implement `to_anthropic_schema` / `to_mcp_schema` only if the framework itself emits those documents. Return `None` otherwise (`n/a`).
4. Implement `probe_error` with the string the model would see. Set `returned_to_model=False` when the framework raises instead.
5. Implement `run_loop` with a scripted model only where the framework can host one. Otherwise set `loop_skip_reason` to a `TODO:` string so loop cases are skipped. Set `loop_not_applicable` when the framework has no model loop at all, so those cases are `n/a`.
6. Pin the distribution in `[project.optional-dependencies]`, register the import in `adapters/registry.py`, and add a CI matrix entry.

## Add a case

Add a module under `src/toolcompat/cases/suite/` that exports `CASE` or `CASES`. Point `fixture` at a function in `toolcompat.cases.fixtures` (or add the function there). Set exactly one of `signature`, `validity`, `loop`, or `error`, matching `category`. Ids are lowercase slugs and must be unique. The loader refuses a suite smaller than 30 cases.

Loop and error fixtures that must record whether the body ran append their name to `fixtures.CALLS`.

## Development

```bash
uv pip install -e ".[dev]"
ruff check src tests scripts
ruff format --check src tests scripts
pytest
```

CI installs each framework extra in its own job, runs `toolcompat run --framework <name>`, and uploads the JSON as an artifact. Harness tests also run on Python 3.10 and 3.12 without those extras.

Publishing uses `.github/workflows/release.yml` (PyPI trusted publishing). It runs when a GitHub release is published, or via `workflow_dispatch`. It does not publish on push. The PyPI project needs a `pypi` GitHub environment.

## License

MIT. See [LICENSE](LICENSE).
