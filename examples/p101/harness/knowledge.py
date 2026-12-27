"""Domain knowledge from JSON: equipment names, relations and rules."""
import json
import re
from collections.abc import Mapping
from copy import deepcopy
from pathlib import Path
from typing import Any

from .tables import read_table


# Optional digits, letters, optional hyphen, three digits, plus any suffix.
TAG = re.compile(r"(?<![A-Za-z0-9])\d*[A-Za-z]+-?\d{3}(?:-?[A-Za-z0-9]+)*")


class JsonKnowledgeStore:
    """Reads the ontology file and the table of names used by different systems."""

    def __init__(self, ontology_path: Path, names_path: Path) -> None:
        self._ontology = json.loads(ontology_path.read_text(encoding="utf-8"))
        self._names = read_table(names_path)
        self._aliases: dict[str, str] = {}
        for row in self._names:
            standard = self._aliases.setdefault(row["alias"].strip().casefold(), row["standard_id"])
            if standard != row["standard_id"]:
                raise ValueError(f"alias {row['alias']!r} names two equipment")

    def aliases(self) -> Mapping[str, str]:
        """Every name any system uses, case folded, to the standard equipment id."""
        return dict(self._aliases)

    def find_equipment(self, question: str) -> dict[str, str]:
        """Return {standard id: alias as listed} for every name found in the text."""
        found = {}
        for row in self._names:
            pattern = rf"(?<![A-Za-z0-9-]){re.escape(row['alias'])}(?![A-Za-z0-9-])"
            if re.search(pattern, question, re.IGNORECASE):
                found[row["standard_id"]] = row["alias"]
        return found

    def unknown_tags(self, question: str) -> list[str]:
        """Tokens shaped like equipment tags that are not a registered name."""
        return [tag for tag in TAG.findall(question) if tag.casefold() not in self._aliases]

    def unit_of(self, resource_id: str) -> str | None:
        """A process unit is its own unit; equipment belongs to one through part_of."""
        if resource_id in self._ontology["concepts"]["process"]:
            return resource_id
        units = self._related("part_of", source=resource_id)
        return units[0] if units else None

    def products_of(self, process_id: str) -> list[str]:
        """Follow the makes relation."""
        return self._related("makes", source=process_id)

    def standby_for(self, equipment_id: str) -> str | None:
        """Follow the standby_for relation backwards."""
        standbys = self._related("standby_for", target=equipment_id)
        return standbys[0] if standbys else None

    def rules(self) -> Mapping[str, Any]:
        """Rules with thresholds, text and basis."""
        return deepcopy(self._ontology["rules"])

    def _related(self, kind: str, *, source: str | None = None,
                 target: str | None = None) -> list[str]:
        return [r["to"] if source is not None else r["from"]
                for r in self._ontology["relations"]
                if r["type"] == kind
                and (source is None or r["from"] == source)
                and (target is None or r["to"] == target)]
