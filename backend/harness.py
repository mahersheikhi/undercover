"""Store queue runs and recover claim attempts."""

import json
import sqlite3
from typing import Any
from uuid import uuid4

from backend.storage import _add_event, database


def create_run(mode: str, cap: int | None, claim_id: str | None) -> str:
    """Create one active run."""
    run_id = uuid4().hex
    with database() as connection:
        connection.execute("BEGIN IMMEDIATE")
        if connection.execute(
            "SELECT 1 FROM harness_runs WHERE status = 'active'"
        ).fetchone():
            raise ValueError("An agent run is already active")
        if claim_id is not None:
            row = connection.execute(
                "SELECT status FROM claims WHERE claim_id = ?", (claim_id,)
            ).fetchone()
            if row is None:
                raise LookupError("Claim not found")
            if row["status"] != "waiting":
                raise ValueError("Only a waiting claim can be started")
        connection.execute(
            "INSERT INTO harness_runs (run_id, mode, cap, claim_id) "
            "VALUES (?, ?, ?, ?)",
            (run_id, mode, cap, claim_id),
        )
    return run_id


def _run(connection: sqlite3.Connection, run_id: str) -> sqlite3.Row:
    row = connection.execute(
        "SELECT * FROM harness_runs WHERE run_id = ?", (run_id,)
    ).fetchone()
    if row is None:
        raise LookupError("Run not found")
    return row


def read_run(run_id: str | None) -> dict[str, Any] | None:
    """Return a run, or the latest run when no ID is supplied."""
    with database() as connection:
        if run_id is None:
            row = connection.execute(
                "SELECT run_id FROM harness_runs ORDER BY rowid DESC LIMIT 1"
            ).fetchone()
            if row is None:
                return None
            run_id = str(row["run_id"])
        result = dict(_run(connection, run_id))
        rows = connection.execute(
            "SELECT i.claim_id, i.state, c.decision, c.status, c.paid_amount "
            "FROM harness_items i JOIN claims c USING (claim_id) "
            "WHERE i.run_id = ? ORDER BY i.rowid",
            (run_id,),
        )
        result["items"] = [
            dict(row)
            | {"decision": json.loads(row["decision"]) if row["decision"] else None}
            for row in rows
        ]
        result["attempts"] = [
            dict(row)
            for row in connection.execute(
                "SELECT attempt_id, claim_id, outcome, detail FROM harness_attempts "
                "WHERE run_id = ? ORDER BY rowid",
                (run_id,),
            )
        ]
        return result


def _eligible(connection: sqlite3.Connection, run: sqlite3.Row) -> list[str]:
    count = connection.execute(
        "SELECT COUNT(*) FROM harness_items WHERE run_id = ?", (run["run_id"],)
    ).fetchone()[0]
    has_space = run["cap"] is None or count < run["cap"]
    return [
        row["claim_id"]
        for row in connection.execute(
            "SELECT c.claim_id FROM claims c LEFT JOIN harness_items i "
            "ON i.claim_id = c.claim_id AND i.run_id = ? "
            "WHERE c.status = 'waiting' AND (? IS NULL OR c.claim_id = ?) "
            "AND (i.state = 'to do' OR (? AND i.state IS NULL)) "
            "ORDER BY i.rowid IS NULL, i.rowid, c.claim_id",
            (run["run_id"], run["claim_id"], run["claim_id"], has_space),
        )
    ]


def eligible(run_id: str) -> list[str]:
    """List waiting claim IDs the run may still work."""
    with database() as connection:
        run = _run(connection, run_id)
        return _eligible(connection, run) if run["status"] == "active" else []


def _admit(connection: sqlite3.Connection, run_id: str, claim_id: str) -> None:
    run = _run(connection, run_id)
    if run["status"] != "active" or claim_id not in _eligible(connection, run):
        raise ValueError("Claim is outside the run or unavailable")
    connection.execute(
        "INSERT OR IGNORE INTO harness_items (run_id, claim_id) VALUES (?, ?)",
        (run_id, claim_id),
    )


def plan_claim(run_id: str, claim_id: str) -> None:
    """Add a waiting claim to the run's to-do list."""
    with database() as connection:
        connection.execute("BEGIN IMMEDIATE")
        _admit(connection, run_id, claim_id)


def begin_attempt(run_id: str, claim_id: str) -> str:
    """Reserve a claim and open an attempt."""
    attempt_id = uuid4().hex
    with database() as connection:
        connection.execute("BEGIN IMMEDIATE")
        _admit(connection, run_id, claim_id)
        connection.execute(
            "UPDATE claims SET status = 'in progress' WHERE claim_id = ?", (claim_id,)
        )
        connection.execute(
            "UPDATE harness_items SET state = 'in progress' "
            "WHERE run_id = ? AND claim_id = ?",
            (run_id, claim_id),
        )
        connection.execute(
            "INSERT INTO harness_attempts (attempt_id, run_id, claim_id) "
            "VALUES (?, ?, ?)",
            (attempt_id, run_id, claim_id),
        )
        _add_event(
            connection, claim_id, "Review started", "The agent began a claim attempt."
        )
    return attempt_id


def end_attempt(attempt_id: str, detail: str) -> str:
    """Complete an attempt using the authoritative claim state."""
    with database() as connection:
        connection.execute("BEGIN IMMEDIATE")
        row = connection.execute(
            "SELECT a.*, c.decision FROM harness_attempts a "
            "JOIN claims c USING (claim_id) "
            "WHERE attempt_id = ?",
            (attempt_id,),
        ).fetchone()
        if row is None:
            raise LookupError("Attempt not found")
        if row["outcome"] != "active":
            return str(row["outcome"])
        outcome = "done" if row["decision"] else _release(connection, row, detail)
        connection.execute(
            "UPDATE harness_attempts SET outcome = ?, detail = ? WHERE attempt_id = ?",
            (outcome, detail, attempt_id),
        )
        connection.execute(
            "UPDATE harness_items SET state = ? WHERE run_id = ? AND claim_id = ?",
            (
                "to do" if outcome == "retry" else outcome,
                row["run_id"],
                row["claim_id"],
            ),
        )
    return outcome


def _release(connection: sqlite3.Connection, row: sqlite3.Row, detail: str) -> str:
    claim_id = row["claim_id"]
    failures = connection.execute(
        "SELECT COUNT(*) FROM harness_attempts "
        "WHERE claim_id = ? AND outcome = 'retry'",
        (claim_id,),
    ).fetchone()[0]
    outcome = "left for a handler" if failures else "retry"
    connection.execute(
        "UPDATE claims SET status = ? WHERE claim_id = ?",
        ("waiting" if outcome == "retry" else outcome, claim_id),
    )
    step = "Review will be retried" if outcome == "retry" else "Left for a handler"
    _add_event(
        connection, claim_id, step, detail or "The attempt ended without a decision."
    )
    return outcome


def finish_run(run_id: str, summary: str) -> bool:
    """Finish a run and report whether it covered all eligible work."""
    with database() as connection:
        connection.execute("BEGIN IMMEDIATE")
        run = _run(connection, run_id)
        unfinished = connection.execute(
            "SELECT 1 FROM harness_items "
            "WHERE run_id = ? AND state IN ('to do', 'in progress')",
            (run_id,),
        ).fetchone()
        complete = not unfinished and not _eligible(connection, run)
        connection.execute(
            "UPDATE harness_runs SET status = ?, summary = ? WHERE run_id = ?",
            ("complete" if complete else "incomplete", summary, run_id),
        )
    return complete
