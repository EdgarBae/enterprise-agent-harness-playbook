"""Domain routing: decide what kind of question this is and which tools are visible."""
import re
from dataclasses import dataclass


@dataclass(frozen=True)
class Route:
    """A matched domain and the tools a planner may see for it."""

    domain: str
    tools: tuple[str, ...]


ROUTES = (
    (Route("maintenance planning", ("get_maintenance", "get_spare_parts", "get_production_plan")),
     (r"maintenance|repair|\btake\b.*\bdown\b", r"\bnext\s+month\b")),
)


def route(question: str) -> Route | None:
    """Return the first domain whose patterns all match, or None."""
    for matched, patterns in ROUTES:
        if all(re.search(p, question, re.IGNORECASE) for p in patterns):
            return matched
    return None
