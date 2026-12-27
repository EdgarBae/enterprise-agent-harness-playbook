"""Hash-chained audit log in JSON Lines."""
import json
from collections.abc import Callable, Mapping
from datetime import datetime
from pathlib import Path
from typing import Any

from .models import AuditUnavailable, canonical, digest

FIRST_HASH = "0" * 64
MAX_STORED = 1000  # characters of JSON kept for any one field


def _storable(value: Any) -> Any:
    """The value as it will read back from the file, cut down if too large or not storable."""
    try:
        text = canonical(value)
        text.encode("utf-8")
        if len(text) <= MAX_STORED:
            return json.loads(text)
    except (TypeError, ValueError, RecursionError):
        try:
            text = ascii(value)
        except (ValueError, RecursionError):
            text = f"<unstorable {type(value).__name__}>"
    return text if len(text) <= MAX_STORED else text[:MAX_STORED] + "...(truncated)"


class JsonlAuditLog:
    """Each record carries the hash of the one before it, so edits show up in verify().

    Removal of records at the end is not detectable without an external copy of the last hash.
    """

    def __init__(self, path: Path, clock: Callable[[], datetime]) -> None:
        self._path = path
        self._clock = clock

    def record(self, *, trace_id: str, actor: str, event: str, tool: str = "",
               args: Mapping[str, Any] | None = None, outcome: str = "",
               detail: str = "", on_behalf_of: str = "") -> None:
        """Append one record. Callers must never pass tokens."""
        try:
            lines = self._lines()
            if lines and not lines[-1].endswith(b"\n"):
                raise ValueError("unterminated last record")
            last = json.loads(lines[-1]) if lines else {"seq": 0, "hash": FIRST_HASH}
            entry = {"seq": last["seq"] + 1, "time": self._clock().isoformat(),
                     "trace_id": trace_id, "actor": actor, "on_behalf_of": on_behalf_of, "event": event, "tool": tool,
                     "args": dict(args or {}), "outcome": outcome, "detail": detail,
                     "prev_hash": last["hash"]}
            entry = {key: _storable(value) for key, value in entry.items()}
            entry["hash"] = digest(entry)
            line = canonical(entry) + "\n"
            self._path.parent.mkdir(parents=True, exist_ok=True)
            with open(self._path, "a", encoding="utf-8", newline="\n") as f:
                f.write(line)
        except (OSError, ValueError, KeyError, TypeError, RecursionError) as error:
            raise AuditUnavailable(f"audit log unavailable: {type(error).__name__}") from error

    def entries(self) -> list[dict[str, Any]]:
        """Records in order, up to the first unreadable line (verify() reports it)."""
        records = []
        for line in self._lines():
            try:
                records.append(json.loads(line))
            except (ValueError, RecursionError):
                break
        return records

    def verify(self) -> tuple[bool, int | None]:
        """Recompute the chain and compare every byte.

        Returns (ok, sequence number of the first bad record).
        """
        previous = FIRST_HASH
        for seq, line in enumerate(self._lines(), 1):
            try:
                entry = json.loads(line)
                exact = (canonical(entry) + "\n").encode("utf-8") == line
                claimed = entry.pop("hash")
                good = (exact and entry["seq"] == seq and entry["prev_hash"] == previous
                        and digest(entry) == claimed)
            except (ValueError, KeyError, TypeError, AttributeError, RecursionError):
                good = False
            if not good:
                return False, seq
            previous = claimed
        return True, None

    def _lines(self) -> list[bytes]:
        """Raw lines with their line feed. Not splitlines: JSON strings may hold U+2028."""
        if not self._path.exists():
            return []
        try:
            data = self._path.read_bytes()
        except OSError as error:
            raise AuditUnavailable(f"audit log unavailable: {type(error).__name__}") from error
        *complete, rest = data.split(b"\n")
        return [line + b"\n" for line in complete] + ([rest] if rest else [])
