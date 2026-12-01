"""Fixture functions and models. Cases point at these; they are not expected outputs."""

from __future__ import annotations

from enum import Enum
from typing import Literal, Optional

from pydantic import BaseModel, ConfigDict
from typing_extensions import NotRequired, Required, TypedDict

# Names of fixture bodies that actually ran. Loop cases use this as ground truth.
CALLS: list[str] = []

OVERLONG_RESULT = 80_000


def reset_calls() -> None:
    CALLS.clear()


class Priority(str, Enum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"


class Address(BaseModel):
    model_config = ConfigDict(extra="forbid")
    city: str
    postal_code: str


class Person(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name: str
    address: Address


class Policy(BaseModel):
    """A payload whose field is literally named ``required``."""

    model_config = ConfigDict(extra="forbid")
    required: str
    count: int = 1


class Movie(TypedDict, total=False):
    title: Required[str]
    year: int
    tagline: NotRequired[str]


def search_documents(query: str, *, limit: int = 10) -> str:
    """Search documents.

    Args:
        query: The search query.
        limit: Maximum number of hits to return.
    """
    return query[:limit]


def tag_item(item_id: str, label: str | None, note: Optional[str] = None) -> str:  # noqa: UP045
    """Tag an item.

    Args:
        item_id: Item identifier.
        label: Label, or null when the item is unlabeled.
        note: Optional operator note.
    """
    return item_id if note is None else f"{item_id}:{label}"


def join_words(sep: str, *words: str) -> str:
    """Join words.

    Args:
        sep: Separator placed between words.
        words: Words to join, in order.
    """
    return sep.join(words)


def record_event(event: str, **fields: str) -> str:
    """Record an event.

    Args:
        event: Event name.
        fields: Additional string fields.
    """
    return event


def paint(color: Literal["red", "blue", "green"]) -> str:
    """Paint a surface.

    Args:
        color: Primary color name.
    """
    CALLS.append("paint")
    return color


def set_priority(priority: Priority) -> str:
    """Set a priority.

    Args:
        priority: Urgency level.
    """
    return priority.value


def describe_movie(movie: Movie) -> str:
    """Describe a movie.

    Args:
        movie: Movie record. Title is required; year and tagline are not.
    """
    return str(movie["title"])


def set_policy(required: str, note: str = "") -> str:
    """Set a policy flag.

    Args:
        required: Requirement level for this policy.
        note: Optional operator note.
    """
    return required if not note else f"{required}:{note}"


def submit_policy(policy: Policy) -> str:
    """Submit a policy.

    Args:
        policy: Policy payload. The field named required is the level, not a keyword.
    """
    return policy.required


def save_person(person: Person) -> str:
    """Save a person record.

    Args:
        person: Person to store, including a nested address.
    """
    return person.name


def store_rows(rows: list[dict], labeled: list[dict[str, int]]) -> int:
    """Store rows.

    Args:
        rows: Untyped row objects.
        labeled: Rows whose values are integers.
    """
    return len(rows) + len(labeled)


def save_people(people: list[Person]) -> int:
    """Save people.

    Args:
        people: People to store.
    """
    return len(people)


def calibrate(sensor: str, gain: float = 1.0) -> str:
    """Calibrate a sensor.

    Args:
        sensor: Hardware sensor identifier from the lab inventory.
        gain: Amplification applied before sampling.
    """
    return sensor


def echo_id(value: int | str) -> str:
    """Echo an identifier.

    Args:
        value: Integer or string identifier.
    """
    return str(value)


def configure(enabled: bool, ratio: float) -> str:
    """Configure a feature.

    Args:
        enabled: Whether the feature is enabled.
        ratio: Sampling ratio.
    """
    return "on" if enabled else "off"


def get_weather(location: str, unit: Literal["C", "F"]) -> str:
    """Fetch the weather.

    Args:
        location: City name.
        unit: Temperature unit.
    """
    CALLS.append("get_weather")
    return f"sunny in {location} {unit}"


def set_limit(limit: int) -> str:
    """Set a numeric limit.

    Args:
        limit: Maximum number of items.
    """
    CALLS.append("set_limit")
    return str(limit)


def alpha(value: str) -> str:
    """Return the alpha view of a value.

    Args:
        value: Value to echo.
    """
    CALLS.append("alpha")
    return f"alpha:{value}"


def beta(value: str) -> str:
    """Return the beta view of a value.

    Args:
        value: Value to echo.
    """
    CALLS.append("beta")
    return f"beta:{value}"


def big_blob(label: str) -> str:
    """Return a very large tool result.

    Args:
        label: Label stored with the blob. It does not change the payload size.
    """
    CALLS.append("big_blob")
    return "x" * OVERLONG_RESULT
