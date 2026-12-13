"""The same ``get_weather`` fixture, defined in a module with postponed annotations.

``from __future__ import annotations`` stores every annotation as a string (PEP 563).
Only ``sig_postponed_annotations`` uses this module, so a converter that cannot
resolve string annotations fails that one case instead of every case that
happens to use an imported annotation such as ``Literal``.
"""

from __future__ import annotations

from typing import Literal


def get_weather_postponed(location: str, unit: Literal["C", "F"]) -> str:
    """Fetch the weather.

    Args:
        location: City name.
        unit: Temperature unit.
    """
    return f"sunny in {location} {unit}"
