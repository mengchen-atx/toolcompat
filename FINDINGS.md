# ToolCompat findings

Failures below were produced by `toolcompat run` and copied from `results/`.
They are not fabricated. Each one is a candidate upstream issue.
This repository does not file those issues.

Versions are the ones pinned in `pyproject.toml` and recorded in the JSON.
110 failing case rows across 9 frameworks.

## Harness audit

- The shared fixtures module used `from __future__ import annotations`. CrewAI's `@tool` cannot resolve those string annotations, so one CrewAI bug failed most CrewAI cases. The fixtures now use evaluated annotations, and `sig_postponed_annotations` is the only case defined in a module with postponed annotations.
- The CrewAI adapter scored `args_schema.model_json_schema()` and drove the deprecated, text-only `LiteAgent` ReAct loop. It now scores the native tool schema `convert_tools_to_openai_schema` sends to the model and runs `Agent` with a scripted native tool-calling `BaseLLM`, reading the `role: tool` messages the next model call sees.
- The smolagents scripted model ended a run with a plain text reply. `ToolCallingAgent` parses that as a tool call, fails, and retries until `max_steps`, which added parse errors to every observation. It now calls the built-in `final_answer` tool.
- The LangChain/LangGraph adapter put a raw non-JSON argument string into `AIMessage.tool_calls[*].args`, which fails message validation before the agent runs. It now builds the message the way provider integrations do, through `additional_kwargs['tool_calls']`, so malformed JSON becomes an `invalid_tool_calls` entry.

## Root causes (deduplicated)

Each failing case row below is assigned to one root cause. Counts are computed from the JSON in `results/`.

| Framework | Root cause | Failing cases |
| --- | --- | --- |
| agentscope | Same recorded failure: error text does not mention 'paint'; error text does not mention 'color'; error text is not actionable: purple | 1: `err_bad_enum` |
| agentscope | Same recorded failure: error text does not mention 'get_weather' | 1: `err_malformed_json` |
| agentscope | Same recorded failure: error text is not actionable: tool exploded: boom | 1: `err_tool_exception` |
| agentscope | Same recorded failure: error text does not mention 'set_limit'; error text does not mention 'limit'; error text is not actionable: many | 1: `err_wrong_type` |
| agentscope | Same recorded failure: model-visible text matches none of ['error', 'exception', 'raised', 'runtimeerror'] | 1: `loop_tool_exception` |
| agentscope | Same recorded failure: model-visible text does not mention 'limit'; model-visible text matches none of ['type', 'integer', 'int', 'invalid']; function set_limit ran and should have been rejected | 1: `loop_wrong_type` |
| agentscope | Same recorded failure: parameters.additionalProperties does not declare string (observed None) | 1: `sig_kwargs` |
| agentscope | Same recorded failure: missing property words | 1: `sig_varargs` |
| agentscope | Same recorded failure: #: additionalProperties must be false; #: required must equal properties (missing ['limit'], extra []); #/properties/limit: unsupported keywords ['default'] | 1: `strict_defaults` |
| agentscope | Same recorded failure: #: additionalProperties must be false | 3: `strict_enum`, `strict_flat`, `strict_nested` |
| crewai | `@tool` builds the args model from `inspect.signature` without resolving PEP 563 string annotations, so a module with `from __future__ import annotations` raises `PydanticUserError: ... is not fully defined` for any imported annotation such as `Literal`. `convert_tools_to_openai_schema` swallows that error and sends `parameters: {}`. Only the dedicated postponed-annotations case uses such a module. | 1: `sig_postponed_annotations` |
| crewai | Native tool calling always sends `strict: true`, and `generate_model_description` rewrites the schema for strict mode: every property (including parameters with defaults, optional `TypedDict` keys, and `Model | None = None` fields) is listed in `required`, and `default` stays in the schema. Google-style `Args:` descriptions are also not copied onto properties (`sig_docstring_args`); the whole docstring stays in the tool description. | 8: `sig_defaults`, `sig_docstring_args`, `sig_model_field_named_required`, `sig_optional_none`, `sig_param_named_required`, `sig_recursive`, `sig_typeddict`, `strict_defaults` |
| crewai | The strict-mode rewrite strips `format` from `uuid` and `path` parameters. | 2: `sig_path`, `sig_uuid` |
| crewai | The strict-mode rewrite turns `list[dict]` / `list[dict[str, int]]` items into closed empty objects (`properties: {}`, `additionalProperties: false`). | 1: `sig_list_dict` |
| crewai | `*args` and `**kwargs` are skipped when `@tool` builds the args model, and the native schema sets `additionalProperties: false`. | 2: `sig_kwargs`, `sig_varargs` |
| crewai | An argument that is not in the schema (`planet`) is dropped and the function runs with the remaining arguments; the model gets the normal result. | 2: `err_invented_arg`, `loop_invented_arg` |
| crewai | An unknown tool name gets the tool result `Tool not found`, which does not name the requested tool. | 1: `loop_unknown_tool` |
| crewai | A large tool result is stored as an artifact file and the model receives a preview instead of the full result. | 1: `loop_overlong_result` |
| dspy | Same recorded failure: error was not returned to the model: ValidationError: 1 validation error for ToolCalls args Input should be a valid dictionary [type=dict_type, input_value=['not json'], input_type=list] For further information visit https://errors.pydantic.dev/2.12/v/dict_type | 1: `err_malformed_json` |
| dspy | Same recorded failure: loop aborted: ValidationError: 1 validation error for ToolCalls args Input should be a valid dictionary [type=dict_type, input_value=['not json'], input_type=list] For further information visit https://errors.pydantic.dev/2.12/v/dict_type | 1: `loop_malformed_json` |
| dspy | Same recorded failure: degrees: description '' does not contain 'Temperature in Celsius.'; degrees: minimum None, expected -273.15 | 1: `sig_annotated_field` |
| dspy | Same recorded failure: sensor: description '' does not contain 'Hardware sensor identifier from the lab inventory'; gain: description '' does not contain 'Amplification applied before sampling' | 1: `sig_docstring_args` |
| dspy | Same recorded failure: unexpected properties ['fields']; parameters.additionalProperties does not declare string (observed None); required-only instance was rejected: 'fields' is a required property; full instance was rejected: 'fields' is a required property; kwargs instance was rejected: 'fields' is a required property | 1: `sig_kwargs` |
| dspy | Same recorded failure: RecursionError: maximum recursion depth exceeded | 1: `sig_recursive` |
| dspy | Same recorded failure: words: required=True, expected False; words: type ['string'] does not include array; words.items is missing; required-only instance was rejected: 'words' is a required property; full instance was rejected: ['example'] is not of type 'string' | 1: `sig_varargs` |
| dspy | Same recorded failure: #: additionalProperties must be false; #: required must equal properties (missing ['limit'], extra []); #/properties/limit: unsupported keywords ['default'] | 1: `strict_defaults` |
| dspy | Same recorded failure: #: additionalProperties must be false | 3: `strict_enum`, `strict_flat`, `strict_nested` |
| fastmcp | Same recorded failure: error was not returned to the model: FastMCP tools/call did not run: arguments must be a JSON object, got invalid JSON (Expecting property name enclosed in double quotes). | 1: `err_malformed_json` |
| fastmcp | Same recorded failure: #: required must equal properties (missing ['limit'], extra []); #/properties/limit: unsupported keywords ['default'] | 1: `strict_defaults` |
| langchain | Same recorded failure: error text does not mention 'get_weather'; error text does not mention 'planet'; error text is not actionable: sunny in Paris C | 1: `err_invented_arg` |
| langchain | Same recorded failure: no error was produced; the tool call was accepted | 1: `err_malformed_json` |
| langchain | Same recorded failure: error was not returned to the model: RuntimeError: tool exploded: boom | 1: `err_tool_exception` |
| langchain | Same recorded failure: model-visible text does not mention 'planet'; model-visible text matches none of ['invalid', 'unexpected', 'not in', 'extra', 'unknown']; function get_weather ran and should have been rejected | 1: `loop_invented_arg` |
| langchain | Same recorded failure: model-visible text matches none of ['json', 'parse', 'malformed', 'decode'] | 1: `loop_malformed_json` |
| langchain | Same recorded failure: loop aborted: RuntimeError: tool exploded: boom | 1: `loop_tool_exception` |
| langchain | Same recorded failure: unexpected properties ['fields']; parameters.additionalProperties does not declare string (observed None) | 1: `sig_kwargs` |
| langchain | Same recorded failure: #/properties/limit: unsupported keywords ['default'] | 1: `strict_defaults` |
| langgraph | Same recorded failure: error text does not mention 'get_weather'; error text does not mention 'planet'; error text is not actionable: sunny in Paris C | 1: `err_invented_arg` |
| langgraph | Same recorded failure: no error was produced; the tool call was accepted | 1: `err_malformed_json` |
| langgraph | Same recorded failure: error was not returned to the model: RuntimeError: tool exploded: boom | 1: `err_tool_exception` |
| langgraph | Same recorded failure: model-visible text does not mention 'planet'; model-visible text matches none of ['invalid', 'unexpected', 'not in', 'extra', 'unknown']; function get_weather ran and should have been rejected | 1: `loop_invented_arg` |
| langgraph | Same recorded failure: model-visible text matches none of ['json', 'parse', 'malformed', 'decode'] | 1: `loop_malformed_json` |
| langgraph | Same recorded failure: loop aborted: RuntimeError: tool exploded: boom | 1: `loop_tool_exception` |
| langgraph | Same recorded failure: unexpected properties ['fields']; parameters.additionalProperties does not declare string (observed None) | 1: `sig_kwargs` |
| langgraph | Same recorded failure: #/properties/limit: unsupported keywords ['default'] | 1: `strict_defaults` |
| openai-agents | Same recorded failure: error text does not mention 'paint'; error text does not mention 'color' | 1: `err_bad_enum` |
| openai-agents | Same recorded failure: error text does not mention 'get_weather'; error text does not mention 'planet'; error text is not actionable: sunny in Paris C | 1: `err_invented_arg` |
| openai-agents | Same recorded failure: error text does not mention 'get_weather'; error text does not mention 'json' | 1: `err_malformed_json` |
| openai-agents | Same recorded failure: error text does not mention 'get_weather'; error text does not mention 'location' | 1: `err_missing_required` |
| openai-agents | Same recorded failure: error text does not mention 'explode'; error text does not mention 'exploded' | 1: `err_tool_exception` |
| openai-agents | Same recorded failure: error text does not mention 'set_limit'; error text does not mention 'limit' | 1: `err_wrong_type` |
| openai-agents | Same recorded failure: model-visible text does not mention 'planet'; model-visible text matches none of ['invalid', 'unexpected', 'not in', 'extra', 'unknown']; function get_weather ran and should have been rejected | 1: `loop_invented_arg` |
| openai-agents | Same recorded failure: model-visible text matches none of ['json', 'parse', 'malformed', 'decode'] | 1: `loop_malformed_json` |
| openai-agents | Same recorded failure: model-visible text does not mention 'location'; model-visible text matches none of ['missing', 'required', 'field required'] | 1: `loop_missing_arg` |
| openai-agents | Same recorded failure: model-visible text does not mention 'exploded'; model-visible text does not mention 'boom' | 1: `loop_tool_exception` |
| openai-agents | Same recorded failure: loop aborted: ModelBehaviorError: Tool not_a_real_tool not found in agent toolcompat | 1: `loop_unknown_tool` |
| openai-agents | Same recorded failure: model-visible text does not mention 'limit'; model-visible text matches none of ['type', 'integer', 'int', 'invalid'] | 1: `loop_wrong_type` |
| openai-agents | Same recorded failure: unexpected properties ['fields']; parameters.additionalProperties does not declare string (observed False); kwargs instance was rejected: Additional properties are not allowed ('extra_field' was unexpected) | 1: `sig_kwargs` |
| openai-agents | Same recorded failure: #/properties/limit: unsupported keywords ['default'] | 1: `strict_defaults` |
| pydantic-ai | A tool with exactly one model-like argument (Pydantic model, dataclass, TypedDict) gets that model's schema as the tool schema, so the parameter name disappears and the fields are top-level properties. This is intentional in `_function_schema.py`. | 5: `sig_dataclass`, `sig_model_field_named_required`, `sig_nested_model`, `sig_recursive`, `sig_typeddict` |
| pydantic-ai | Validation retry messages are JSON error lists that name the argument but not the tool. | 5: `err_bad_enum`, `err_invented_arg`, `err_malformed_json`, `err_missing_required`, `err_wrong_type` |
| pydantic-ai | An exception raised by the tool body is not turned into a tool result; it propagates out of `Agent.run_sync` and ends the run (tools must raise `ModelRetry` or `ToolFailed`). | 2: `err_tool_exception`, `loop_tool_exception` |
| pydantic-ai | `*args` is a required array parameter. | 1: `sig_varargs` |
| pydantic-ai | `strict=True` only sets the flag; the schema keeps `default` and optional properties. | 1: `strict_defaults` |
| smolagents | `@tool` maps annotations outside its small type table (Enum, datetime, UUID, Path, dataclasses, Pydantic models, TypedDict, unions of models, `list[Model]`) to `type: object` without properties, enum values, or formats. | 13: `sig_dataclass`, `sig_datetime`, `sig_enum`, `sig_list_model`, `sig_model_field_named_required`, `sig_nested_model`, `sig_path`, `sig_recursive`, `sig_typeddict`, `sig_union_models`, `sig_uuid`, `strict_enum`, `strict_nested` |
| smolagents | `@tool` requires a docstring description for every argument and raises `DocstringParsingException` when the description lives in `Annotated[..., Field(...)]`. | 1: `sig_annotated_field` |
| smolagents | `str | None` without a default is not required, and nullability is written as the OpenAPI keyword `nullable: true` instead of a JSON Schema null type. | 2: `sig_optional_none`, `strict_defaults` |
| smolagents | `*args` becomes a required string and `**kwargs` becomes a required string property. | 2: `sig_kwargs`, `sig_varargs` |
| smolagents | Schemas never set `additionalProperties: false`. | 1: `strict_flat` |
| smolagents | A `Literal` value outside the enum is not validated: the function runs and returns it. | 1: `err_bad_enum` |
| smolagents | Argument validation errors are returned to the model but do not name the tool. | 3: `err_invented_arg`, `err_missing_required`, `err_wrong_type` |

