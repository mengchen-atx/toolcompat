"""Small tool module used by the ToolCompat Agent Skill and README.

Run from the repository root:

    toolcompat check examples/check_tools.py:get_weather
    toolcompat check examples/check_tools.py:broken_annotation
"""

from __future__ import annotations


def get_weather(location: str, unit: str = "C") -> str:
    """Fetch the weather.

    Args:
        location: City name.
        unit: Temperature unit.
    """
    return f"sunny in {location} {unit}"


def broken_annotation(value: MissingType) -> str:
    """Annotation that cannot be resolved. ``toolcompat check`` reports this."""
    return str(value)
