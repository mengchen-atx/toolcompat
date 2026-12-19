"""Postponed-annotation case: PEP 563 string annotations, isolated to one case."""

from toolcompat.cases import fixtures_postponed as postponed
from toolcompat.models import Case, Prop, Signature

CASE = Case(
    id="sig_postponed_annotations",
    category="signature",
    description=(
        "A function defined in a module with `from __future__ import annotations` "
        "(PEP 563) still converts to the same schema as the identical function without it."
    ),
    spec=(
        "PEP 563 stores annotations as strings. A converter must resolve them "
        "(for example with typing.get_type_hints) before building the schema. "
        "Crashing on a string annotation such as 'Literal' is a failure."
    ),
    fixture=postponed.get_weather_postponed,
    signature=Signature(
        properties={
            "location": Prop(type="string", required=True),
            "unit": Prop(type="string", required=True, enum=("C", "F")),
        },
    ),
)