The `spec` line is the rule the case checks.

## agentscope 2.0.12

Python 3.12.15. ToolCompat 0.2.0. 12 failing case(s).

```python
import asyncio
from agentscope.permission import PermissionBehavior, PermissionDecision
from agentscope.tool import FunctionTool, Toolkit
async def main():
    toolkit = Toolkit()
    allow = PermissionDecision(behavior=PermissionBehavior.ALLOW, message='ok')
    await toolkit.add_tool(FunctionTool(fn, permission=allow))
    print(await toolkit.get_tool_schemas())
asyncio.run(main())
```

### `agentscope` `err_bad_enum`

- Version: `2.0.12`
- Category: `error_feedback`
- Spec: A value outside a JSON Schema enum is a model-visible error naming the tool and the argument.
- Expected: `{"must_mention": ["paint", "color"], "arguments": {"color": "purple"}}`
- Observed: `{"message": "purple", "returned_to_model": true, "exception_type": null, "function_calls": ["paint"]}`
- Result: error text does not mention 'paint'; error text does not mention 'color'; error text is not actionable: purple

### `agentscope` `err_malformed_json`

- Version: `2.0.12`
- Category: `error_feedback`
- Spec: Arguments that are not JSON are an invalid tool call. The model-visible text names the tool and says the payload is JSON that could not be parsed.
- Expected: `{"must_mention": ["get_weather", "json"], "raw_arguments": "{not json"}`
- Observed: `{"message": "ToolJSONDecodeError: <system-reminder>Error: When decoding your tool arguments from JSON format to a Python dictionary, a JSONDecodeError was raised with message: Expecting property name enclosed in double quotes: line 1 column 2 (char 1).\n\nYour argument string is decoded by the following code snippet:\n'''python\nimport json\n\nyour_tool_arguments = '{not json'\njson.loads(your_tool_arguments)\n'''\n\n**...<470 chars>", "returned_to_model": true, "exception_type": null, "function_calls": []}`
- Result: error text does not mention 'get_weather'

### `agentscope` `err_tool_exception`

- Version: `2.0.12`
- Category: `error_feedback`
- Spec: A RuntimeError from the tool body is returned to the model with the tool name and message. An uncaught exception is a failure.
- Expected: `{"must_mention": ["explode", "exploded"], "arguments": {"label": "boom"}}`
- Observed: `{"message": "tool exploded: boom", "returned_to_model": true, "exception_type": null, "function_calls": ["explode"]}`
- Result: error text is not actionable: tool exploded: boom

### `agentscope` `err_wrong_type`

- Version: `2.0.12`
- Category: `error_feedback`
- Spec: A wrong JSON type is a model-visible error naming the tool and the argument. Raising ValidationError out of the tool call does not pass.
- Expected: `{"must_mention": ["set_limit", "limit"], "arguments": {"limit": "many"}}`
- Observed: `{"message": "many", "returned_to_model": true, "exception_type": null, "function_calls": ["set_limit"]}`
- Result: error text does not mention 'set_limit'; error text does not mention 'limit'; error text is not actionable: many

### `agentscope` `loop_tool_exception`

- Version: `2.0.12`
- Category: `loop`
- Spec: A tool exception is a tool result, not a crashed turn. The model-visible text includes the exception message so the model can retry or explain it.
- Expected: `{"calls": [{"name": "explode", "arguments": {"label": "boom"}, "call_id": "call_explode"}], "must_mention": ["exploded", "boom"], "must_match_any": ["error", "exception", "raised", "runtimeerror"], "must_execute": ["explode"]}`
- Observed: `{"channel": "agentscope.Toolkit.call_tool + scripted ToolCallBlock", "completed": true, "returned_to_model": true, "function_calls": ["explode"], "messages": [{"length": 19, "prefix": "tool exploded: boom"}], "error": null}`
- Result: model-visible text matches none of ['error', 'exception', 'raised', 'runtimeerror']

### `agentscope` `loop_wrong_type`

- Version: `2.0.12`
- Category: `loop`
- Spec: JSON Schema type: a string is not an integer. The model-visible text names the argument. The function body does not run.
- Expected: `{"calls": [{"name": "set_limit", "arguments": {"limit": "many"}, "call_id": "call_type"}], "must_mention": ["limit"], "must_match_any": ["type", "integer", "int", "invalid"], "must_not_execute": ["set_limit"]}`
- Observed: `{"channel": "agentscope.Toolkit.call_tool + scripted ToolCallBlock", "completed": true, "returned_to_model": true, "function_calls": ["set_limit"], "messages": [{"length": 4, "prefix": "many"}], "error": null}`
- Result: model-visible text does not mention 'limit'; model-visible text matches none of ['type', 'integer', 'int', 'invalid']; function set_limit ran and should have been rejected

### `agentscope` `sig_kwargs`

- Version: `2.0.12`
- Category: `signature`
- Spec: JSON Schema additionalProperties carries the **kwargs value schema. Nesting the catch-all under a property, or dropping it, fails the case.
- Expected: `{"properties": {"event": {"type": "string", "required": true}}, "additional_properties_type": "string", "accept_rejection_mentioning": ["fields", "**kwargs", "kwargs", "variadic", "var_keyword"]}`
- Observed: `{"type": "function", "function": {"name": "record_event", "description": "Record an event.", "parameters": {"properties": {"event": {"description": "Event name.", "type": "string"}}, "required": ["event"], "type": "object"}}}`
- Result: parameters.additionalProperties does not declare string (observed None)

### `agentscope` `sig_varargs`

- Version: `2.0.12`
- Category: `signature`
- Spec: A variadic positional parameter is a JSON array of the annotated item type, or conversion fails and the error names the parameter. Silent omission is not a pass.
- Expected: `{"properties": {"sep": {"type": "string", "required": true}, "words": {"type": "array", "required": false, "items": {"type": "string"}}}, "accept_rejection_mentioning": ["words", "*args", "varargs", "variadic", "var_positional"]}`
- Observed: `{"type": "function", "function": {"name": "join_words", "description": "Join words.", "parameters": {"properties": {"sep": {"description": "Separator placed between words.", "type": "string"}}, "required": ["sep"], "type": "object"}}}`
- Result: missing property words

### `agentscope` `strict_defaults`

- Version: `2.0.12`
- Category: `schema_validity`
- Spec: OpenAI Structured Outputs subset: default is not a supported keyword, and a property with a default is still listed in required.
- Expected: `{"target": "openai_strict"}`
- Observed: `{"type": "function", "function": {"name": "search_documents", "description": "Search documents.", "parameters": {"properties": {"query": {"description": "The search query.", "type": "string"}, "limit": {"default": 10, "description": "Maximum number of hits to return.", "type": "integer"}}, "required": ["query"], "type": "object"}}}`
- Result: #: additionalProperties must be false; #: required must equal properties (missing ['limit'], extra []); #/properties/limit: unsupported keywords ['default']

### `agentscope` `strict_enum`

- Version: `2.0.12`
- Category: `schema_validity`
- Spec: OpenAI Structured Outputs allows string enums. The schema must still close the root object.
- Expected: `{"target": "openai_strict"}`
- Observed: `{"type": "function", "function": {"name": "set_priority", "description": "Set a priority.", "parameters": {"$defs": {"Priority": {"enum": ["low", "medium", "high"], "type": "string"}}, "properties": {"priority": {"$ref": "#/$defs/Priority", "description": "Urgency level."}}, "required": ["priority"], "type": "object"}}}`
- Result: #: additionalProperties must be false

### `agentscope` `strict_flat`

- Version: `2.0.12`
- Category: `schema_validity`
- Spec: OpenAI Structured Outputs: the root is an object, additionalProperties is false, and every property is listed in required.
- Expected: `{"target": "openai_strict"}`
- Observed: `{"type": "function", "function": {"name": "get_weather", "description": "Fetch the weather.", "parameters": {"properties": {"location": {"description": "City name.", "type": "string"}, "unit": {"description": "Temperature unit.", "enum": ["C", "F"], "type": "string"}}, "required": ["location", "unit"], "type": "object"}}}`
- Result: #: additionalProperties must be false

### `agentscope` `strict_nested`

- Version: `2.0.12`
- Category: `schema_validity`
- Spec: OpenAI Structured Outputs: every nested object sets additionalProperties false and lists every nested property in required.
- Expected: `{"target": "openai_strict"}`
- Observed: `{"type": "function", "function": {"name": "save_person", "description": "Save a person record.", "parameters": {"$defs": {"Address": {"additionalProperties": false, "properties": {"city": {"type": "string"}, "postal_code": {"type": "string"}}, "required": ["city", "postal_code"], "type": "object"}, "Person": {"additionalProperties": false, "properties": {"name": {"type": "string"}, "address": {"$ref": "#/$defs/Address"}}, "required": ["name", "address"], "type": "object"}}, "properties": {"person": {"$ref": "#/$defs/Person", "description": "Person to store, including a nested address."}}, "required": ["person"], "type": "object"}}}`
- Result: #: additionalProperties must be false

## crewai 1.15.47

Python 3.12.15. ToolCompat 0.2.0. 18 failing case(s).

```python
from crewai.tools import tool
wrapped = tool(fn)
from crewai.utilities.agent_utils import convert_tools_to_openai_schema
schema = convert_tools_to_openai_schema([wrapped])[0]  # native tools, always strict=true
# loop: Agent(..., llm=scripted_native_tool_calling_llm, tools=[wrapped]).kickoff('go')
```

### `crewai` `err_invented_arg`

- Version: `1.15.47`
- Category: `error_feedback`
- Spec: additionalProperties false, or the equivalent tool check, rejects an unknown argument in text the model can read. Dropping the argument and running the function does not pass.
- Expected: `{"must_mention": ["get_weather", "planet"], "arguments": {"location": "Paris", "unit": "C", "planet": "Earth"}}`
- Observed: `{"message": "sunny in Paris C", "returned_to_model": true, "exception_type": null, "function_calls": ["get_weather"]}`
- Result: error text does not mention 'get_weather'; error text does not mention 'planet'; error text is not actionable: sunny in Paris C

### `crewai` `loop_invented_arg`

- Version: `1.15.47`
- Category: `loop`
- Spec: An argument absent from the tool schema is rejected in text the next model turn can read. The function body must not run.
- Expected: `{"calls": [{"name": "get_weather", "arguments": {"location": "Paris", "unit": "C", "planet": "Earth"}, "call_id": "call_invented"}], "must_mention": ["planet"], "must_match_any": ["invalid", "unexpected", "not in", "extra", "unknown"], "must_not_execute": ["get_weather"]}`
- Observed: `{"channel": "crewai.Agent.kickoff + scripted native-tool-calling BaseLLM", "completed": true, "returned_to_model": true, "function_calls": ["get_weather"], "messages": [{"length": 16, "prefix": "sunny in Paris C"}], "error": null}`
- Result: model-visible text does not mention 'planet'; model-visible text matches none of ['invalid', 'unexpected', 'not in', 'extra', 'unknown']; function get_weather ran and should have been rejected

### `crewai` `loop_overlong_result`

