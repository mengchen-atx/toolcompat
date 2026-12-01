"""Signature cases: Python annotations and docstrings become a non-strict tool schema."""

from __future__ import annotations

from toolcompat.cases import fixtures as fx
from toolcompat.models import Case, Prop, Signature


def _address_props() -> dict[str, Prop]:
    return {
        "city": Prop(type="string", required=True),
        "postal_code": Prop(type="string", required=True),
    }


CASES = [
    Case(
        id="sig_defaults",
        category="signature",
        description="Keyword-only parameters with defaults stay optional and keep their JSON type.",
        fixture=fx.search_documents,
        signature=Signature(
            description_contains="Search documents",
            properties={
                "query": Prop(type="string", required=True),
                "limit": Prop(type="integer", required=False),
            },
        ),
    ),
    Case(
        id="sig_optional_none",
        category="signature",
        description=(
            "str | None without a default is required and nullable; Optional[str] = None is not required."
        ),
        fixture=fx.tag_item,
        signature=Signature(
            properties={
                "item_id": Prop(type="string", required=True, nullable=False),
                "label": Prop(type="string", required=True, nullable=True),
                "note": Prop(type="string", required=False, nullable=True),
            },
        ),
    ),
    Case(
        id="sig_varargs",
        category="signature",
        description="*args is an array parameter, or conversion fails with an error that names it.",
        fixture=fx.join_words,
        signature=Signature(
            properties={
                "sep": Prop(type="string", required=True),
                "words": Prop(
                    type="array",
                    required=False,
                    items=Prop(type="string"),
                ),
            },
            accept_rejection_mentioning=("words", "*args", "varargs", "variadic", "var_positional"),
        ),
    ),
    Case(
        id="sig_kwargs",
        category="signature",
        description="**kwargs is declared via additionalProperties, or conversion fails naming it.",
        fixture=fx.record_event,
        signature=Signature(
            properties={"event": Prop(type="string", required=True)},
            additional_properties_type="string",
            accept_rejection_mentioning=("fields", "**kwargs", "kwargs", "variadic", "var_keyword"),
        ),
    ),
    Case(
        id="sig_literal",
        category="signature",
        description="Literal string parameters become a string enum of those values.",
        fixture=fx.paint,
        signature=Signature(
            properties={
                "color": Prop(
                    type="string",
                    required=True,
                    nullable=False,
                    enum=("red", "blue", "green"),
                ),
            },
        ),
    ),
    Case(
        id="sig_enum",
        category="signature",
        description="A str Enum parameter becomes an enum of member values, not member names.",
        fixture=fx.set_priority,
        signature=Signature(
            properties={
                "priority": Prop(
                    type="string",
                    required=True,
                    enum=("low", "medium", "high"),
                ),
            },
        ),
    ),
    Case(
        id="sig_typeddict",
        category="signature",
        description="TypedDict Required keys are required; total=False and NotRequired keys are not.",
        fixture=fx.describe_movie,
        signature=Signature(
            properties={
                "movie": Prop(
                    type="object",
                    required=True,
                    properties={
                        "title": Prop(type="string", required=True),
                        "year": Prop(type="integer", required=False),
                        "tagline": Prop(type="string", required=False),
                    },
                ),
            },
        ),
    ),
    Case(
        id="sig_param_named_required",
        category="signature",
        description="A parameter literally named required is a string property and is listed in required.",
        fixture=fx.set_policy,
        signature=Signature(
            properties={
                "required": Prop(type="string", required=True),
                "note": Prop(type="string", required=False),
            },
        ),
    ),
    Case(
        id="sig_model_field_named_required",
        category="signature",
        description=(
            "A Pydantic field literally named required stays a property; it does not replace the keyword."
        ),
        fixture=fx.submit_policy,
        signature=Signature(
            properties={
                "policy": Prop(
                    type="object",
                    required=True,
                    properties={
                        "required": Prop(type="string", required=True),
                        "count": Prop(type="integer", required=False),
                    },
                ),
            },
        ),
    ),
    Case(
        id="sig_nested_model",
        category="signature",
        description="Nested Pydantic models stay nested objects after local $ref resolution.",
        fixture=fx.save_person,
        signature=Signature(
            properties={
                "person": Prop(
                    type="object",
                    required=True,
                    properties={
                        "name": Prop(type="string", required=True),
                        "address": Prop(type="object", required=True, properties=_address_props()),
                    },
                ),
            },
        ),
    ),
    Case(
        id="sig_list_dict",
        category="signature",
        description="list[dict] is an array of objects; list[dict[str, int]] constrains the values.",
        fixture=fx.store_rows,
        signature=Signature(
            properties={
                "rows": Prop(type="array", required=True, items=Prop(type="object")),
                "labeled": Prop(
                    type="array",
                    required=True,
                    items=Prop(type="object", additional_properties_type="integer"),
                ),
            },
        ),
    ),
    Case(
        id="sig_list_model",
        category="signature",
        description="list[Model] is an array whose items expose the model properties.",
        fixture=fx.save_people,
        signature=Signature(
            properties={
                "people": Prop(
                    type="array",
                    required=True,
                    items=Prop(
                        type="object",
                        properties={
                            "name": Prop(type="string", required=True),
                            "address": Prop(
                                type="object",
                                required=True,
                                properties=_address_props(),
                            ),
                        },
                    ),
                ),
            },
        ),
    ),
    Case(
        id="sig_docstring_args",
        category="signature",
        description="Google-style Args text is copied onto the matching property descriptions.",
        fixture=fx.calibrate,
        signature=Signature(
            description_contains="Calibrate a sensor",
            properties={
                "sensor": Prop(
                    type="string",
                    required=True,
                    description_contains="Hardware sensor identifier from the lab inventory",
                ),
                "gain": Prop(
                    type="number",
                    required=False,
                    description_contains="Amplification applied before sampling",
                ),
            },
        ),
    ),
    Case(
        id="sig_union",
        category="signature",
        description="int | str is a non-null union of integer and string.",
        fixture=fx.echo_id,
        signature=Signature(
            properties={
                "value": Prop(required=True, nullable=False, any_of_types=("integer", "string")),
            },
        ),
    ),
    Case(
        id="sig_bool_float",
        category="signature",
        description="bool stays boolean (it is not an integer) and float stays number.",
        fixture=fx.configure,
        signature=Signature(
            properties={
                "enabled": Prop(type="boolean", required=True),
                "ratio": Prop(type="number", required=True),
            },
        ),
    ),
]
