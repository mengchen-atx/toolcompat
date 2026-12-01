"""Error-feedback cases: the text the model would see after a bad tool call."""

from __future__ import annotations

from toolcompat.cases import fixtures as fx
from toolcompat.models import Case, ErrorSpec

CASES = [
    Case(
        id="err_missing_required",
        category="error_feedback",
        description=(
            "Omitting a required argument yields a model-visible error that names the tool and the argument."
        ),
        spec=(
            "The text the model would see names the tool and the missing argument and says what to fix. "
            "An exception that never becomes a tool result does not pass."
        ),
        fixture=fx.get_weather,
        error=ErrorSpec(arguments={}, must_mention=("get_weather", "location")),
    ),
    Case(
        id="err_wrong_type",
        category="error_feedback",
        description=(
            "A string passed for an int argument yields a model-visible error "
            "that names the tool and the argument."
        ),
        spec=(
            "A wrong JSON type is a model-visible error naming the tool and the argument. "
            "Raising ValidationError out of the tool call does not pass."
        ),
        fixture=fx.set_limit,
        error=ErrorSpec(arguments={"limit": "many"}, must_mention=("set_limit", "limit")),
    ),
    Case(
        id="err_bad_enum",
        category="error_feedback",
        description=(
            "A value outside a Literal yields a model-visible error that names the tool and the argument."
        ),
        spec=(
            "A value outside a JSON Schema enum is a model-visible error naming the tool and the argument."
        ),
        fixture=fx.paint,
        error=ErrorSpec(arguments={"color": "purple"}, must_mention=("paint", "color")),
    ),
    Case(
        id="err_invented_arg",
        category="error_feedback",
        description=(
            "An invented argument yields a model-visible error that names the tool and that argument."
        ),
        spec=(
            "additionalProperties false, or the equivalent tool check, rejects an unknown argument "
            "in text the model can read. Dropping the argument and running the function does not pass."
        ),
        fixture=fx.get_weather,
        error=ErrorSpec(
            arguments={"location": "Paris", "unit": "C", "planet": "Earth"},
            must_mention=("get_weather", "planet"),
        ),
    ),
    Case(
        id="err_malformed_json",
        category="error_feedback",
        description=(
            "Malformed JSON arguments yield a model-visible error naming the tool and the bad JSON."
        ),
        spec=(
            "Arguments that are not JSON are an invalid tool call. "
            "The model-visible text names the tool and says the payload is JSON that could not be parsed."
        ),
        fixture=fx.get_weather,
        error=ErrorSpec(raw_arguments="{not json", must_mention=("get_weather", "json")),
    ),
    Case(
        id="err_tool_exception",
        category="error_feedback",
        description=("A tool that raises yields a model-visible error naming the tool and the exception."),
        spec=(
            "A RuntimeError from the tool body is returned to the model with the tool name and message. "
            "An uncaught exception is a failure."
        ),
        fixture=fx.explode,
        error=ErrorSpec(arguments={"label": "boom"}, must_mention=("explode", "exploded")),
    ),
]