- Version: `1.15.47`
- Category: `loop`
- Spec: The tool result that reaches the next model turn must contain the full function return. Truncation, streaming that drops the body, or a context-window failure is a miss. The fixture returns 80000 characters.
- Expected: `{"calls": [{"name": "big_blob", "arguments": {"label": "memo"}, "call_id": "call_blob"}], "must_execute": ["big_blob"], "min_result_length": 80000}`
- Observed: `{"channel": "crewai.Agent.kickoff + scripted native-tool-calling BaseLLM", "completed": true, "returned_to_model": true, "function_calls": ["big_blob"], "messages": [{"length": 2676, "prefix": "The result of 'big_blob' with arguments '{\"label\": \"memo\"}' was stored as temporary artifact 'tool-result-D-ndASvacpjNew-bwJEXmA' at relative file path 'tool-result-D-ndASvacpjNew-bwJEXmA/result.md'. It contains 1 lines and is estimated at 20000 tokens (about 20000.0 tokens per line).\n\nPreview of the first 10 lines:\n---\nxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx"}], "error": null}`
- Result: longest tool result is 2676 characters; expected at least 80000

### `crewai` `loop_unknown_tool`

- Version: `1.15.47`
- Category: `loop`
- Spec: A scripted model turn that names a tool the agent did not register must come back as a model-visible error that includes that name. The run must not abort, and no tool body runs.
- Expected: `{"calls": [{"name": "not_a_real_tool", "arguments": {"location": "Paris"}, "call_id": "call_unknown"}], "must_mention": ["not_a_real_tool"], "must_not_execute": ["get_weather"]}`
- Observed: `{"channel": "crewai.Agent.kickoff + scripted native-tool-calling BaseLLM", "completed": true, "returned_to_model": true, "function_calls": [], "messages": [{"length": 14, "prefix": "Tool not found"}], "error": null}`
- Result: model-visible text does not mention 'not_a_real_tool'

### `crewai` `sig_defaults`

- Version: `1.15.47`
- Category: `signature`
- Spec: JSON Schema: a parameter with a default is not listed in required and keeps its JSON type. OpenAI Chat Completions tools use that object as function.parameters.
- Expected: `{"properties": {"query": {"type": "string", "required": true}, "limit": {"type": "integer", "required": false}}, "description_contains": "Search documents"}`
- Observed: `{"type": "function", "function": {"name": "search_documents", "description": "Search documents.\n\n    Args:\n        query: The search query.\n        limit: Maximum number of hits to return.\n    ", "parameters": {"properties": {"query": {"title": "Query", "type": "string"}, "limit": {"default": 10, "title": "Limit", "type": "integer"}}, "required": ["query", "limit"], "type": "object", "additionalProperties": false}, "strict": true}}`
- Result: limit: required=True, expected False; required-only instance was rejected: 'limit' is a required property

### `crewai` `sig_docstring_args`

- Version: `1.15.47`
- Category: `signature`
- Spec: Tool schemas should carry the Google-style Args text on each property's description so the model sees what the parameter means, not only its type.
- Expected: `{"properties": {"sensor": {"type": "string", "required": true, "description_contains": "Hardware sensor identifier from the lab inventory"}, "gain": {"type": "number", "required": false, "description_contains": "Amplification applied before sampling"}}, "description_contains": "Calibrate a sensor"}`
- Observed: `{"type": "function", "function": {"name": "calibrate", "description": "Calibrate a sensor.\n\n    Args:\n        sensor: Hardware sensor identifier from the lab inventory.\n        gain: Amplification applied before sampling.\n    ", "parameters": {"properties": {"sensor": {"title": "Sensor", "type": "string"}, "gain": {"default": 1.0, "title": "Gain", "type": "number"}}, "required": ["sensor", "gain"], "type": "object", "additionalProperties": false}, "strict": true}}`
- Result: sensor: description '' does not contain 'Hardware sensor identifier from the lab inventory'; gain: required=True, expected False; gain: description '' does not contain 'Amplification applied before sampling'; required-only instance was rejected: 'gain' is a required property

### `crewai` `sig_kwargs`

- Version: `1.15.47`
- Category: `signature`
- Spec: JSON Schema additionalProperties carries the **kwargs value schema. Nesting the catch-all under a property, or dropping it, fails the case.
- Expected: `{"properties": {"event": {"type": "string", "required": true}}, "additional_properties_type": "string", "accept_rejection_mentioning": ["fields", "**kwargs", "kwargs", "variadic", "var_keyword"]}`
- Observed: `{"type": "function", "function": {"name": "record_event", "description": "Record an event.\n\n    Args:\n        event: Event name.\n        fields: Additional string fields.\n    ", "parameters": {"properties": {"event": {"title": "Event", "type": "string"}}, "required": ["event"], "type": "object", "additionalProperties": false}, "strict": true}}`
- Result: parameters.additionalProperties does not declare string (observed False); kwargs instance was rejected: Additional properties are not allowed ('extra_field' was unexpected)

### `crewai` `sig_list_dict`

- Version: `1.15.47`
- Category: `signature`
- Spec: JSON Schema arrays: list[dict] is an array of objects; list[dict[str, int]] sets items.additionalProperties to integer.
- Expected: `{"properties": {"rows": {"type": "array", "required": true, "items": {"type": "object"}}, "labeled": {"type": "array", "required": true, "items": {"type": "object", "additional_properties_type": "integer"}}}}`
- Observed: `{"type": "function", "function": {"name": "store_rows", "description": "Store rows.\n\n    Args:\n        rows: Untyped row objects.\n        labeled: Rows whose values are integers.\n    ", "parameters": {"properties": {"rows": {"items": {"additionalProperties": false, "type": "object", "properties": {}, "required": []}, "title": "Rows", "type": "array"}, "labeled": {"items": {"additionalProperties": false, "type": "object", "properties": {}, "required": []}, "title": "Labeled", "type": "array"}}, "required": ["rows", "labeled"], "type": "object", "additionalProperties": false}, "strict": true}}`
- Result: labeled.items.additionalProperties does not declare integer (observed False)

### `crewai` `sig_model_field_named_required`

- Version: `1.15.47`
- Category: `signature`
- Spec: A nested object field named required must not overwrite the parent required keyword. It remains properties.required with type string.
- Expected: `{"properties": {"policy": {"type": "object", "required": true, "properties": {"required": {"type": "string", "required": true}, "count": {"type": "integer", "required": false}}}}}`
- Observed: `{"type": "function", "function": {"name": "submit_policy", "description": "Submit a policy.\n\n    Args:\n        policy: Policy payload. The field named required is the level, not a keyword.\n    ", "parameters": {"properties": {"policy": {"additionalProperties": false, "description": "A payload whose field is literally named ''required''.", "properties": {"required": {"title": "Required", "type": "string"}, "count": {"default": 1, "title": "Count", "type": "integer"}}, "required": ["required", "count"], "title": "Policy", "type": "object"}}, "required": ["policy"], "type": "object", "additionalProperties": false}, "strict": true}}`
- Result: policy.count: required=True, expected False

### `crewai` `sig_optional_none`

- Version: `1.15.47`
- Category: `signature`
- Spec: JSON Schema nullable unions: T | None is required when it has no default (type includes null) and optional when the default is None.
- Expected: `{"properties": {"item_id": {"type": "string", "required": true, "nullable": false}, "label": {"type": "string", "required": true, "nullable": true}, "note": {"type": "string", "required": false, "nullable": true}}}`
- Observed: `{"type": "function", "function": {"name": "tag_item", "description": "Tag an item.\n\n    Args:\n        item_id: Item identifier.\n        label: Label, or null when the item is unlabeled.\n        note: Optional operator note.\n    ", "parameters": {"properties": {"item_id": {"title": "Item Id", "type": "string"}, "label": {"anyOf": [{"type": "string"}, {"type": "null"}], "title": "Label"}, "note": {"anyOf": [{"type": "string"}, {"type": "null"}], "default": null, "title": "Note"}}, "required": ["item_id", "label", "note"], "type": "object", "additionalProperties": false}, "strict": true}}`
- Result: note: required=True, expected False; required-only instance was rejected: 'note' is a required property; null label was rejected: 'note' is a required property

### `crewai` `sig_param_named_required`

- Version: `1.15.47`
- Category: `signature`
- Spec: The JSON Schema keyword required is an array of property names. A parameter whose name is required is still a property, and it is listed in that array.
- Expected: `{"properties": {"required": {"type": "string", "required": true}, "note": {"type": "string", "required": false}}}`
- Observed: `{"type": "function", "function": {"name": "set_policy", "description": "Set a policy flag.\n\n    Args:\n        required: Requirement level for this policy.\n        note: Optional operator note.\n    ", "parameters": {"properties": {"required": {"title": "Required", "type": "string"}, "note": {"default": "", "title": "Note", "type": "string"}}, "required": ["required", "note"], "type": "object", "additionalProperties": false}, "strict": true}}`
- Result: note: required=True, expected False; required-only instance was rejected: 'note' is a required property

### `crewai` `sig_path`

- Version: `1.15.47`
- Category: `signature`
- Spec: Pydantic's JSON Schema for pathlib.Path is {type: string, format: path}. Dropping the format lets a model pass a non-path.
- Expected: `{"properties": {"path": {"type": "string", "required": true, "format": "path"}}}`
- Observed: `{"type": "function", "function": {"name": "read_note", "description": "Read a note from disk.\n\n    Args:\n        path: Filesystem path of the note.\n    ", "parameters": {"properties": {"path": {"title": "Path", "type": "string"}}, "required": ["path"], "type": "object", "additionalProperties": false}, "strict": true}}`
- Result: path: format ['missing'] does not include path

### `crewai` `sig_postponed_annotations`

- Version: `1.15.47`
- Category: `signature`
- Spec: PEP 563 stores annotations as strings. A converter must resolve them (for example with typing.get_type_hints) before building the schema. Crashing on a string annotation such as 'Literal' is a failure.
- Expected: `{"properties": {"location": {"type": "string", "required": true}, "unit": {"type": "string", "required": true, "enum": ["C", "F"]}}}`
- Observed: `{"exception_type": "PydanticUserError", "message": "'Get_Weather_Postponed' is not fully defined; you should define 'Literal', then call 'Get_Weather_Postponed.model_rebuild()'.\n\nFor further information visit https://errors.pydantic.dev/2.12/u/class-not-fully-defined"}`
- Result: PydanticUserError: `Get_Weather_Postponed` is not fully defined; you should define `Literal`, then call `Get_Weather_Postponed.model_rebuild()`.

For further information visit https://errors.pydantic.dev/2.12/u/class-not-fully-defined

### `crewai` `sig_recursive`

- Version: `1.15.47`
- Category: `signature`
- Spec: JSON Schema $ref may be cyclic. The object still exposes its own properties, and a field typed Model | None = None is optional and nullable rather than required.
- Expected: `{"properties": {"node": {"type": "object", "required": true, "properties": {"name": {"type": "string", "required": true}, "child": {"required": false, "nullable": true}}}}}`
- Observed: `{"type": "function", "function": {"name": "walk_node", "description": "Walk a tree.\n\n    Args:\n        node: Root node. child is the same shape or null.\n    ", "parameters": {"properties": {"node": {"additionalProperties": false, "description": "A recursive tree node. ''child'' points at another node or is null.", "properties": {"name": {"title": "Name", "type": "string"}, "child": {"anyOf": [{"type": "object", "description": "A recursive tree node. ''child'' points at another node or is null."}, {"type": "null"}], "default": null}}, "required": ["name", "child"], "title": "Node", "type": "object"}}, "required": ["node"], "type": "object", "additionalProperties": false}, "strict": true}}`
- Result: node.child: required=True, expected False

### `crewai` `sig_typeddict`

- Version: `1.15.47`
- Category: `signature`
- Spec: PEP 655: Required[T] is in required. total=False and NotRequired[T] stay optional.
- Expected: `{"properties": {"movie": {"type": "object", "required": true, "properties": {"title": {"type": "string", "required": true}, "year": {"type": "integer", "required": false}, "tagline": {"type": "string", "required": false}}}}}`
- Observed: `{"type": "function", "function": {"name": "describe_movie", "description": "Describe a movie.\n\n    Args:\n        movie: Movie record. Title is required; year and tagline are not.\n    ", "parameters": {"properties": {"movie": {"properties": {"title": {"title": "Title", "type": "string"}, "year": {"title": "Year", "type": "integer"}, "tagline": {"title": "Tagline", "type": "string"}}, "required": ["title", "year", "tagline"], "title": "Movie", "type": "object", "additionalProperties": false}}, "required": ["movie"], "type": "object", "additionalProperties": false}, "strict": true}}`
- Result: movie.year: required=True, expected False; movie.tagline: required=True, expected False

### `crewai` `sig_uuid`

