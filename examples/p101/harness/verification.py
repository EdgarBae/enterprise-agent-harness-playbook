"""Checks on tool results and the deterministic decision rules.

The verdict is computed here from verified results. Nothing a planner says can set it.
"""
import sys
from calendar import monthrange
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import date, timedelta
from typing import Any

from .models import Finding, QuestionContext, ToolCall, ToolResult, Verdict

Results = Sequence[tuple[ToolCall, ToolResult]]

LABELS = {"get_maintenance": "maintenance history", "get_spare_parts": "spare part stock",
          "get_production_plan": "production plan"}


def _text(value: object) -> str:
    """A field that must not be blank."""
    if not isinstance(value, str) or not value.strip():
        raise ValueError("blank field")
    return value


REQUIRED_FIELDS = {
    "get_maintenance": {"inspected_on": date.fromisoformat, "vibration_mm_s": float,
                        "status": _text, "est_days": int},
    "get_spare_parts": {"part": _text, "stock": int, "required_qty": int, "lead_time_days": int},
    "get_production_plan": {"stoppable_days": int},
}
UNBOUNDED = sys.float_info.max  # still rejects infinity; nan fails every comparison
RANGES = {"vibration_mm_s": (0, UNBOUNDED), "est_days": (1, UNBOUNDED), "stoppable_days": (0, None),
          "stock": (0, UNBOUNDED), "required_qty": (1, UNBOUNDED), "lead_time_days": (0, UNBOUNDED)}


@dataclass(frozen=True)
class Assessment:
    """Verdict with its findings, the results it rests on and the work order it supports."""

    verdict: Verdict
    findings: tuple[Finding, ...]
    used: tuple[tuple[ToolCall, ToolResult], ...] = ()
    work_order: Mapping[str, Any] | None = None


def next_month(today: date) -> date:
    """First day of the month after the given date."""
    return (today.replace(day=1) + timedelta(days=32)).replace(day=1)


def base_reads(context: QuestionContext) -> list[ToolCall]:
    """The reads every decision needs."""
    equipment = {"equipment_id": context.equipment_id}
    return [ToolCall("get_maintenance", equipment), ToolCall("get_spare_parts", equipment),
            ToolCall("get_production_plan",
                     {"process_id": context.process_id, "month": context.month})]


def standby_read(context: QuestionContext) -> ToolCall | None:
    """The extra read needed when the stop window is short and a standby exists."""
    if context.standby_id is None:
        return None
    return ToolCall("get_maintenance", {"equipment_id": context.standby_id})


def _latest(result: ToolResult) -> Mapping[str, Any]:
    return max(result.data, key=lambda row: date.fromisoformat(row["inspected_on"]))


def _contradiction(call: ToolCall, rows: Sequence[Mapping[str, Any]],
                   month: str) -> str | None:
    """Why well-formed rows still cannot be true or cannot be told apart, or None."""
    days = monthrange(*map(int, month.split("-")))[1]  # a None bound means this many
    for row in rows:
        for name, value in call.args.items():
            if row.get(name) != value:
                return f"row for another {name}"
        for name, parse in REQUIRED_FIELDS[call.tool].items():
            if name not in RANGES:
                continue
            low, high = RANGES[name]
            if not low <= parse(row[name]) <= (days if high is None else high):
                return f"{name} is out of range: {row[name]!r}"
    if call.tool == "get_production_plan" and len(rows) != 1:
        return f"expected one production plan row, got {len(rows)}"
    if call.tool == "get_spare_parts":
        if len({row["part"].strip().casefold() for row in rows}) != len(rows):
            return "duplicate part rows"
    if call.tool == "get_maintenance":
        newest = max(date.fromisoformat(row["inspected_on"]) for row in rows)
        same_day = [{k: v for k, v in r.items() if k != "source_name"} for r in rows
                    if date.fromisoformat(r["inspected_on"]) == newest]
        if any(row != same_day[0] for row in same_day):
            return f"different records dated {newest}"
        if int(same_day[0]["est_days"]) > days:  # older jobs may have been longer
            return f"est_days is out of range: {same_day[0]['est_days']!r}"
    return None


