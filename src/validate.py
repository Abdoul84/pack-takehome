"""
Strict data-quality checks against analytics.db (run after ingest).
Exit code 0 = all checks passed; non-zero = failure.

  python3 src/validate.py
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

try:
    import duckdb
except ImportError as exc:
    print(
        "Error: duckdb is not installed.\n"
        "  python3 -m pip install -r requirements.txt\n"
        "  (Recommended: python3 -m venv .venv && source .venv/bin/activate first.)",
        file=sys.stderr,
    )
    raise SystemExit(1) from exc

from src.utils import db_path, exit_with


def run_check(name: str, sql: str, con: object) -> int:
    bad = con.execute(sql).fetchone()[0]
    status = "PASS" if bad == 0 else "FAIL"
    print(f"[{status}] {name}: {bad} offending row(s)")
    return 0 if bad == 0 else 1


def main() -> int:
    db = db_path()
    if not db.is_file():
        exit_with(
            f"Missing database: {db}\n"
            "Run ingest first from the project root:\n"
            "  python3 src/ingest.py"
        )

    try:
        con = duckdb.connect(str(db), read_only=True)
    except duckdb.Error as exc:
        exit_with(f"Could not open {db}: {exc}")

    rc = 0

    try:
        # 1) Session lifecycle events must reference a user present in the export.
        rc |= run_check(
            "session_* / booking_confirmed events reference dim_users",
            """
            SELECT COUNT(*)
            FROM raw_booking_events e
            LEFT JOIN dim_users u ON u.user_id = CAST(e.user_id AS BIGINT)
            WHERE u.user_id IS NULL
              AND e.event_type IN (
                'session_started',
                'session_ended',
                'booking_confirmed'
              )
            """,
            con,
        )

        # 2) Session facts reference known mentors.
        rc |= run_check(
            "fct_sessions.mentor_id exists in dim_mentors",
            """
            SELECT COUNT(*)
            FROM fct_sessions f
            LEFT JOIN dim_mentors m ON f.mentor_id = m.mentor_id
            WHERE m.mentor_id IS NULL
            """,
            con,
        )

        # 3) Session end is not before session start (allows equal for zero-length).
        rc |= run_check(
            "fct_sessions.session_ended >= session_started",
            """
            SELECT COUNT(*) FROM fct_sessions WHERE session_ended < session_started
            """,
            con,
        )

        # 4) No duplicate event_id in raw stream.
        rc |= run_check(
            "raw_booking_events.event_id is unique",
            """
            SELECT COUNT(*) - COUNT(DISTINCT event_id) FROM raw_booking_events
            """,
            con,
        )
    except duckdb.Error as exc:
        con.close()
        exit_with(
            f"Validation query failed: {exc}\n"
            "The database may be from an older ingest. Re-run: python3 src/ingest.py"
        )

    con.close()
    if rc == 0:
        print("All validation checks passed.")
    else:
        print("One or more checks failed.", file=sys.stderr)
    return rc


if __name__ == "__main__":
    raise SystemExit(main())