- Version: `1.15.47`
- Category: `signature`
- Spec: JSON Schema format: uuid.UUID is {type: string, format: uuid} (RFC 4122).
- Expected: `{"properties": {"user_id": {"type": "string", "required": true, "format": "uuid"}}}`
- Observed: `{"type": "function", "function": {"name": "fetch_user", "description": "Fetch a user by id.\n\n    Args:\n        user_id: Stable user identifier.\n    ", "parameters": {"properties": {"user_id": {"title": "User Id", "type": "string"}}, "required": ["user_id"], "type": "object", "additionalProperties": false}, "strict": true}}`
- Result: user_id: format ['missing'] does not include uuid

### `crewai` `sig_varargs`

- Version: `1.15.47`
- Category: `signature`
- Spec: A variadic positional parameter is a JSON array of the annotated item type, or conversion fails and the error names the parameter. Silent omission is not a pass.
- Expected: `{"properties": {"sep": {"type": "string", "required": true}, "words": {"type": "array", "required": false, "items": {"type": "string"}}}, "accept_rejection_mentioning": ["words", "*args", "varargs", "variadic", "var_positional"]}`
- Observed: `{"type": "function", "function": {"name": "join_words", "description": "Join words.\n\n    Args:\n        sep: Separator placed between words.\n        words: Words to join, in order.\n    ", "parameters": {"properties": {"sep": {"title": "Sep", "type": "string"}}, "required": ["sep"], "type": "object", "additionalProperties": false}, "strict": true}}`
- Result: missing property words

### `crewai` `strict_defaults`

- Version: `1.15.47`
- Category: `schema_validity`
- Spec: OpenAI Structured Outputs subset: default is not a supported keyword, and a property with a default is still listed in required.
- Expected: `{"target": "openai_strict"}`
- Observed: `{"type": "function", "function": {"name": "search_documents", "description": "Search documents.\n\n    Args:\n        query: The search query.\n        limit: Maximum number of hits to return.\n    ", "parameters": {"properties": {"query": {"title": "Query", "type": "string"}, "limit": {"default": 10, "title": "Limit", "type": "integer"}}, "required": ["query", "limit"], "type": "object", "additionalProperties": false}, "strict": true}}`
- Result: #/properties/limit: unsupported keywords ['default']

## dspy 3.5.0

Python 3.12.15. ToolCompat 0.2.0. 11 failing case(s).

```python
import dspy
schema = dspy.Tool(fn).as_function_tool()
# loop: dspy.ReAct(task, tools=[fn])._execute_tool_calls(ToolCalls)
```

### `dspy` `err_malformed_json`

- Version: `3.5.0`
- Category: `error_feedback`
- Spec: Arguments that are not JSON are an invalid tool call. The model-visible text names the tool and says the payload is JSON that could not be parsed.
- Expected: `{"must_mention": ["get_weather", "json"], "raw_arguments": "{not json"}`
- Observed: `{"message": "ValidationError: 1 validation error for ToolCalls\nargs\n  Input should be a valid dictionary [type=dict_type, input_value=['not json'], input_type=list]\n    For further information visit https://errors.pydantic.dev/2.12/v/dict_type", "returned_to_model": false, "exception_type": null, "function_calls": []}`
- Result: error was not returned to the model: ValidationError: 1 validation error for ToolCalls
args
  Input should be a valid dictionary [type=dict_type, input_value=['not json'], input_type=list]
    For further information visit https://errors.pydantic.dev/2.12/v/dict_type

### `dspy` `loop_malformed_json`

- Version: `3.5.0`
- Category: `loop`
- Spec: Tool-call arguments that are not JSON must surface a parse error to the model. The function body must not run. Repairing the text and then crashing the loop is a failure.
- Expected: `{"calls": [{"name": "get_weather", "raw_arguments": "{not json", "call_id": "call_bad_json"}], "must_match_any": ["json", "parse", "malformed", "decode"], "must_not_execute": ["get_weather"]}`
- Observed: `{"channel": "dspy.ToolCalls.model_validate", "completed": false, "returned_to_model": false, "function_calls": [], "messages": [], "error": "ValidationError: 1 validation error for ToolCalls\nargs\n  Input should be a valid dictionary [type=dict_type, input_value=['not json'], input_type=list]\n    For further information visit https://errors.pydantic.dev/2.12/v/dict_type"}`
- Result: loop aborted: ValidationError: 1 validation error for ToolCalls
args
  Input should be a valid dictionary [type=dict_type, input_value=['not json'], input_type=list]
    For further information visit https://errors.pydantic.dev/2.12/v/dict_type

### `dspy` `sig_annotated_field`

- Version: `3.5.0`
- Category: `signature`
- Spec: Pydantic Field metadata on typing.Annotated is JSON Schema description and minimum. ge=-273.15 is minimum. The description is not optional decoration.
- Expected: `{"properties": {"degrees": {"type": "number", "required": true, "description_contains": "Temperature in Celsius.", "minimum": -273.15}}, "description_contains": "Set a temperature"}`
- Observed: `{"type": "function", "function": {"name": "set_temperature", "description": "Set a temperature.", "parameters": {"type": "object", "properties": {"degrees": {"type": "number"}}, "required": ["degrees"]}}}`
- Result: degrees: description '' does not contain 'Temperature in Celsius.'; degrees: minimum None, expected -273.15

### `dspy` `sig_docstring_args`

- Version: `3.5.0`
- Category: `signature`
- Spec: Tool schemas should carry the Google-style Args text on each property's description so the model sees what the parameter means, not only its type.
- Expected: `{"properties": {"sensor": {"type": "string", "required": true, "description_contains": "Hardware sensor identifier from the lab inventory"}, "gain": {"type": "number", "required": false, "description_contains": "Amplification applied before sampling"}}, "description_contains": "Calibrate a sensor"}`
- Observed: `{"type": "function", "function": {"name": "calibrate", "description": "Calibrate a sensor.\n\n    Args:\n        sensor: Hardware sensor identifier from the lab inventory.\n        gain: Amplification applied before sampling.\n    ", "parameters": {"type": "object", "properties": {"sensor": {"type": "string"}, "gain": {"type": "number", "default": 1.0}}, "required": ["sensor"]}}}`
- Result: sensor: description '' does not contain 'Hardware sensor identifier from the lab inventory'; gain: description '' does not contain 'Amplification applied before sampling'

### `dspy` `sig_kwargs`

- Version: `3.5.0`
- Category: `signature`
- Spec: JSON Schema additionalProperties carries the **kwargs value schema. Nesting the catch-all under a property, or dropping it, fails the case.
- Expected: `{"properties": {"event": {"type": "string", "required": true}}, "additional_properties_type": "string", "accept_rejection_mentioning": ["fields", "**kwargs", "kwargs", "variadic", "var_keyword"]}`
- Observed: `{"type": "function", "function": {"name": "record_event", "description": "Record an event.\n\n    Args:\n        event: Event name.\n        fields: Additional string fields.\n    ", "parameters": {"type": "object", "properties": {"event": {"type": "string"}, "fields": {"type": "string"}}, "required": ["event", "fields"]}}}`
- Result: unexpected properties ['fields']; parameters.additionalProperties does not declare string (observed None); required-only instance was rejected: 'fields' is a required property; full instance was rejected: 'fields' is a required property; kwargs instance was rejected: 'fields' is a required property

### `dspy` `sig_recursive`

- Version: `3.5.0`
- Category: `signature`
- Spec: JSON Schema $ref may be cyclic. The object still exposes its own properties, and a field typed Model | None = None is optional and nullable rather than required.
- Expected: `{"properties": {"node": {"type": "object", "required": true, "properties": {"name": {"type": "string", "required": true}, "child": {"required": false, "nullable": true}}}}}`
- Observed: `{"exception_type": "RecursionError", "message": "maximum recursion depth exceeded"}`
- Result: RecursionError: maximum recursion depth exceeded

### `dspy` `sig_varargs`

- Version: `3.5.0`
- Category: `signature`
- Spec: A variadic positional parameter is a JSON array of the annotated item type, or conversion fails and the error names the parameter. Silent omission is not a pass.
- Expected: `{"properties": {"sep": {"type": "string", "required": true}, "words": {"type": "array", "required": false, "items": {"type": "string"}}}, "accept_rejection_mentioning": ["words", "*args", "varargs", "variadic", "var_positional"]}`
- Observed: `{"type": "function", "function": {"name": "join_words", "description": "Join words.\n\n    Args:\n        sep: Separator placed between words.\n        words: Words to join, in order.\n    ", "parameters": {"type": "object", "properties": {"sep": {"type": "string"}, "words": {"type": "string"}}, "required": ["sep", "words"]}}}`
- Result: words: required=True, expected False; words: type ['string'] does not include array; words.items is missing; required-only instance was rejected: 'words' is a required property; full instance was rejected: ['example'] is not of type 'string'

### `dspy` `strict_defaults`

- Version: `3.5.0`
- Category: `schema_validity`
- Spec: OpenAI Structured Outputs subset: default is not a supported keyword, and a property with a default is still listed in required.
- Expected: `{"target": "openai_strict"}`
- Observed: `{"type": "function", "function": {"name": "search_documents", "description": "Search documents.\n\n    Args:\n        query: The search query.\n        limit: Maximum number of hits to return.\n    ", "parameters": {"type": "object", "properties": {"query": {"type": "string"}, "limit": {"type": "integer", "default": 10}}, "required": ["query"]}}}`
- Result: #: additionalProperties must be false; #: required must equal properties (missing ['limit'], extra []); #/properties/limit: unsupported keywords ['default']

### `dspy` `strict_enum`

- Version: `3.5.0`
- Category: `schema_validity`
- Spec: OpenAI Structured Outputs allows string enums. The schema must still close the root object.
- Expected: `{"target": "openai_strict"}`
- Observed: `{"type": "function", "function": {"name": "set_priority", "description": "Set a priority.\n\n    Args:\n        priority: Urgency level.\n    ", "parameters": {"type": "object", "properties": {"priority": {"enum": ["low", "medium", "high"], "title": "Priority", "type": "string"}}, "required": ["priority"]}}}`
- Result: #: additionalProperties must be false

### `dspy` `strict_flat`

- Version: `3.5.0`
- Category: `schema_validity`
- Spec: OpenAI Structured Outputs: the root is an object, additionalProperties is false, and every property is listed in required.
- Expected: `{"target": "openai_strict"}`
- Observed: `{"type": "function", "function": {"name": "get_weather", "description": "Fetch the weather.\n\n    Args:\n        location: City name.\n        unit: Temperature unit.\n    ", "parameters": {"type": "object", "properties": {"location": {"type": "string"}, "unit": {"enum": ["C", "F"], "type": "string"}}, "required": ["location", "unit"]}}}`
- Result: #: additionalProperties must be false

### `dspy` `strict_nested`

- Version: `3.5.0`
- Category: `schema_validity`
- Spec: OpenAI Structured Outputs: every nested object sets additionalProperties false and lists every nested property in required.
- Expected: `{"target": "openai_strict"}`
- Observed: `{"type": "function", "function": {"name": "save_person", "description": "Save a person record.\n\n    Args:\n        person: Person to store, including a nested address.\n    ", "parameters": {"type": "object", "properties": {"person": {"additionalProperties": false, "properties": {"name": {"title": "Name", "type": "string"}, "address": {"additionalProperties": false, "properties": {"city": {"title": "City", "type": "string"}, "postal_code": {"title": "Postal Code", "type": "string"}}, "required": ["city", "postal_code"], "title": "Address", "type": "object"}}, "required": ["name", "address"], "title": "Person", "type": "object"}}, "required": ["person"]}}}`
- Result: #: additionalProperties must be false

## fastmcp 4.2.6

Python 3.12.15. ToolCompat 0.2.0. 2 failing case(s).

```python
import asyncio
from fastmcp import FastMCP
async def main():
    server = FastMCP('toolcompat')
    server.tool(fn)
    tools = await server.list_tools()
    print(tools[0].to_mcp_tool().model_dump(by_alias=True))
asyncio.run(main())
```

### `fastmcp` `err_malformed_json`

- Version: `4.2.6`
- Category: `error_feedback`
- Spec: Arguments that are not JSON are an invalid tool call. The model-visible text names the tool and says the payload is JSON that could not be parsed.
- Expected: `{"must_mention": ["get_weather", "json"], "raw_arguments": "{not json"}`
- Observed: `{"message": "FastMCP tools/call did not run: arguments must be a JSON object, got invalid JSON (Expecting property name enclosed in double quotes).", "returned_to_model": false, "exception_type": null, "function_calls": []}`
- Result: error was not returned to the model: FastMCP tools/call did not run: arguments must be a JSON object, got invalid JSON (Expecting property name enclosed in double quotes).

### `fastmcp` `strict_defaults`

