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
            "A very large tool result is handed back to the model without aborting the loop. "
            "Length is recorded."
        ),
        fixture=fx.big_blob,
        loop=LoopSpec(
            calls=(LoopCall(name="big_blob", arguments={"label": "memo"}, call_id="call_blob"),),
            must_execute=("big_blob",),
            min_result_length=1000,
        ),
    ),
    Case(
        id="loop_parallel",
        category="loop",
        description="One turn that requests two tool calls runs both functions and returns both results.",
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
]
