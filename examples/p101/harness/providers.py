"""Local tool providers. Each reads or writes one kind of record."""
import json
import os
import re
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

from .models import ParamSpec, ToolResult, ToolSpec
from .tables import MalformedTable, read_table

PAGE_SIZE = 50

EQUIPMENT_ID = ParamSpec("equipment_id", str, r"[A-Z]-\d{3}")
PROCESS_ID = ParamSpec("process_id", str, r"U\d{2}")
MONTH = ParamSpec("month", str, r"\d{4}-(0[1-9]|1[0-2])")


class CsvProvider:
    """Read tools backed by CSV files: rows that equal all arguments are returned.

    Equipment names are translated to standard ids before filtering, so a record filed under
    another system's name cannot be missed.
    """

    TOOLS: tuple[ToolSpec, ...] = ()

    def __init__(self, data_dir: Path, aliases: Mapping[str, str],
                 page_size: int = PAGE_SIZE) -> None:
        self._data_dir = data_dir
        self._aliases = aliases
        self._page_size = page_size

    def specs(self) -> Sequence[ToolSpec]:
        """Tools offered by this provider."""
        return self.TOOLS

    def invoke(self, tool: str, args: Mapping[str, Any],
               idempotency_key: str | None = None) -> ToolResult:
        """Read the source of a tool and report how fresh and how complete the answer is."""
        spec = next(spec for spec in self.TOOLS if spec.name == tool)
        source = spec.source
        meta = json.loads((self._data_dir / "sources.json").read_text(encoding="utf-8"))
        as_of = meta["sources"][source]["as_of"]
        try:
            table = read_table(self._data_dir / f"{source}.csv")
        except MalformedTable as error:
            return ToolResult("error", source, as_of, message=str(error))
        for row in table:
            if (name := row.get("equipment_id")) is None:
                continue
            standard = self._aliases.get(name.strip().casefold())
            if standard is None:
                return ToolResult("error", source, as_of, message=(
                    f"unregistered equipment name {name[:40]!r} in {source}"))
            if name != standard:
                row.update(equipment_id=standard, source_name=name)
        for number, row in enumerate(table, 1):  # a key nobody can match must not vanish
            for param in spec.params:
                if param.pattern and not re.fullmatch(param.pattern, row[param.name]):
                    return ToolResult("error", source, as_of, message=(
                        f"unreadable {param.name} {row[param.name][:40]!r} "
                        f"in {source} record {number}"))
        rows = [r for r in table if all(r[k] == v for k, v in args.items())]
        if not rows:
            return ToolResult("empty", source, as_of, message="no matching rows")
        page = rows[:self._page_size]
        truncated = len(rows) > len(page)
        return ToolResult("ok", source, as_of, len(rows), len(page), truncated,
                          str(len(page)) if truncated else None, tuple(page))


class MaintenanceProvider(CsvProvider):
    """Inspection history and spare parts."""

    TOOLS = (
        ToolSpec("get_maintenance", "Inspection history of one equipment",
                 (EQUIPMENT_ID,), "equipment_id", "maintenance"),
        ToolSpec("get_spare_parts", "Spare part stock for one equipment",
                 (EQUIPMENT_ID,), "equipment_id", "spare_parts"),
    )


class PlanningProvider(CsvProvider):
    """Monthly production plan."""

    TOOLS = (
        ToolSpec("get_production_plan", "Plan and stoppable days of a process unit",
                 (PROCESS_ID, MONTH), "process_id", "production_plan"),
    )


class WorkOrderProvider:
    """Creates work orders in a JSON file. Repeating an idempotency key creates nothing."""

    SPEC = ToolSpec("create_work_order", "Create a maintenance work order",
                    (EQUIPMENT_ID, MONTH, ParamSpec("duration_days", int, bounds=(1, 31))),
                    "equipment_id", "work_orders", writes=True)

    def __init__(self, path: Path) -> None:
        self._path = path

    def specs(self) -> Sequence[ToolSpec]:
        """Tools offered by this provider."""
        return [self.SPEC]

    def invoke(self, tool: str, args: Mapping[str, Any],
               idempotency_key: str | None = None) -> ToolResult:
        """Create the order, or return the one already made for this key."""
        if idempotency_key is None:
            raise ValueError("a write needs an idempotency key")
        orders = (json.loads(self._path.read_text(encoding="utf-8"))
                  if self._path.exists() else [])
        order = next((o for o in orders if o["idempotency_key"] == idempotency_key), None)
        message = "existing order returned"
        if order is not None and any(order.get(k) != v for k, v in args.items()):
            raise ValueError("this key already belongs to another order")
        if order is None:
            order = {"order_id": f"WO-{len(orders) + 1:04d}",
                     "idempotency_key": idempotency_key, **args}
            self._path.parent.mkdir(parents=True, exist_ok=True)
            partial = self._path.with_suffix(".partial")
            partial.write_text(json.dumps(orders + [order], indent=2), encoding="utf-8")
            os.replace(partial, self._path)
            message = "order created"
        return ToolResult("ok", self.SPEC.source, None, 1, 1, data=(order,), message=message)