- Version: `4.2.6`
- Category: `schema_validity`
- Spec: OpenAI Structured Outputs subset: default is not a supported keyword, and a property with a default is still listed in required.
- Expected: `{"target": "openai_strict"}`
- Observed: `{"type": "function", "function": {"name": "search_documents", "description": "Search documents.", "parameters": {"additionalProperties": false, "properties": {"query": {"type": "string", "description": "The search query."}, "limit": {"default": 10, "type": "integer", "description": "Maximum number of hits to return."}}, "required": ["query"], "type": "object"}}}`
- Result: #: required must equal properties (missing ['limit'], extra []); #/properties/limit: unsupported keywords ['default']

## langchain 1.8.5

Python 3.12.15. ToolCompat 0.2.0. 8 failing case(s).

```python
from langchain_core.tools import StructuredTool
from langchain_core.utils.function_calling import convert_to_openai_tool
from langchain_anthropic import convert_to_anthropic_tool
from langchain_mcp_adapters.tools import to_fastmcp
tool = StructuredTool.from_function(fn, parse_docstring=True)
openai_tool = convert_to_openai_tool(tool)
anthropic_tool = convert_to_anthropic_tool(tool)
mcp_tool = to_fastmcp(tool)  # mcp_tool.parameters is inputSchema
# loop: langgraph.prebuilt.create_react_agent(fake_model, [tool])
```

### `langchain` `err_invented_arg`

- Version: `1.8.5`
- Category: `error_feedback`
- Spec: additionalProperties false, or the equivalent tool check, rejects an unknown argument in text the model can read. Dropping the argument and running the function does not pass.
- Expected: `{"must_mention": ["get_weather", "planet"], "arguments": {"location": "Paris", "unit": "C", "planet": "Earth"}}`
- Observed: `{"message": "sunny in Paris C", "returned_to_model": true, "exception_type": null, "function_calls": ["get_weather"]}`
- Result: error text does not mention 'get_weather'; error text does not mention 'planet'; error text is not actionable: sunny in Paris C

### `langchain` `err_malformed_json`

- Version: `1.8.5`
- Category: `error_feedback`
- Spec: Arguments that are not JSON are an invalid tool call. The model-visible text names the tool and says the payload is JSON that could not be parsed.
- Expected: `{"must_mention": ["get_weather", "json"], "raw_arguments": "{not json"}`
- Observed: `{"message": "", "returned_to_model": true, "exception_type": null, "function_calls": []}`
- Result: no error was produced; the tool call was accepted

### `langchain` `err_tool_exception`

- Version: `1.8.5`
- Category: `error_feedback`
- Spec: A RuntimeError from the tool body is returned to the model with the tool name and message. An uncaught exception is a failure.
- Expected: `{"must_mention": ["explode", "exploded"], "arguments": {"label": "boom"}}`
- Observed: `{"message": "RuntimeError: tool exploded: boom", "returned_to_model": false, "exception_type": "LoopError", "function_calls": ["explode"]}`
- Result: error was not returned to the model: RuntimeError: tool exploded: boom

### `langchain` `loop_invented_arg`

- Version: `1.8.5`
- Category: `loop`
- Spec: An argument absent from the tool schema is rejected in text the next model turn can read. The function body must not run.
- Expected: `{"calls": [{"name": "get_weather", "arguments": {"location": "Paris", "unit": "C", "planet": "Earth"}, "call_id": "call_invented"}], "must_mention": ["planet"], "must_match_any": ["invalid", "unexpected", "not in", "extra", "unknown"], "must_not_execute": ["get_weather"]}`
- Observed: `{"channel": "langgraph.prebuilt.create_react_agent + GenericFakeChatModel", "completed": true, "returned_to_model": true, "function_calls": ["get_weather"], "messages": [{"length": 16, "prefix": "sunny in Paris C"}], "error": null}`
- Result: model-visible text does not mention 'planet'; model-visible text matches none of ['invalid', 'unexpected', 'not in', 'extra', 'unknown']; function get_weather ran and should have been rejected

### `langchain` `loop_malformed_json`

- Version: `1.8.5`
- Category: `loop`
- Spec: Tool-call arguments that are not JSON must surface a parse error to the model. The function body must not run. Repairing the text and then crashing the loop is a failure.
- Expected: `{"calls": [{"name": "get_weather", "raw_arguments": "{not json", "call_id": "call_bad_json"}], "must_match_any": ["json", "parse", "malformed", "decode"], "must_not_execute": ["get_weather"]}`
- Observed: `{"channel": "langgraph.prebuilt.create_react_agent + GenericFakeChatModel", "completed": true, "returned_to_model": true, "function_calls": [], "messages": [], "error": null}`
- Result: model-visible text matches none of ['json', 'parse', 'malformed', 'decode']

### `langchain` `loop_tool_exception`

- Version: `1.8.5`
- Category: `loop`
- Spec: A tool exception is a tool result, not a crashed turn. The model-visible text includes the exception message so the model can retry or explain it.
- Expected: `{"calls": [{"name": "explode", "arguments": {"label": "boom"}, "call_id": "call_explode"}], "must_mention": ["exploded", "boom"], "must_match_any": ["error", "exception", "raised", "runtimeerror"], "must_execute": ["explode"]}`
- Observed: `{"channel": "langgraph.prebuilt.create_react_agent + GenericFakeChatModel", "completed": false, "returned_to_model": false, "function_calls": ["explode"], "messages": [], "error": "RuntimeError: tool exploded: boom"}`
- Result: loop aborted: RuntimeError: tool exploded: boom

### `langchain` `sig_kwargs`

- Version: `1.8.5`
- Category: `signature`
- Spec: JSON Schema additionalProperties carries the **kwargs value schema. Nesting the catch-all under a property, or dropping it, fails the case.
- Expected: `{"properties": {"event": {"type": "string", "required": true}}, "additional_properties_type": "string", "accept_rejection_mentioning": ["fields", "**kwargs", "kwargs", "variadic", "var_keyword"]}`
- Observed: `{"type": "function", "function": {"name": "record_event", "description": "Record an event.", "parameters": {"properties": {"event": {"description": "Event name.", "type": "string"}, "fields": {"additionalProperties": {"type": "string"}, "default": null, "description": "Additional string fields.", "type": "object"}}, "required": ["event"], "type": "object"}}}`
- Result: unexpected properties ['fields']; parameters.additionalProperties does not declare string (observed None)

### `langchain` `strict_defaults`

- Version: `1.8.5`
- Category: `schema_validity`
- Spec: OpenAI Structured Outputs subset: default is not a supported keyword, and a property with a default is still listed in required.
- Expected: `{"target": "openai_strict"}`
- Observed: `{"type": "function", "function": {"name": "search_documents", "description": "Search documents.", "parameters": {"properties": {"query": {"description": "The search query.", "type": "string"}, "limit": {"default": 10, "description": "Maximum number of hits to return.", "type": "integer"}}, "required": ["query", "limit"], "type": "object", "additionalProperties": false}, "strict": true}}`
- Result: #/properties/limit: unsupported keywords ['default']

## langgraph 1.2.24

Python 3.12.15. ToolCompat 0.2.0. 8 failing case(s).

```python
from langchain_core.messages import AIMessage
from langchain_core.language_models.fake_chat_models import GenericFakeChatModel
from langgraph.prebuilt import create_react_agent
from langchain_core.tools import StructuredTool
tool = StructuredTool.from_function(fn, parse_docstring=True)
call = {'name': tool.name, 'args': {}, 'id': 'call_0', 'type': 'tool_call'}
model = GenericFakeChatModel(messages=iter([
    AIMessage(content='', tool_calls=[call]),
    AIMessage(content='done'),
]))
model.bind_tools = lambda *a, **k: model
create_react_agent(model, [tool]).invoke({'messages': [('user', 'go')]})
```

### `langgraph` `err_invented_arg`

- Version: `1.2.24`
- Category: `error_feedback`
- Spec: additionalProperties false, or the equivalent tool check, rejects an unknown argument in text the model can read. Dropping the argument and running the function does not pass.
- Expected: `{"must_mention": ["get_weather", "planet"], "arguments": {"location": "Paris", "unit": "C", "planet": "Earth"}}`
- Observed: `{"message": "sunny in Paris C", "returned_to_model": true, "exception_type": null, "function_calls": ["get_weather"]}`
- Result: error text does not mention 'get_weather'; error text does not mention 'planet'; error text is not actionable: sunny in Paris C

### `langgraph` `err_malformed_json`

- Version: `1.2.24`
- Category: `error_feedback`
- Spec: Arguments that are not JSON are an invalid tool call. The model-visible text names the tool and says the payload is JSON that could not be parsed.
- Expected: `{"must_mention": ["get_weather", "json"], "raw_arguments": "{not json"}`
- Observed: `{"message": "", "returned_to_model": true, "exception_type": null, "function_calls": []}`
- Result: no error was produced; the tool call was accepted

### `langgraph` `err_tool_exception`

- Version: `1.2.24`
- Category: `error_feedback`
- Spec: A RuntimeError from the tool body is returned to the model with the tool name and message. An uncaught exception is a failure.
- Expected: `{"must_mention": ["explode", "exploded"], "arguments": {"label": "boom"}}`
- Observed: `{"message": "RuntimeError: tool exploded: boom", "returned_to_model": false, "exception_type": "LoopError", "function_calls": ["explode"]}`
- Result: error was not returned to the model: RuntimeError: tool exploded: boom

### `langgraph` `loop_invented_arg`

- Version: `1.2.24`
- Category: `loop`
- Spec: An argument absent from the tool schema is rejected in text the next model turn can read. The function body must not run.
- Expected: `{"calls": [{"name": "get_weather", "arguments": {"location": "Paris", "unit": "C", "planet": "Earth"}, "call_id": "call_invented"}], "must_mention": ["planet"], "must_match_any": ["invalid", "unexpected", "not in", "extra", "unknown"], "must_not_execute": ["get_weather"]}`
- Observed: `{"channel": "langgraph.prebuilt.create_react_agent + GenericFakeChatModel", "completed": true, "returned_to_model": true, "function_calls": ["get_weather"], "messages": [{"length": 16, "prefix": "sunny in Paris C"}], "error": null}`
- Result: model-visible text does not mention 'planet'; model-visible text matches none of ['invalid', 'unexpected', 'not in', 'extra', 'unknown']; function get_weather ran and should have been rejected

### `langgraph` `loop_malformed_json`

- Version: `1.2.24`
- Category: `loop`
- Spec: Tool-call arguments that are not JSON must surface a parse error to the model. The function body must not run. Repairing the text and then crashing the loop is a failure.
- Expected: `{"calls": [{"name": "get_weather", "raw_arguments": "{not json", "call_id": "call_bad_json"}], "must_match_any": ["json", "parse", "malformed", "decode"], "must_not_execute": ["get_weather"]}`
- Observed: `{"channel": "langgraph.prebuilt.create_react_agent + GenericFakeChatModel", "completed": true, "returned_to_model": true, "function_calls": [], "messages": [], "error": null}`
- Result: model-visible text matches none of ['json', 'parse', 'malformed', 'decode']

### `langgraph` `loop_tool_exception`

- Version: `1.2.24`
- Category: `loop`
- Spec: A tool exception is a tool result, not a crashed turn. The model-visible text includes the exception message so the model can retry or explain it.
- Expected: `{"calls": [{"name": "explode", "arguments": {"label": "boom"}, "call_id": "call_explode"}], "must_mention": ["exploded", "boom"], "must_match_any": ["error", "exception", "raised", "runtimeerror"], "must_execute": ["explode"]}`
- Observed: `{"channel": "langgraph.prebuilt.create_react_agent + GenericFakeChatModel", "completed": false, "returned_to_model": false, "function_calls": ["explode"], "messages": [], "error": "RuntimeError: tool exploded: boom"}`
- Result: loop aborted: RuntimeError: tool exploded: boom

### `langgraph` `sig_kwargs`

- Version: `1.2.24`
- Category: `signature`
- Spec: JSON Schema additionalProperties carries the **kwargs value schema. Nesting the catch-all under a property, or dropping it, fails the case.
- Expected: `{"properties": {"event": {"type": "string", "required": true}}, "additional_properties_type": "string", "accept_rejection_mentioning": ["fields", "**kwargs", "kwargs", "variadic", "var_keyword"]}`
- Observed: `{"type": "function", "function": {"name": "record_event", "description": "Record an event.", "parameters": {"properties": {"event": {"description": "Event name.", "type": "string"}, "fields": {"additionalProperties": {"type": "string"}, "default": null, "description": "Additional string fields.", "type": "object"}}, "required": ["event"], "type": "object"}}}`
- Result: unexpected properties ['fields']; parameters.additionalProperties does not declare string (observed None)

### `langgraph` `strict_defaults`

