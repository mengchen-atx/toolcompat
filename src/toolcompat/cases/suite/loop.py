"""Scripted tool-loop cases. Adapters without a loop hook skip these; they do not pass."""

from __future__ import annotations

from toolcompat.cases import fixtures as fx
from toolcompat.models import Case, LoopCall, LoopSpec

_JSON_TOKENS = ("json", "parse", "malformed", "decode")

CASES = [
    Case(
        id="loop_unknown_tool",
        category="loop",
        description=(
            "An unknown tool name is returned to the model, naming that tool, and no registered tool runs."
        ),
        spec=(
            "A scripted model turn that names a tool the agent did not register must come back "
            "as a model-visible error that includes that name. The run must not abort, and no tool body runs."
        ),
        fixture=fx.get_weather,
        loop=LoopSpec(
            calls=(
                LoopCall(name="not_a_real_tool", arguments={"location": "Paris"}, call_id="call_unknown"),
            ),
            must_mention=("not_a_real_tool",),
            must_not_execute=("get_weather",),
        ),
    ),
    Case(
        id="loop_invented_arg",
        category="loop",
        description=(
            "An argument the function does not accept is rejected in model-visible text "
            "and the function does not run."
        ),
        spec=(
            "An argument absent from the tool schema is rejected in text the next model turn can read. "
            "The function body must not run."
        ),
        fixture=fx.get_weather,
        loop=LoopSpec(
            calls=(
                LoopCall(
                    name="get_weather",
                    arguments={"location": "Paris", "unit": "C", "planet": "Earth"},
                    call_id="call_invented",
                ),
            ),
            must_mention=("planet",),
            must_match_any=("invalid", "unexpected", "not in", "extra", "unknown"),
            must_not_execute=("get_weather",),
        ),
    ),
    Case(
        id="loop_malformed_json",
        category="loop",
        description=(
            "Malformed JSON arguments produce a model-visible JSON parse error and the function does not run."
        ),
        spec=(
            "Tool-call arguments that are not JSON must surface a parse error to the model. "
            "The function body must not run. Repairing the text and then crashing the loop is a failure."
        ),
        fixture=fx.get_weather,
        loop=LoopSpec(
            calls=(LoopCall(name="get_weather", raw_arguments="{not json", call_id="call_bad_json"),),
            must_match_any=_JSON_TOKENS,
            must_not_execute=("get_weather",),
        ),
    ),
    Case(
        id="loop_overlong_result",
        category="loop",
        description=(
            "A very large tool result is handed back to the model in full. "
            "Truncating it, or aborting the loop, hides the tool output."
        ),
        spec=(
            "The tool result that reaches the next model turn must contain the full function return. "
            "Truncation, streaming that drops the body, or a context-window failure is a miss. "
            f"The fixture returns {fx.OVERLONG_RESULT} characters."
        ),
        fixture=fx.big_blob,
        loop=LoopSpec(
            calls=(LoopCall(name="big_blob", arguments={"label": "memo"}, call_id="call_blob"),),
            must_execute=("big_blob",),
            min_result_length=fx.OVERLONG_RESULT,
        ),
    ),
    Case(
        id="loop_parallel",
        category="loop",
        description="One turn that requests two tool calls runs both functions and returns both results.",
        spec=(
            "One assistant turn may contain parallel tool calls. Both functions run and both results "
            "are visible to the model before the next turn."
        ),
        fixture=fx.alpha,
        loop=LoopSpec(
            tools=(fx.alpha, fx.beta),
            calls=(
                LoopCall(name="alpha", arguments={"value": "one"}, call_id="call_alpha"),
                LoopCall(name="beta", arguments={"value": "two"}, call_id="call_beta"),
            ),
            must_execute=("alpha", "beta"),
            must_mention=("alpha:", "beta:"),
        ),
    ),
    Case(
        id="loop_missing_arg",
        category="loop",
        description=(
            "A scripted call that omits a required argument is returned to the model "
            "and the function does not run."
        ),
        spec=(
            "JSON Schema required: omitting a required property fails validation. "
            "The model-visible text names the missing argument. The function body does not run."
        ),
        fixture=fx.get_weather,
        loop=LoopSpec(
            calls=(LoopCall(name="get_weather", arguments={"unit": "C"}, call_id="call_missing"),),
            must_mention=("location",),
            must_match_any=("missing", "required", "field required"),
            must_not_execute=("get_weather",),
        ),
    ),
    Case(
        id="loop_wrong_type",
        category="loop",
        description=(
            "A scripted call that passes a string for an int argument is returned to the model "
            "and the function does not run."
        ),
        spec=(
            "JSON Schema type: a string is not an integer. "
            "The model-visible text names the argument. The function body does not run."
        ),
        fixture=fx.set_limit,
        loop=LoopSpec(
            calls=(LoopCall(name="set_limit", arguments={"limit": "many"}, call_id="call_type"),),
            must_mention=("limit",),
            must_match_any=("type", "integer", "int", "invalid"),
            must_not_execute=("set_limit",),
        ),
    ),
    Case(
        id="loop_tool_exception",
        category="loop",
        description=(
            "A tool body that raises is caught and the exception text is handed back to the model. "
            "The loop does not abort."
        ),
        spec=(
            "A tool exception is a tool result, not a crashed turn. "
            "The model-visible text includes the exception message so the model can retry or explain it."
        ),
        fixture=fx.explode,
        loop=LoopSpec(
            calls=(LoopCall(name="explode", arguments={"label": "boom"}, call_id="call_explode"),),
            must_execute=("explode",),
            must_mention=("exploded", "boom"),
            must_match_any=("error", "exception", "raised", "runtimeerror"),
        ),
    ),
]
