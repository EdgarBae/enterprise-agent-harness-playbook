"""Approval requests kept in a JSON file."""
import json
import os
from dataclasses import asdict
from pathlib import Path

from .models import ApprovalRequest, Verdict


class FileApprovalStore:
    """One JSON object per request id. No locking: one process at a time."""

    def __init__(self, path: Path) -> None:
        self._path = path

    def save(self, request: ApprovalRequest) -> None:
        """Insert or replace a request."""
        records = self._load()
        records[request.id] = asdict(request)
        self._path.parent.mkdir(parents=True, exist_ok=True)
        partial = self._path.with_suffix(".partial")
        partial.write_text(json.dumps(records, indent=2), encoding="utf-8")
        os.replace(partial, self._path)

    def get(self, request_id: str) -> ApprovalRequest | None:
        """Return a request or None."""
        record = self._load().get(request_id)
        if record is None:
            return None
        record["verdict"] = Verdict(record["verdict"])
        for name in ("conditions", "findings", "evidence_summary", "evidence_calls"):
            record[name] = tuple(record[name])
        return ApprovalRequest(**record)

    def _load(self) -> dict[str, dict]:
        if not self._path.exists():
            return {}
        return json.loads(self._path.read_text(encoding="utf-8"))