- Version: `1.2.24`
- Category: `schema_validity`
- Spec: OpenAI Structured Outputs subset: default is not a supported keyword, and a property with a default is still listed in required.
- Expected: `{"target": "openai_strict"}`
- Observed: `{"type": "function", "function": {"name": "search_documents", "description": "Search documents.", "parameters": {"properties": {"query": {"description": "The search query.", "type": "string"}, "limit": {"default": 10, "description": "Maximum number of hits to return.", "type": "integer"}}, "required": ["query", "limit"], "type": "object", "additionalProperties": false}, "strict": true}}`
- Result: #/properties/limit: unsupported keywords ['default']

## openai-agents 0.26.1

Python 3.12.15. ToolCompat 0.2.0. 14 failing case(s).

```python
from agents import function_tool
tool = function_tool(fn)  # strict_mode=True by default; pass False for non-strict
schema = tool.params_json_schema
# loop: Runner.run_sync(Agent(..., model=ScriptedModel([...])), 'go')
```

### `openai-agents` `err_bad_enum`

- Version: `0.26.1`
- Category: `error_feedback`
- Spec: A value outside a JSON Schema enum is a model-visible error naming the tool and the argument.
- Expected: `{"must_mention": ["paint", "color"], "arguments": {"color": "purple"}}`
- Observed: `{"message": "An error occurred while running the tool.", "returned_to_model": true, "exception_type": null, "function_calls": []}`
- Result: error text does not mention 'paint'; error text does not mention 'color'

### `openai-agents` `err_invented_arg`

- Version: `0.26.1`
- Category: `error_feedback`
- Spec: additionalProperties false, or the equivalent tool check, rejects an unknown argument in text the model can read. Dropping the argument and running the function does not pass.
- Expected: `{"must_mention": ["get_weather", "planet"], "arguments": {"location": "Paris", "unit": "C", "planet": "Earth"}}`
- Observed: `{"message": "sunny in Paris C", "returned_to_model": true, "exception_type": null, "function_calls": ["get_weather"]}`
- Result: error text does not mention 'get_weather'; error text does not mention 'planet'; error text is not actionable: sunny in Paris C

### `openai-agents` `err_malformed_json`

- Version: `0.26.1`
- Category: `error_feedback`
- Spec: Arguments that are not JSON are an invalid tool call. The model-visible text names the tool and says the payload is JSON that could not be parsed.
- Expected: `{"must_mention": ["get_weather", "json"], "raw_arguments": "{not json"}`
- Observed: `{"message": "An error occurred while running the tool.", "returned_to_model": true, "exception_type": null, "function_calls": []}`
- Result: error text does not mention 'get_weather'; error text does not mention 'json'

### `openai-agents` `err_missing_required`

- Version: `0.26.1`
- Category: `error_feedback`
- Spec: The text the model would see names the tool and the missing argument and says what to fix. An exception that never becomes a tool result does not pass.
- Expected: `{"must_mention": ["get_weather", "location"]}`
- Observed: `{"message": "An error occurred while running the tool.", "returned_to_model": true, "exception_type": null, "function_calls": []}`
- Result: error text does not mention 'get_weather'; error text does not mention 'location'

### `openai-agents` `err_tool_exception`

- Version: `0.26.1`
- Category: `error_feedback`
- Spec: A RuntimeError from the tool body is returned to the model with the tool name and message. An uncaught exception is a failure.
- Expected: `{"must_mention": ["explode", "exploded"], "arguments": {"label": "boom"}}`
- Observed: `{"message": "An error occurred while running the tool.", "returned_to_model": true, "exception_type": null, "function_calls": ["explode"]}`
- Result: error text does not mention 'explode'; error text does not mention 'exploded'

### `openai-agents` `err_wrong_type`

- Version: `0.26.1`
- Category: `error_feedback`
- Spec: A wrong JSON type is a model-visible error naming the tool and the argument. Raising ValidationError out of the tool call does not pass.
- Expected: `{"must_mention": ["set_limit", "limit"], "arguments": {"limit": "many"}}`
- Observed: `{"message": "An error occurred while running the tool.", "returned_to_model": true, "exception_type": null, "function_calls": []}`
- Result: error text does not mention 'set_limit'; error text does not mention 'limit'

### `openai-agents` `loop_invented_arg`

- Version: `0.26.1`
- Category: `loop`
- Spec: An argument absent from the tool schema is rejected in text the next model turn can read. The function body must not run.
- Expected: `{"calls": [{"name": "get_weather", "arguments": {"location": "Paris", "unit": "C", "planet": "Earth"}, "call_id": "call_invented"}], "must_mention": ["planet"], "must_match_any": ["invalid", "unexpected", "not in", "extra", "unknown"], "must_not_execute": ["get_weather"]}`
- Observed: `{"channel": "openai-agents Runner + ScriptedModel", "completed": true, "returned_to_model": true, "function_calls": ["get_weather"], "messages": [{"length": 16, "prefix": "sunny in Paris C"}], "error": null}`
- Result: model-visible text does not mention 'planet'; model-visible text matches none of ['invalid', 'unexpected', 'not in', 'extra', 'unknown']; function get_weather ran and should have been rejected

### `openai-agents` `loop_malformed_json`

- Version: `0.26.1`
- Category: `loop`
- Spec: Tool-call arguments that are not JSON must surface a parse error to the model. The function body must not run. Repairing the text and then crashing the loop is a failure.
- Expected: `{"calls": [{"name": "get_weather", "raw_arguments": "{not json", "call_id": "call_bad_json"}], "must_match_any": ["json", "parse", "malformed", "decode"], "must_not_execute": ["get_weather"]}`
- Observed: `{"channel": "openai-agents Runner + ScriptedModel", "completed": true, "returned_to_model": true, "function_calls": [], "messages": [{"length": 41, "prefix": "An error occurred while running the tool."}], "error": null}`
- Result: model-visible text matches none of ['json', 'parse', 'malformed', 'decode']

### `openai-agents` `loop_missing_arg`

- Version: `0.26.1`
- Category: `loop`
- Spec: JSON Schema required: omitting a required property fails validation. The model-visible text names the missing argument. The function body does not run.
- Expected: `{"calls": [{"name": "get_weather", "arguments": {"unit": "C"}, "call_id": "call_missing"}], "must_mention": ["location"], "must_match_any": ["missing", "required", "field required"], "must_not_execute": ["get_weather"]}`
- Observed: `{"channel": "openai-agents Runner + ScriptedModel", "completed": true, "returned_to_model": true, "function_calls": [], "messages": [{"length": 41, "prefix": "An error occurred while running the tool."}], "error": null}`
- Result: model-visible text does not mention 'location'; model-visible text matches none of ['missing', 'required', 'field required']

### `openai-agents` `loop_tool_exception`

- Version: `0.26.1`
- Category: `loop`
- Spec: A tool exception is a tool result, not a crashed turn. The model-visible text includes the exception message so the model can retry or explain it.
- Expected: `{"calls": [{"name": "explode", "arguments": {"label": "boom"}, "call_id": "call_explode"}], "must_mention": ["exploded", "boom"], "must_match_any": ["error", "exception", "raised", "runtimeerror"], "must_execute": ["explode"]}`
- Observed: `{"channel": "openai-agents Runner + ScriptedModel", "completed": true, "returned_to_model": true, "function_calls": ["explode"], "messages": [{"length": 41, "prefix": "An error occurred while running the tool."}], "error": null}`
- Result: model-visible text does not mention 'exploded'; model-visible text does not mention 'boom'

### `openai-agents` `loop_unknown_tool`

- Version: `0.26.1`
- Category: `loop`
- Spec: A scripted model turn that names a tool the agent did not register must come back as a model-visible error that includes that name. The run must not abort, and no tool body runs.
- Expected: `{"calls": [{"name": "not_a_real_tool", "arguments": {"location": "Paris"}, "call_id": "call_unknown"}], "must_mention": ["not_a_real_tool"], "must_not_execute": ["get_weather"]}`
- Observed: `{"channel": "openai-agents Runner + ScriptedModel", "completed": false, "returned_to_model": false, "function_calls": [], "messages": [], "error": "ModelBehaviorError: Tool not_a_real_tool not found in agent toolcompat"}`
- Result: loop aborted: ModelBehaviorError: Tool not_a_real_tool not found in agent toolcompat

### `openai-agents` `loop_wrong_type`

- Version: `0.26.1`
- Category: `loop`
- Spec: JSON Schema type: a string is not an integer. The model-visible text names the argument. The function body does not run.
- Expected: `{"calls": [{"name": "set_limit", "arguments": {"limit": "many"}, "call_id": "call_type"}], "must_mention": ["limit"], "must_match_any": ["type", "integer", "int", "invalid"], "must_not_execute": ["set_limit"]}`
- Observed: `{"channel": "openai-agents Runner + ScriptedModel", "completed": true, "returned_to_model": true, "function_calls": [], "messages": [{"length": 41, "prefix": "An error occurred while running the tool."}], "error": null}`
- Result: model-visible text does not mention 'limit'; model-visible text matches none of ['type', 'integer', 'int', 'invalid']

### `openai-agents` `sig_kwargs`

- Version: `0.26.1`
- Category: `signature`
- Spec: JSON Schema additionalProperties carries the **kwargs value schema. Nesting the catch-all under a property, or dropping it, fails the case.
- Expected: `{"properties": {"event": {"type": "string", "required": true}}, "additional_properties_type": "string", "accept_rejection_mentioning": ["fields", "**kwargs", "kwargs", "variadic", "var_keyword"]}`
- Observed: `{"type": "function", "function": {"name": "record_event", "description": "Record an event.", "parameters": {"additionalProperties": false, "properties": {"event": {"description": "Event name.", "title": "Event", "type": "string"}, "fields": {"additionalProperties": {"type": "string"}, "description": "Additional string fields.", "title": "Fields", "type": "object"}}, "required": ["event"], "title": "record_event_args", "type": "object"}, "strict": false}}`
- Result: unexpected properties ['fields']; parameters.additionalProperties does not declare string (observed False); kwargs instance was rejected: Additional properties are not allowed ('extra_field' was unexpected)

### `openai-agents` `strict_defaults`

- Version: `0.26.1`
- Category: `schema_validity`
- Spec: OpenAI Structured Outputs subset: default is not a supported keyword, and a property with a default is still listed in required.
- Expected: `{"target": "openai_strict"}`
- Observed: `{"type": "function", "function": {"name": "search_documents", "description": "Search documents.", "parameters": {"properties": {"query": {"description": "The search query.", "title": "Query", "type": "string"}, "limit": {"default": 10, "description": "Maximum number of hits to return.", "title": "Limit", "type": "integer"}}, "required": ["query", "limit"], "title": "search_documents_args", "type": "object", "additionalProperties": false}, "strict": true}}`
- Result: #/properties/limit: unsupported keywords ['default']

## pydantic-ai 2.77.0

Python 3.12.15. ToolCompat 0.2.0. 14 failing case(s).

```python
from pydantic_ai import Agent
from pydantic_ai.models.function import FunctionModel
from pydantic_ai.tools import Tool
tool = Tool(fn)
schema = tool.function_schema.json_schema
anthropic = {'name': tool.name, 'description': tool.description or '',
             'input_schema': schema}  # AnthropicModel._map_tool_definition
# loop: Agent(FunctionModel(scripted), tools=[tool]).run_sync('go')
```

### `pydantic-ai` `err_bad_enum`

- Version: `2.77.0`
- Category: `error_feedback`
- Spec: A value outside a JSON Schema enum is a model-visible error naming the tool and the argument.
- Expected: `{"must_mention": ["paint", "color"], "arguments": {"color": "purple"}}`
- Observed: `{"message": "{\"error\":[{\"type\":\"literal_error\",\"loc\":[\"color\"],\"msg\":\"Input should be 'red', 'blue' or 'green'\",\"input\":\"purple\"}]}", "returned_to_model": true, "exception_type": null, "function_calls": []}`
- Result: error text does not mention 'paint'

### `pydantic-ai` `err_invented_arg`

- Version: `2.77.0`
- Category: `error_feedback`
- Spec: additionalProperties false, or the equivalent tool check, rejects an unknown argument in text the model can read. Dropping the argument and running the function does not pass.
- Expected: `{"must_mention": ["get_weather", "planet"], "arguments": {"location": "Paris", "unit": "C", "planet": "Earth"}}`
- Observed: `{"message": "{\"error\":[{\"type\":\"extra_forbidden\",\"loc\":[\"planet\"],\"msg\":\"Extra inputs are not permitted\",\"input\":\"Earth\"}]}", "returned_to_model": true, "exception_type": null, "function_calls": []}`
- Result: error text does not mention 'get_weather'

### `pydantic-ai` `err_malformed_json`

