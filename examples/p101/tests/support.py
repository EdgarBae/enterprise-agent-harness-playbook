"""Shared test set-up: a temporary copy of the data, a temporary state and a settable clock."""
import json
import shutil
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

from harness.wiring import ROOT, build_harness, build_identity

QUESTION = "Can we take P-101 down for maintenance next month?"


class Clock:
    """A wall clock that moves only when a test says so."""

    def __init__(self) -> None:
        self.now = datetime(2031, 3, 15, 9, 0, tzinfo=timezone.utc)

    def __call__(self) -> datetime:
        return self.now

    def advance(self, **delta: int) -> None:
        """Move time forward."""
        self.now += timedelta(**delta)


class HarnessCase(unittest.TestCase):
    """Base class: every test gets its own data and state directories."""

    def setUp(self) -> None:
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.state = Path(temp.name) / "state"
        self.data = Path(temp.name) / "data"
        shutil.copytree(ROOT / "data", self.data)
        self.clock = Clock()
        self.identity = build_identity(self.state, self.data, self.clock)
        self.harness = self.build()

    def build(self, **options):
        """A harness over this test's directories."""
        return build_harness(self.state, data_dir=self.data, clock=self.clock, **options)

    def token(self, user: str = "planner") -> str:
        """A fresh demo token."""
        return self.identity.issue_demo_token(user)

    def edit_json(self, name: str, change) -> None:
        """Apply a change to a JSON data file."""
        path = self.data / name
        value = json.loads(path.read_text(encoding="utf-8"))
        change(value)
        path.write_text(json.dumps(value), encoding="utf-8")

    def edit_text(self, name: str, old: str, new: str) -> None:
        """Replace text in a data file."""
        path = self.data / name
        text = path.read_text(encoding="utf-8")
        self.assertIn(old, text)
        path.write_text(text.replace(old, new), encoding="utf-8")

    def work_orders(self) -> list:
        """Orders written so far."""
        path = self.state / "work_orders.json"
        return json.loads(path.read_text(encoding="utf-8")) if path.exists() else []

    def events(self) -> list[str]:
        """Event names in the audit log."""
        lines = (self.state / "audit.jsonl").read_text(encoding="utf-8").splitlines()
        return [json.loads(line)["event"] for line in lines]

    def break_audit_log(self) -> None:
        """Put a directory where the log file should be, so it cannot be written."""
        path = self.state / "audit.jsonl"
        path.unlink(missing_ok=True)
        path.mkdir(parents=True)
