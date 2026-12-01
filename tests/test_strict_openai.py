"""OpenAI strict-mode checker, against the published subset."""

from __future__ import annotations

from toolcompat.validators.strict_openai import StrictLimits, check_openai_strict


def _flat(**properties: dict) -> dict:
    return {
        "type": "object",
        "properties": properties,
        "required": list(properties),
        "additionalProperties": False,
    }


def test_docs_example_passes() -> None:
    schema = _flat(
        location={"type": "string", "description": "The location to get the weather for"},
        unit={"type": "string", "enum": ["F", "C"], "description": "Temperature unit"},
    )
    assert check_openai_strict(schema) == []


def test_nullable_union_passes() -> None:
    schema = _flat(unit={"type": ["string", "null"], "enum": ["F", "C"]})
    assert check_openai_strict(schema) == []


def test_string_number_and_array_constraints_pass() -> None:
    schema = _flat(
        username={
            "type": "string",
            "pattern": "^[a-z]+$",
            "format": "email",
            "minLength": 1,
            "maxLength": 8,
        },
        value={"type": "number", "minimum": -1, "maximum": 1, "multipleOf": 0.5},
        tags={"type": "array", "minItems": 1, "maxItems": 3, "items": {"type": "string"}},
    )
    assert check_openai_strict(schema) == []


def test_missing_additional_properties_fails() -> None:
    schema = {
        "type": "object",
        "properties": {"name": {"type": "string"}},
        "required": ["name"],
    }
    assert any("additionalProperties" in error for error in check_openai_strict(schema))


def test_additional_properties_true_fails() -> None:
    schema = _flat(name={"type": "string"})
    schema["additionalProperties"] = True
    assert any("additionalProperties" in error for error in check_openai_strict(schema))


def test_optional_property_fails() -> None:
    schema = _flat(name={"type": "string"}, note={"type": "string"})
    schema["required"] = ["name"]
    assert any("required must equal properties" in error for error in check_openai_strict(schema))


def test_default_keyword_fails() -> None:
    schema = _flat(limit={"type": "integer", "default": 10})
    assert any("default" in error for error in check_openai_strict(schema))


def test_oneof_and_allof_fail() -> None:
    one_of = _flat(value={"oneOf": [{"type": "string"}, {"type": "integer"}]})
    all_of = _flat(value={"allOf": [{"type": "string"}]})
    assert any("oneOf" in error for error in check_openai_strict(one_of))
    assert any("allOf" in error for error in check_openai_strict(all_of))


def test_root_anyof_fails() -> None:
    schema = {"anyOf": [{"type": "object", "properties": {}, "required": [], "additionalProperties": False}]}
    assert any("root" in error for error in check_openai_strict(schema))


def test_tuple_items_fail() -> None:
    schema = _flat(pair={"type": "array", "items": [{"type": "string"}, {"type": "integer"}]})
    assert any("tuple" in error for error in check_openai_strict(schema))


def test_unsupported_format_fails() -> None:
    schema = _flat(value={"type": "string", "format": "int32"})
    assert any("format" in error for error in check_openai_strict(schema))


def test_nested_object_must_be_closed() -> None:
    schema = _flat(
        address={
            "type": "object",
            "properties": {"city": {"type": "string"}},
            "required": ["city"],
        }
    )
    assert any(
        "address" in error and "additionalProperties" in error for error in check_openai_strict(schema)
    )


def test_local_ref_is_checked() -> None:
    schema = {
        "type": "object",
        "properties": {"person": {"$ref": "#/$defs/Person"}},
        "required": ["person"],
        "additionalProperties": False,
        "$defs": {
            "Person": {
                "type": "object",
                "properties": {"name": {"type": "string"}},
                "required": ["name"],
                "additionalProperties": False,
            }
        },
    }
    assert check_openai_strict(schema) == []


def test_ref_target_that_is_open_fails() -> None:
    schema = {
        "type": "object",
        "properties": {"person": {"$ref": "#/$defs/Person"}},
        "required": ["person"],
        "additionalProperties": False,
        "$defs": {"Person": {"type": "object", "properties": {"name": {"type": "string"}}}},
    }
    assert any("additionalProperties" in error for error in check_openai_strict(schema))


def test_depth_limit() -> None:
    schema: dict = {"type": "string"}
    for _ in range(4):
        schema = {
            "type": "object",
            "properties": {"child": schema},
            "required": ["child"],
            "additionalProperties": False,
        }
    assert any("nesting" in error for error in check_openai_strict(schema, limits=StrictLimits(max_depth=2)))


def test_property_budget() -> None:
    schema = _flat(a={"type": "string"}, b={"type": "string"})
    assert any(
        "properties" in error for error in check_openai_strict(schema, limits=StrictLimits(max_properties=1))
    )
