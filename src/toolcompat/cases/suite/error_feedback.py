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
        fixture=fx.set_limit,
        error=ErrorSpec(arguments={"limit": "many"}, must_mention=("set_limit", "limit")),
    ),
    Case(
        id="err_bad_enum",
        category="error_feedback",
        description=(
            "A value outside a Literal yields a model-visible error that names the tool and the argument."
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
        fixture=fx.get_weather,
        error=ErrorSpec(
            arguments={"location": "Paris", "unit": "C", "planet": "Earth"},
            must_mention=("get_weather", "planet"),
        ),
    ),
]