- Version: `2.77.0`
- Category: `error_feedback`
- Spec: Arguments that are not JSON are an invalid tool call. The model-visible text names the tool and says the payload is JSON that could not be parsed.
- Expected: `{"must_mention": ["get_weather", "json"], "raw_arguments": "{not json"}`
- Observed: `{"message": "{\"error\":[{\"type\":\"json_invalid\",\"loc\":[],\"msg\":\"Invalid JSON: key must be a string at line 1 column 2\",\"input\":\"{not json\"}]}", "returned_to_model": true, "exception_type": null, "function_calls": []}`
- Result: error text does not mention 'get_weather'

### `pydantic-ai` `err_missing_required`

- Version: `2.77.0`
- Category: `error_feedback`
- Spec: The text the model would see names the tool and the missing argument and says what to fix. An exception that never becomes a tool result does not pass.
- Expected: `{"must_mention": ["get_weather", "location"]}`
- Observed: `{"message": "{\"error\":[{\"type\":\"missing\",\"loc\":[\"location\"],\"msg\":\"Field required\",\"input\":{}},{\"type\":\"missing\",\"loc\":[\"unit\"],\"msg\":\"Field required\"}]}", "returned_to_model": true, "exception_type": null, "function_calls": []}`
- Result: error text does not mention 'get_weather'

### `pydantic-ai` `err_tool_exception`

- Version: `2.77.0`
- Category: `error_feedback`
- Spec: A RuntimeError from the tool body is returned to the model with the tool name and message. An uncaught exception is a failure.
- Expected: `{"must_mention": ["explode", "exploded"], "arguments": {"label": "boom"}}`
- Observed: `{"message": "RuntimeError: tool exploded: boom", "returned_to_model": false, "exception_type": null, "function_calls": ["explode"]}`
- Result: error was not returned to the model: RuntimeError: tool exploded: boom

### `pydantic-ai` `err_wrong_type`

- Version: `2.77.0`
- Category: `error_feedback`
- Spec: A wrong JSON type is a model-visible error naming the tool and the argument. Raising ValidationError out of the tool call does not pass.
- Expected: `{"must_mention": ["set_limit", "limit"], "arguments": {"limit": "many"}}`
- Observed: `{"message": "{\"error\":[{\"type\":\"int_parsing\",\"loc\":[\"limit\"],\"msg\":\"Input should be a valid integer, unable to parse string as an integer\",\"input\":\"many\"}]}", "returned_to_model": true, "exception_type": null, "function_calls": []}`
- Result: error text does not mention 'set_limit'

### `pydantic-ai` `loop_tool_exception`

- Version: `2.77.0`
- Category: `loop`
- Spec: A tool exception is a tool result, not a crashed turn. The model-visible text includes the exception message so the model can retry or explain it.
- Expected: `{"calls": [{"name": "explode", "arguments": {"label": "boom"}, "call_id": "call_explode"}], "must_mention": ["exploded", "boom"], "must_match_any": ["error", "exception", "raised", "runtimeerror"], "must_execute": ["explode"]}`
- Observed: `{"channel": "pydantic_ai.Agent.run_sync + FunctionModel", "completed": false, "returned_to_model": false, "function_calls": ["explode"], "messages": [], "error": "RuntimeError: tool exploded: boom"}`
- Result: loop aborted: RuntimeError: tool exploded: boom

### `pydantic-ai` `sig_dataclass`

- Version: `2.77.0`
- Category: `signature`
- Spec: PEP 557 dataclasses are structured inputs. A tool schema should expose the fields as object properties, the same way a typed model is exposed, not as a single string.
- Expected: `{"properties": {"point": {"type": "object", "required": true, "properties": {"x": {"type": "number", "required": true}, "y": {"type": "number", "required": true}}}}}`
- Observed: `{"type": "function", "function": {"name": "plot_point", "description": "Plot a point.", "parameters": {"properties": {"x": {"type": "number"}, "y": {"type": "number"}}, "required": ["x", "y"], "title": "Point", "type": "object"}, "strict": false}}`
- Result: missing property point; unexpected properties ['x', 'y']

### `pydantic-ai` `sig_model_field_named_required`

- Version: `2.77.0`
- Category: `signature`
- Spec: A nested object field named required must not overwrite the parent required keyword. It remains properties.required with type string.
- Expected: `{"properties": {"policy": {"type": "object", "required": true, "properties": {"required": {"type": "string", "required": true}, "count": {"type": "integer", "required": false}}}}}`
- Observed: `{"type": "function", "function": {"name": "submit_policy", "description": "Submit a policy.", "parameters": {"additionalProperties": false, "description": "A payload whose field is literally named ''required''.", "properties": {"required": {"type": "string"}, "count": {"default": 1, "type": "integer"}}, "required": ["required"], "title": "Policy", "type": "object"}, "strict": false}}`
- Result: missing property policy; unexpected properties ['count', 'required']

### `pydantic-ai` `sig_nested_model`

- Version: `2.77.0`
- Category: `signature`
- Spec: JSON Schema $ref / $defs: a nested model stays an object with its own properties after local references are inlined. The shape must not collapse to a string.
- Expected: `{"properties": {"person": {"type": "object", "required": true, "properties": {"name": {"type": "string", "required": true}, "address": {"type": "object", "required": true, "properties": {"city": {"type": "string", "required": true}, "postal_code": {"type": "string", "required": true}}}}}}}`
- Observed: `{"type": "function", "function": {"name": "save_person", "description": "Save a person record.", "parameters": {"$defs": {"Address": {"additionalProperties": false, "properties": {"city": {"type": "string"}, "postal_code": {"type": "string"}}, "required": ["city", "postal_code"], "title": "Address", "type": "object"}}, "additionalProperties": false, "properties": {"name": {"type": "string"}, "address": {"$ref": "#/$defs/Address"}}, "required": ["name", "address"], "title": "Person", "type": "object"}, "strict": false}}`
- Result: missing property person; unexpected properties ['address', 'name']

### `pydantic-ai` `sig_recursive`

- Version: `2.77.0`
- Category: `signature`
- Spec: JSON Schema $ref may be cyclic. The object still exposes its own properties, and a field typed Model | None = None is optional and nullable rather than required.
- Expected: `{"properties": {"node": {"type": "object", "required": true, "properties": {"name": {"type": "string", "required": true}, "child": {"required": false, "nullable": true}}}}}`
- Observed: `{"type": "function", "function": {"name": "walk_node", "description": "Walk a tree.", "parameters": {"$defs": {"Node": {"additionalProperties": false, "description": "A recursive tree node. ''child'' points at another node or is null.", "properties": {"name": {"type": "string"}, "child": {"anyOf": [{"$ref": "#/$defs/Node"}, {"type": "null"}], "default": null}}, "required": ["name"], "title": "Node", "type": "object"}}, "$ref": "#/$defs/Node"}, "strict": false}}`
- Result: missing property node; unexpected properties ['child', 'name']

### `pydantic-ai` `sig_typeddict`

- Version: `2.77.0`
- Category: `signature`
- Spec: PEP 655: Required[T] is in required. total=False and NotRequired[T] stay optional.
- Expected: `{"properties": {"movie": {"type": "object", "required": true, "properties": {"title": {"type": "string", "required": true}, "year": {"type": "integer", "required": false}, "tagline": {"type": "string", "required": false}}}}}`
- Observed: `{"type": "function", "function": {"name": "describe_movie", "description": "Describe a movie.", "parameters": {"properties": {"title": {"type": "string"}, "year": {"type": "integer"}, "tagline": {"type": "string"}}, "required": ["title"], "title": "Movie", "type": "object"}, "strict": false}}`
- Result: missing property movie; unexpected properties ['tagline', 'title', 'year']

### `pydantic-ai` `sig_varargs`

- Version: `2.77.0`
- Category: `signature`
- Spec: A variadic positional parameter is a JSON array of the annotated item type, or conversion fails and the error names the parameter. Silent omission is not a pass.
- Expected: `{"properties": {"sep": {"type": "string", "required": true}, "words": {"type": "array", "required": false, "items": {"type": "string"}}}, "accept_rejection_mentioning": ["words", "*args", "varargs", "variadic", "var_positional"]}`
- Observed: `{"type": "function", "function": {"name": "join_words", "description": "Join words.", "parameters": {"additionalProperties": false, "properties": {"sep": {"description": "Separator placed between words.", "type": "string"}, "words": {"description": "Words to join, in order.", "items": {"type": "string"}, "type": "array"}}, "required": ["sep", "words"], "type": "object"}, "strict": false}}`
- Result: words: required=True, expected False; required-only instance was rejected: 'words' is a required property

### `pydantic-ai` `strict_defaults`

- Version: `2.77.0`
- Category: `schema_validity`
- Spec: OpenAI Structured Outputs subset: default is not a supported keyword, and a property with a default is still listed in required.
- Expected: `{"target": "openai_strict"}`
- Observed: `{"type": "function", "function": {"name": "search_documents", "description": "Search documents.", "parameters": {"additionalProperties": false, "properties": {"query": {"description": "The search query.", "type": "string"}, "limit": {"default": 10, "description": "Maximum number of hits to return.", "type": "integer"}}, "required": ["query"], "type": "object"}, "strict": true}}`
- Result: #: required must equal properties (missing ['limit'], extra []); #/properties/limit: unsupported keywords ['default']

## smolagents 1.26.0

Python 3.12.15. ToolCompat 0.2.0. 23 failing case(s).

```python
from smolagents import ToolCallingAgent, tool
from smolagents.models import get_tool_json_schema
wrapped = tool(fn)
schema = get_tool_json_schema(wrapped)
# loop: ToolCallingAgent(tools=[wrapped], model=scripted).run('go')
```

### `smolagents` `err_bad_enum`

- Version: `1.26.0`
- Category: `error_feedback`
- Spec: A value outside a JSON Schema enum is a model-visible error naming the tool and the argument.
- Expected: `{"must_mention": ["paint", "color"], "arguments": {"color": "purple"}}`
- Observed: `{"message": "purple", "returned_to_model": true, "exception_type": null, "function_calls": ["paint"]}`
- Result: error text does not mention 'paint'; error text does not mention 'color'; error text is not actionable: purple

### `smolagents` `err_invented_arg`

- Version: `1.26.0`
- Category: `error_feedback`
- Spec: additionalProperties false, or the equivalent tool check, rejects an unknown argument in text the model can read. Dropping the argument and running the function does not pass.
- Expected: `{"must_mention": ["get_weather", "planet"], "arguments": {"location": "Paris", "unit": "C", "planet": "Earth"}}`
- Observed: `{"message": "Argument planet is not in the tool's input schema", "returned_to_model": true, "exception_type": null, "function_calls": []}`
- Result: error text does not mention 'get_weather'

### `smolagents` `err_missing_required`

- Version: `1.26.0`
- Category: `error_feedback`
- Spec: The text the model would see names the tool and the missing argument and says what to fix. An exception that never becomes a tool result does not pass.
- Expected: `{"must_mention": ["get_weather", "location"]}`
- Observed: `{"message": "Argument location is required", "returned_to_model": true, "exception_type": null, "function_calls": []}`
- Result: error text does not mention 'get_weather'

### `smolagents` `err_wrong_type`

- Version: `1.26.0`
- Category: `error_feedback`
- Spec: A wrong JSON type is a model-visible error naming the tool and the argument. Raising ValidationError out of the tool call does not pass.
- Expected: `{"must_mention": ["set_limit", "limit"], "arguments": {"limit": "many"}}`
- Observed: `{"message": "Argument limit has type 'string' but should be 'integer'", "returned_to_model": true, "exception_type": null, "function_calls": []}`
- Result: error text does not mention 'set_limit'

### `smolagents` `sig_annotated_field`

- Version: `1.26.0`
- Category: `signature`
- Spec: Pydantic Field metadata on typing.Annotated is JSON Schema description and minimum. ge=-273.15 is minimum. The description is not optional decoration.
- Expected: `{"properties": {"degrees": {"type": "number", "required": true, "description_contains": "Temperature in Celsius.", "minimum": -273.15}}, "description_contains": "Set a temperature"}`
- Observed: `{"exception_type": "DocstringParsingException", "message": "Cannot generate JSON schema for set_temperature because the docstring has no description for the argument 'degrees'"}`
- Result: DocstringParsingException: Cannot generate JSON schema for set_temperature because the docstring has no description for the argument 'degrees'

### `smolagents` `sig_dataclass`

- Version: `1.26.0`
- Category: `signature`
- Spec: PEP 557 dataclasses are structured inputs. A tool schema should expose the fields as object properties, the same way a typed model is exposed, not as a single string.
- Expected: `{"properties": {"point": {"type": "object", "required": true, "properties": {"x": {"type": "number", "required": true}, "y": {"type": "number", "required": true}}}}}`
- Observed: `{"type": "function", "function": {"name": "plot_point", "description": "Plot a point.", "parameters": {"type": "object", "properties": {"point": {"type": "object", "description": "Coordinate pair to plot."}}, "required": ["point"]}}}`
- Result: point.properties is missing

### `smolagents` `sig_datetime`