def _window(context: QuestionContext, history: ToolResult, plan: ToolResult) -> tuple[int, int]:
    """(stoppable days, needed days including the margin)."""
    margin = context.rules["stop_window"]["margin_days"]
    return int(plan.data[0]["stoppable_days"]), int(_latest(history)["est_days"]) + margin


def window_is_short(context: QuestionContext, results: Results) -> bool:
    """True when the results show fewer stoppable days than the job needs."""
    ok = {call.tool: result for call, result in results
          if call in base_reads(context) and result.status == "ok"}
    try:
        stoppable, needed = _window(context, ok["get_maintenance"], ok["get_production_plan"])
    except (KeyError, IndexError, TypeError, ValueError):
        return False  # unusable data is for the verifier to name, not for the planner to trip on
    return stoppable < needed


class Verifier:
    """Accepts a result only if it is complete, fresh and well formed, then applies the rules."""

    def __init__(self, sources: Mapping[str, Mapping[str, Any]]) -> None:
        self._sources = sources

    def assess(self, context: QuestionContext, results: Results) -> Assessment:
        """Verify the required reads and decide. Missing evidence means CANNOT_DECIDE."""
        used = [self._find(call, results) for call in base_reads(context)]
        if problems := self._problems(context, used):
            return Assessment(Verdict.CANNOT_DECIDE, tuple(problems), _present(used))
        history, parts, plan = (result for _, result in used)
        stoppable, needed = _window(context, history, plan)
        head = (f"stoppable {stoppable} days, needed {needed} days "
                "(maintenance plus margin)")
        basis = context.rules["stop_window"]["basis"]
        if stoppable >= needed:
            window_findings = [Finding(Verdict.FEASIBLE, head, basis=basis)]
        elif (follow_up := standby_read(context)) is None:
            window_findings = [Finding(
                Verdict.NOT_FEASIBLE, f"{head}, no standby equipment",
                "Move the job to a month with enough stoppable days.", basis)]
        else:
            used.append(self._find(follow_up, results))
            if problems := self._problems(context, used[-1:]):
                return Assessment(Verdict.CANNOT_DECIDE, tuple(problems), _present(used))
            window_findings = [self._standby(context, head, used[-1][1])]

        latest = _latest(history)
        status = Finding(Verdict.FEASIBLE, f"latest inspection {latest['inspected_on']}: "
                         f"{latest['status']}, vibration {latest['vibration_mm_s']}")
        findings = [status, *self._spare_parts(context, parts), *window_findings]
        levels = {f.level for f in findings}
        verdict = next(v for v in (Verdict.NOT_FEASIBLE, Verdict.CONDITIONAL, Verdict.FEASIBLE)
                       if v in levels)
        order = None
        if verdict is not Verdict.NOT_FEASIBLE:
            order = {"equipment_id": context.equipment_id, "month": context.month,
                     "duration_days": int(latest["est_days"])}
        return Assessment(verdict, tuple(findings), _present(used), order)

    @staticmethod
    def _find(call: ToolCall, results: Results) -> tuple[ToolCall, ToolResult | None]:
        """The latest result for exactly this call. A call with other arguments does not count."""
        return call, next((r for c, r in reversed(results) if c == call), None)

    def _problems(self, context: QuestionContext,
                  reads: Sequence[tuple[ToolCall, ToolResult | None]]) -> list[Finding]:
        found = []
        for call, result in reads:
            label = LABELS[call.tool]
            if call == standby_read(context):
                label = f"standby {context.standby_id} {label}"
            if problem := self._problem(call, result, context):
                reason, action = problem
                found.append(Finding(Verdict.CANNOT_DECIDE, f"{label}: {reason}",
                                     action.format(label=label)))
        return found

    def _problem(self, call: ToolCall, result: ToolResult | None,
                 context: QuestionContext) -> tuple[str, str] | None:
        """(reason, next action) if the result cannot be used."""
        today = context.business_date
        if result is None:
            return "was not retrieved", "Check the planner: it never asked for the {label}."
        if result.status == "denied":
            return (f"access denied ({result.message})",
                    "Request access to the {label} or ask someone who has it.")
        if result.status == "empty" or (result.status == "ok" and not result.data):
            return "0 rows", "Ask the data owner whether the {label} has been registered."
        if result.status != "ok":
            return (f"retrieval failed ({result.message})",
                    "Check the source of the {label} and ask again.")
        if result.truncated:
            return (f"truncated ({result.returned} of {result.total} rows)",
                    "Narrow the query so that the complete {label} is returned.")
        try:
            dates = [date.fromisoformat(result.as_of or "")]
            for row in result.data:
                parsed = {k: parse(row[k]) for k, parse in REQUIRED_FIELDS[call.tool].items()}
                dates += [v for v in parsed.values() if isinstance(v, date)]
        except (KeyError, TypeError, ValueError):
            return "required field missing or unreadable", "Fix the {label} records."
        if max(dates) > today:
            return (f"dated {max(dates)}, after the business date {today}",
                    "Check the business date and the load time of the {label}.")
        if max(dates) > dates[0]:
            return (f"inspection dated {max(dates)}, after the load date {dates[0]}",
                    "Check the dates and the load time of the {label}.")
        age = (today - dates[0]).days
        allowed = self._sources[result.source]["max_age_days"]
        if age > allowed:
            return (f"stale data ({age} days old, {allowed} allowed)",
                    "Refresh the {label} and ask again.")
        if reason := _contradiction(call, result.data, context.month):
            return reason, "Fix the {label} records."
        if call.tool == "get_maintenance":  # a fresh load can still carry an old inspection
            inspected = date.fromisoformat(_latest(result)["inspected_on"])
            age = (today - inspected).days
            allowed = context.rules["inspection_age"]["max_days"]
            if age > allowed:
                return (f"latest inspection {inspected} is {age} days old, {allowed} allowed",
                        "Inspect again and record it in the {label}.")
        return None

    @staticmethod
    def _spare_parts(context: QuestionContext, result: ToolResult) -> list[Finding]:
        days_left = (next_month(context.business_date) - context.business_date).days
        basis = context.rules["spare_parts"]["basis"]
        findings = []
        for row in result.data:
            part, stock = row["part"], int(row["stock"])
            need, lead = int(row["required_qty"]), int(row["lead_time_days"])
            head = f"spare part {part}: stock {stock}, required {need}"
            if stock >= need:
                findings.append(Finding(Verdict.FEASIBLE, head, basis=basis))
            elif lead < days_left:  # arriving on the 1st is not before next month
                findings.append(Finding(
                    Verdict.CONDITIONAL, f"{head}, lead time {lead} days",
                    f"Order {part} now and confirm delivery before next month.", basis))
            else:
                findings.append(Finding(
                    Verdict.NOT_FEASIBLE,
                    f"{head}, lead time {lead} days so it cannot arrive before next month",
                    f"Look for urgent supply of {part} or postpone the maintenance month.", basis))
        return findings

    @staticmethod
    def _standby(context: QuestionContext, head: str, history: ToolResult) -> Finding:
        standby = context.standby_id
        vibration = float(_latest(history)["vibration_mm_s"])
        rule = context.rules["standby_health"]
        limit, basis = rule["vibration_limit_mm_s"], rule["basis"]
        text = f"{head}, standby {standby} vibration {vibration}"
        if vibration <= limit:
            return Finding(Verdict.CONDITIONAL, f"{text} (limit {limit} or lower)",
                           f"Confirm a changeover run of standby {standby} before the job.", basis)
        return Finding(Verdict.NOT_FEASIBLE, f"{text} (above limit {limit})",
                       f"Maintain {standby} first or move to another month.", basis)


def _present(reads: Sequence[tuple[ToolCall, ToolResult | None]]
             ) -> tuple[tuple[ToolCall, ToolResult], ...]:
    return tuple((call, result) for call, result in reads if result is not None)
