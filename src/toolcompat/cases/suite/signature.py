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
        spec=(
            "JSON Schema: a parameter with a default is not listed in required and keeps its JSON type. "
            "OpenAI Chat Completions tools use that object as function.parameters."
        ),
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
        spec=(
            "JSON Schema nullable unions: T | None is required when it has no default "
            "(type includes null) and optional when the default is None."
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
        spec=(
            "A variadic positional parameter is a JSON array of the annotated item type, "
            "or conversion fails and the error names the parameter. Silent omission is not a pass."
        ),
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
        spec=(
            "JSON Schema additionalProperties carries the **kwargs value schema. "
            "Nesting the catch-all under a property, or dropping it, fails the case."
        ),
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
        spec="JSON Schema enum: typing.Literal['red', 'blue', 'green'] is a string enum of those values.",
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
        spec=("JSON Schema enum uses Enum member values (low, medium, high), not member names."),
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
        spec=("PEP 655: Required[T] is in required. total=False and NotRequired[T] stay optional."),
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
        spec=(
            "The JSON Schema keyword required is an array of property names. "
            "A parameter whose name is required is still a property, and it is listed in that array."
        ),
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
        spec=(
            "A nested object field named required must not overwrite the parent required keyword. "
            "It remains properties.required with type string."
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
        spec=(
            "JSON Schema $ref / $defs: a nested model stays an object with its own properties "
            "after local references are inlined. The shape must not collapse to a string."
        ),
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
        spec=(
            "JSON Schema arrays: list[dict] is an array of objects; "
            "list[dict[str, int]] sets items.additionalProperties to integer."
        ),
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
        spec=(
            "JSON Schema: list[Model] is an array whose items are the model object, including nested objects."
        ),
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
        spec=(
            "Tool schemas should carry the Google-style Args text on each property's description "
            "so the model sees what the parameter means, not only its type."
        ),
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
        spec=(
            "JSON Schema anyOf/oneOf or a type array: int | str includes integer and string, and not null."
        ),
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
        spec="JSON Schema types: bool is boolean, not integer; float is number.",
        fixture=fx.configure,
        signature=Signature(
            properties={
                "enabled": Prop(type="boolean", required=True),
                "ratio": Prop(type="number", required=True),
            },
        ),
    ),
    Case(
        id="sig_dataclass",
        category="signature",
        description="A dataclass parameter stays an object whose fields keep JSON types and requiredness.",
        spec=(
            "PEP 557 dataclasses are structured inputs. A tool schema should expose the fields "
            "as object properties, the same way a typed model is exposed, not as a single string."
        ),
        fixture=fx.plot_point,
        signature=Signature(
            properties={
                "point": Prop(
                    type="object",
                    required=True,
                    properties={
                        "x": Prop(type="number", required=True),
                        "y": Prop(type="number", required=True),
                    },
                ),
            },
        ),
    ),
    Case(
        id="sig_annotated_field",
        category="signature",
        description=(
            "Annotated[..., Field(description=..., ge=...)] supplies the property description and minimum "
            "when the docstring has no Args entry."
        ),
        spec=(
            "Pydantic Field metadata on typing.Annotated is JSON Schema description and minimum. "
            "ge=-273.15 is minimum. The description is not optional decoration."
        ),
        fixture=fx.set_temperature,
        signature=Signature(
            description_contains="Set a temperature",
            properties={
                "degrees": Prop(
                    type="number",
                    required=True,
                    description_contains="Temperature in Celsius.",
                    minimum=-273.15,
                ),
            },
        ),
    ),
    Case(
        id="sig_uuid",
        category="signature",
        description="uuid.UUID is a string with format uuid, not an unconstrained string and not an object.",
        spec="JSON Schema format: uuid.UUID is {type: string, format: uuid} (RFC 4122).",
        fixture=fx.fetch_user,
        signature=Signature(
            properties={
                "user_id": Prop(type="string", required=True, format="uuid"),
            },
        ),
    ),
    Case(
        id="sig_datetime",
        category="signature",
        description="datetime is a string with format date-time.",
        spec="JSON Schema format: datetime.datetime is {type: string, format: date-time} (RFC 3339).",
        fixture=fx.schedule_at,
        signature=Signature(
            properties={
                "when": Prop(type="string", required=True, format="date-time"),
            },
        ),
    ),
    Case(
        id="sig_path",
        category="signature",
        description="pathlib.Path is a string with format path.",
        spec=(
            "Pydantic's JSON Schema for pathlib.Path is {type: string, format: path}. "
            "Dropping the format lets a model pass a non-path."
        ),
        fixture=fx.read_note,
        signature=Signature(
            properties={
                "path": Prop(type="string", required=True, format="path"),
            },
        ),
    ),
    Case(
        id="sig_recursive",
        category="signature",
        description=(
            "A recursive model keeps its fields after one $ref expansion. The child is optional and nullable."
        ),
        spec=(
            "JSON Schema $ref may be cyclic. The object still exposes its own properties, "
            "and a field typed Model | None = None is optional and nullable rather than required."
        ),
        fixture=fx.walk_node,
        signature=Signature(
            properties={
                "node": Prop(
                    type="object",
                    required=True,
                    properties={
                        "name": Prop(type="string", required=True),
                        "child": Prop(required=False, nullable=True),
                    },
                ),
            },
        ),
    ),
    Case(
        id="sig_union_models",
        category="signature",
        description="Cat | Dog is a union of the two object schemas, not one merged object.",
        spec=(
            "JSON Schema anyOf or oneOf: a union of models is one branch per model. "
            "Merging the fields into one object accepts a value that is neither model."
        ),
        fixture=fx.store_pet,
        signature=Signature(
            properties={
                "pet": Prop(
                    required=True,
                    nullable=False,
                    any_of=(
                        Prop(
                            type="object",
                            properties={
                                "name": Prop(type="string", required=True),
                                "lives": Prop(type="integer", required=True),
                            },
                        ),
                        Prop(
                            type="object",
                            properties={
                                "name": Prop(type="string", required=True),
                                "breed": Prop(type="string", required=True),
                            },
                        ),
                    ),
                ),
            },
        ),
    ),
]