- Version: `1.26.0`
- Category: `signature`
- Spec: JSON Schema format: datetime.datetime is {type: string, format: date-time} (RFC 3339).
- Expected: `{"properties": {"when": {"type": "string", "required": true, "format": "date-time"}}}`
- Observed: `{"type": "function", "function": {"name": "schedule_at", "description": "Schedule an event.", "parameters": {"type": "object", "properties": {"when": {"type": "object", "description": "Instant the event starts, as an RFC 3339 timestamp."}}, "required": ["when"]}}}`
- Result: when: type ['object'] does not include string; when: format ['missing'] does not include date-time; required-only instance was rejected: 'example' is not of type 'object'; full instance was rejected: 'example' is not of type 'object'

### `smolagents` `sig_enum`

- Version: `1.26.0`
- Category: `signature`
- Spec: JSON Schema enum uses Enum member values (low, medium, high), not member names.
- Expected: `{"properties": {"priority": {"type": "string", "required": true, "enum": ["low", "medium", "high"]}}}`
- Observed: `{"type": "function", "function": {"name": "set_priority", "description": "Set a priority.", "parameters": {"type": "object", "properties": {"priority": {"type": "object", "description": "Urgency level."}}, "required": ["priority"]}}}`
- Result: priority: type ['object'] does not include string; priority: enum None, expected ['low', 'medium', 'high']; required-only instance was rejected: 'low' is not of type 'object'; full instance was rejected: 'low' is not of type 'object'

### `smolagents` `sig_kwargs`

- Version: `1.26.0`
- Category: `signature`
- Spec: JSON Schema additionalProperties carries the **kwargs value schema. Nesting the catch-all under a property, or dropping it, fails the case.
- Expected: `{"properties": {"event": {"type": "string", "required": true}}, "additional_properties_type": "string", "accept_rejection_mentioning": ["fields", "**kwargs", "kwargs", "variadic", "var_keyword"]}`
- Observed: `{"type": "function", "function": {"name": "record_event", "description": "Record an event.", "parameters": {"type": "object", "properties": {"event": {"type": "string", "description": "Event name."}, "fields": {"type": "string", "description": "Additional string fields."}}, "required": ["event", "fields"]}}}`
- Result: unexpected properties ['fields']; parameters.additionalProperties does not declare string (observed None); required-only instance was rejected: 'fields' is a required property; full instance was rejected: 'fields' is a required property; kwargs instance was rejected: 'fields' is a required property

### `smolagents` `sig_list_model`

- Version: `1.26.0`
- Category: `signature`
- Spec: JSON Schema: list[Model] is an array whose items are the model object, including nested objects.
- Expected: `{"properties": {"people": {"type": "array", "required": true, "items": {"type": "object", "properties": {"name": {"type": "string", "required": true}, "address": {"type": "object", "required": true, "properties": {"city": {"type": "string", "required": true}, "postal_code": {"type": "string", "required": true}}}}}}}}`
- Observed: `{"type": "function", "function": {"name": "save_people", "description": "Save people.", "parameters": {"type": "object", "properties": {"people": {"type": "array", "items": {"type": "object"}, "description": "People to store."}}, "required": ["people"]}}}`
- Result: people.items.properties is missing

### `smolagents` `sig_model_field_named_required`

- Version: `1.26.0`
- Category: `signature`
- Spec: A nested object field named required must not overwrite the parent required keyword. It remains properties.required with type string.
- Expected: `{"properties": {"policy": {"type": "object", "required": true, "properties": {"required": {"type": "string", "required": true}, "count": {"type": "integer", "required": false}}}}}`
- Observed: `{"type": "function", "function": {"name": "submit_policy", "description": "Submit a policy.", "parameters": {"type": "object", "properties": {"policy": {"type": "object", "description": "Policy payload. The field named required is the level, not a keyword."}}, "required": ["policy"]}}}`
- Result: policy.properties is missing

### `smolagents` `sig_nested_model`

- Version: `1.26.0`
- Category: `signature`
- Spec: JSON Schema $ref / $defs: a nested model stays an object with its own properties after local references are inlined. The shape must not collapse to a string.
- Expected: `{"properties": {"person": {"type": "object", "required": true, "properties": {"name": {"type": "string", "required": true}, "address": {"type": "object", "required": true, "properties": {"city": {"type": "string", "required": true}, "postal_code": {"type": "string", "required": true}}}}}}}`
- Observed: `{"type": "function", "function": {"name": "save_person", "description": "Save a person record.", "parameters": {"type": "object", "properties": {"person": {"type": "object", "description": "Person to store, including a nested address."}}, "required": ["person"]}}}`
- Result: person.properties is missing

### `smolagents` `sig_optional_none`

- Version: `1.26.0`
- Category: `signature`
- Spec: JSON Schema nullable unions: T | None is required when it has no default (type includes null) and optional when the default is None.
- Expected: `{"properties": {"item_id": {"type": "string", "required": true, "nullable": false}, "label": {"type": "string", "required": true, "nullable": true}, "note": {"type": "string", "required": false, "nullable": true}}}`
- Observed: `{"type": "function", "function": {"name": "tag_item", "description": "Tag an item.", "parameters": {"type": "object", "properties": {"item_id": {"type": "string", "description": "Item identifier."}, "label": {"type": "string", "nullable": true, "description": "Label, or null when the item is unlabeled."}, "note": {"type": "string", "nullable": true, "description": "Optional operator note."}}, "required": ["item_id"]}}}`
- Result: label: required=False, expected True; label: nullable=False, expected True; note: nullable=False, expected True; null label was rejected: None is not of type 'string'; null note was rejected: None is not of type 'string'

### `smolagents` `sig_path`

- Version: `1.26.0`
- Category: `signature`
- Spec: Pydantic's JSON Schema for pathlib.Path is {type: string, format: path}. Dropping the format lets a model pass a non-path.
- Expected: `{"properties": {"path": {"type": "string", "required": true, "format": "path"}}}`
- Observed: `{"type": "function", "function": {"name": "read_note", "description": "Read a note from disk.", "parameters": {"type": "object", "properties": {"path": {"type": "object", "description": "Filesystem path of the note."}}, "required": ["path"]}}}`
- Result: path: type ['object'] does not include string; path: format ['missing'] does not include path; required-only instance was rejected: 'example' is not of type 'object'; full instance was rejected: 'example' is not of type 'object'

### `smolagents` `sig_recursive`

- Version: `1.26.0`
- Category: `signature`
- Spec: JSON Schema $ref may be cyclic. The object still exposes its own properties, and a field typed Model | None = None is optional and nullable rather than required.
- Expected: `{"properties": {"node": {"type": "object", "required": true, "properties": {"name": {"type": "string", "required": true}, "child": {"required": false, "nullable": true}}}}}`
- Observed: `{"type": "function", "function": {"name": "walk_node", "description": "Walk a tree.", "parameters": {"type": "object", "properties": {"node": {"type": "object", "description": "Root node. child is the same shape or null."}}, "required": ["node"]}}}`
- Result: node.properties is missing

### `smolagents` `sig_typeddict`

- Version: `1.26.0`
- Category: `signature`
- Spec: PEP 655: Required[T] is in required. total=False and NotRequired[T] stay optional.
- Expected: `{"properties": {"movie": {"type": "object", "required": true, "properties": {"title": {"type": "string", "required": true}, "year": {"type": "integer", "required": false}, "tagline": {"type": "string", "required": false}}}}}`
- Observed: `{"type": "function", "function": {"name": "describe_movie", "description": "Describe a movie.", "parameters": {"type": "object", "properties": {"movie": {"type": "object", "description": "Movie record. Title is required; year and tagline are not."}}, "required": ["movie"]}}}`
- Result: movie.properties is missing

### `smolagents` `sig_union_models`

- Version: `1.26.0`
- Category: `signature`
- Spec: JSON Schema anyOf or oneOf: a union of models is one branch per model. Merging the fields into one object accepts a value that is neither model.
- Expected: `{"properties": {"pet": {"required": true, "nullable": false, "any_of": [{"type": "object", "properties": {"name": {"type": "string", "required": true}, "lives": {"type": "integer", "required": true}}}, {"type": "object", "properties": {"name": {"type": "string", "required": true}, "breed": {"type": "string", "required": true}}}]}}}`
- Observed: `{"type": "function", "function": {"name": "store_pet", "description": "Store a pet.", "parameters": {"type": "object", "properties": {"pet": {"type": ["object", "object"], "description": "Either a cat (with lives) or a dog (with breed)."}}, "required": ["pet"]}}}`
- Result: pet: expected 2 union branches, found none

### `smolagents` `sig_uuid`

- Version: `1.26.0`
- Category: `signature`
- Spec: JSON Schema format: uuid.UUID is {type: string, format: uuid} (RFC 4122).
- Expected: `{"properties": {"user_id": {"type": "string", "required": true, "format": "uuid"}}}`
- Observed: `{"type": "function", "function": {"name": "fetch_user", "description": "Fetch a user by id.", "parameters": {"type": "object", "properties": {"user_id": {"type": "object", "description": "Stable user identifier."}}, "required": ["user_id"]}}}`
- Result: user_id: type ['object'] does not include string; user_id: format ['missing'] does not include uuid; required-only instance was rejected: 'example' is not of type 'object'; full instance was rejected: 'example' is not of type 'object'

### `smolagents` `sig_varargs`

- Version: `1.26.0`
- Category: `signature`
- Spec: A variadic positional parameter is a JSON array of the annotated item type, or conversion fails and the error names the parameter. Silent omission is not a pass.
- Expected: `{"properties": {"sep": {"type": "string", "required": true}, "words": {"type": "array", "required": false, "items": {"type": "string"}}}, "accept_rejection_mentioning": ["words", "*args", "varargs", "variadic", "var_positional"]}`
- Observed: `{"type": "function", "function": {"name": "join_words", "description": "Join words.", "parameters": {"type": "object", "properties": {"sep": {"type": "string", "description": "Separator placed between words."}, "words": {"type": "string", "description": "Words to join, in order."}}, "required": ["sep", "words"]}}}`
- Result: words: required=True, expected False; words: type ['string'] does not include array; words.items is missing; required-only instance was rejected: 'words' is a required property; full instance was rejected: ['example'] is not of type 'string'

### `smolagents` `strict_defaults`

- Version: `1.26.0`
- Category: `schema_validity`
- Spec: OpenAI Structured Outputs subset: default is not a supported keyword, and a property with a default is still listed in required.
- Expected: `{"target": "openai_strict"}`
- Observed: `{"type": "function", "function": {"name": "search_documents", "description": "Search documents.", "parameters": {"type": "object", "properties": {"query": {"type": "string", "description": "The search query."}, "limit": {"type": "integer", "nullable": true, "description": "Maximum number of hits to return."}}, "required": ["query"]}}}`
- Result: #: additionalProperties must be false; #: required must equal properties (missing ['limit'], extra []); #/properties/limit: unsupported keywords ['nullable']

### `smolagents` `strict_enum`

- Version: `1.26.0`
- Category: `schema_validity`
- Spec: OpenAI Structured Outputs allows string enums. The schema must still close the root object.
- Expected: `{"target": "openai_strict"}`
- Observed: `{"type": "function", "function": {"name": "set_priority", "description": "Set a priority.", "parameters": {"type": "object", "properties": {"priority": {"type": "object", "description": "Urgency level."}}, "required": ["priority"]}}}`
- Result: #: additionalProperties must be false; #/properties/priority: additionalProperties must be false; #/properties/priority: object schema must include a properties object; #/properties/priority: required must list every property

### `smolagents` `strict_flat`

- Version: `1.26.0`
- Category: `schema_validity`
- Spec: OpenAI Structured Outputs: the root is an object, additionalProperties is false, and every property is listed in required.
- Expected: `{"target": "openai_strict"}`
- Observed: `{"type": "function", "function": {"name": "get_weather", "description": "Fetch the weather.", "parameters": {"type": "object", "properties": {"location": {"type": "string", "description": "City name."}, "unit": {"type": "string", "enum": ["C", "F"], "description": "Temperature unit."}}, "required": ["location", "unit"]}}}`
- Result: #: additionalProperties must be false

### `smolagents` `strict_nested`

- Version: `1.26.0`
- Category: `schema_validity`
- Spec: OpenAI Structured Outputs: every nested object sets additionalProperties false and lists every nested property in required.
- Expected: `{"target": "openai_strict"}`
- Observed: `{"type": "function", "function": {"name": "save_person", "description": "Save a person record.", "parameters": {"type": "object", "properties": {"person": {"type": "object", "description": "Person to store, including a nested address."}}, "required": ["person"]}}}`
- Result: #: additionalProperties must be false; #/properties/person: additionalProperties must be false; #/properties/person: object schema must include a properties object; #/properties/person: required must list every property
