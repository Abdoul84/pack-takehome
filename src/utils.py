"""Shared paths, DuckDB helpers, and session reconstruction utilities."""

from __future__ import annotations

import sys
from collections import defaultdict, deque
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path

DEFAULT_SESSION_MINUTES = 30


def repo_root() -> Path:
    return Path(__file__).resolve().parent.parent


def data_path(name: str) -> Path:
    return repo_root() / "data" / name


def db_path() -> Path:
    return repo_root() / "analytics.db"


def exit_with(msg: str, code: int = 1) -> None:
    print(msg, file=sys.stderr)
    raise SystemExit(code)


def require_files(pairs: list[tuple[Path, str]]) -> None:
    """Fail fast with paths if any expected file is missing."""
    missing = [(path, desc) for path, desc in pairs if not path.is_file()]
    if not missing:
        return
    lines = ["Missing required file(s):"]
    for path, desc in missing:
        lines.append(f"  — {desc}: {path}")
    lines.append(
        "Add the take-home inputs under data/ (see README), then run again."
    )
    exit_with("\n".join(lines))


def normalize_user_id(value: object) -> int:
    return int(str(value).strip())


def parse_timestamp_iso(ts: str) -> datetime:
    """Parse RFC3339 timestamps from exports (Z suffix)."""
    return datetime.fromisoformat(ts.replace("Z", "+00:00"))


@dataclass(frozen=True)
class RawEvent:
    event_id: str
    user_id: int
    mentor_id: str
    timestamp: datetime
    event_type: str


def load_booking_events(records: list[dict]) -> list[RawEvent]:
    out: list[RawEvent] = []
    for row in records:
        out.append(
            RawEvent(
                event_id=str(row["event_id"]),
                user_id=normalize_user_id(row["user_id"]),
                mentor_id=str(row["mentor_id"]),
                timestamp=parse_timestamp_iso(row["timestamp"]),
                event_type=str(row["event_type"]),
            )
        )
    return out


@dataclass
class SessionRow:
    session_id: int
    user_id: int
    mentor_id: str
    session_started: datetime
    session_ended: datetime
    start_event_id: str
    end_event_id: str | None
    imputed_end: bool


def pair_sessions(events: list[RawEvent]) -> list[SessionRow]:
    """
    Match session_started with the next session_ended per (user_id, mentor_id).
    Unmatched session_started rows get session_ended = start + DEFAULT_SESSION_MINUTES.
    Events must be processed in chronological order.
    """
    ordered = sorted(events, key=lambda e: (e.timestamp, e.event_id))
    stack: dict[tuple[int, str], deque] = defaultdict(deque)
    sessions: list[SessionRow] = []
    next_id = 1

    for e in ordered:
        if e.event_type == "session_started":
            stack[(e.user_id, e.mentor_id)].append(e)
        elif e.event_type == "session_ended":
            key = (e.user_id, e.mentor_id)
            q = stack[key]
            if q:
                st = q.popleft()
                end_ts = e.timestamp
                if end_ts < st.timestamp:
                    end_ts = st.timestamp + timedelta(minutes=DEFAULT_SESSION_MINUTES)
                sessions.append(
                    SessionRow(
                        session_id=next_id,
                        user_id=st.user_id,
                        mentor_id=st.mentor_id,
                        session_started=st.timestamp,
                        session_ended=end_ts,
                        start_event_id=st.event_id,
                        end_event_id=e.event_id,
                        imputed_end=False,
                    )
                )
                next_id += 1
            # orphan session_ended with no prior start: drop (telemetry glitch)

    delta = timedelta(minutes=DEFAULT_SESSION_MINUTES)
    for (_uid, _mid), q in stack.items():
        for st in q:
            sessions.append(
                SessionRow(
                    session_id=next_id,
                    user_id=st.user_id,
                    mentor_id=st.mentor_id,
                    session_started=st.timestamp,
                    session_ended=st.timestamp + delta,
                    start_event_id=st.event_id,
                    end_event_id=None,
                    imputed_end=True,
                )
            )
            next_id += 1

    sessions.sort(key=lambda s: (s.session_started, s.session_id))
    return sessions
