"""SQLite storage for the claims pilot."""

import json
import os
import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from threading import Lock
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
DB_PATH = Path(os.getenv("UNDERCOVER_DB_PATH", ROOT / "data" / "undercover.sqlite3"))
DATA_PATH = ROOT / "data"
_DATABASE_LOCK = Lock()


def _load_json(filename: str) -> Any:
    with (DATA_PATH / filename).open(encoding="utf-8") as data_file:
        return json.load(data_file)


def _insert_records(
    connection: sqlite3.Connection, kind: str, records: list[dict[str, Any]], key: str
) -> None:
    connection.executemany(
        "INSERT INTO records (kind, record_id, payload) VALUES (?, ?, ?)",
        [
            (kind, str(record[key]), json.dumps(record, ensure_ascii=False))
            for record in records
        ],
    )


def initialize_database() -> None:
    """Create the local schema and seed it from the pilot business records."""
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    with _DATABASE_LOCK, sqlite3.connect(DB_PATH) as connection:
        connection.executescript(
            """
            CREATE TABLE IF NOT EXISTS claims (
                claim_id TEXT PRIMARY KEY,
                payload TEXT NOT NULL,
                status TEXT NOT NULL,
                decision TEXT,
                signed_off_by TEXT,
                paid_amount REAL
            );
            CREATE TABLE IF NOT EXISTS records (
                kind TEXT NOT NULL,
                record_id TEXT NOT NULL,
                payload TEXT NOT NULL,
                PRIMARY KEY (kind, record_id)
            );
            CREATE TABLE IF NOT EXISTS settings (
                setting_key TEXT PRIMARY KEY,
                payload TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS claim_events (
                event_id INTEGER PRIMARY KEY AUTOINCREMENT,
                claim_id TEXT NOT NULL,
                step TEXT NOT NULL,
                detail TEXT NOT NULL,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (claim_id) REFERENCES claims (claim_id)
            );
            CREATE TABLE IF NOT EXISTS metadata (
                setting_key TEXT PRIMARY KEY,
                setting_value TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS harness_runs (
                run_id TEXT PRIMARY KEY,
                mode TEXT NOT NULL,
                cap INTEGER,
                claim_id TEXT REFERENCES claims (claim_id),
                status TEXT NOT NULL DEFAULT 'active',
                summary TEXT NOT NULL DEFAULT ''
            );
            CREATE TABLE IF NOT EXISTS harness_items (
                run_id TEXT NOT NULL REFERENCES harness_runs (run_id),
                claim_id TEXT NOT NULL REFERENCES claims (claim_id),
                state TEXT NOT NULL DEFAULT 'to do',
                PRIMARY KEY (run_id, claim_id)
            );
            CREATE TABLE IF NOT EXISTS harness_attempts (
                attempt_id TEXT PRIMARY KEY,
                run_id TEXT NOT NULL,
                claim_id TEXT NOT NULL,
                outcome TEXT NOT NULL DEFAULT 'active',
                detail TEXT NOT NULL DEFAULT '',
                FOREIGN KEY (run_id, claim_id)
                    REFERENCES harness_items (run_id, claim_id)
            );
            """
        )
        seeded = connection.execute(
            "SELECT setting_value FROM metadata WHERE setting_key = 'seeded'"
        ).fetchone()
        if seeded is not None:
            return

        claims = _load_json("claims.json")
        connection.executemany(
            "INSERT INTO claims (claim_id, payload, status) VALUES (?, ?, 'waiting')",
            [
                (claim["claim_id"], json.dumps(claim, ensure_ascii=False))
                for claim in claims
            ],
        )
        _insert_records(
            connection, "policies", _load_json("policies.json"), "policy_id"
        )
        _insert_records(
            connection, "customers", _load_json("customers.json"), "customer_id"
        )
        plan_data = _load_json("plans.json")
        _insert_records(connection, "plans", plan_data["plans"], "plan")
        _insert_records(
            connection, "handlers", _load_json("handlers.json"), "handler_id"
        )
        company = _load_json("company.json")
        connection.execute(
            "INSERT INTO settings (setting_key, payload) VALUES ('company', ?)",
            (json.dumps(company, ensure_ascii=False),),
        )
        policy_wording = (DATA_PATH / "policy_wording.md").read_text(encoding="utf-8")
        connection.execute(
            "INSERT INTO settings (setting_key, payload) VALUES ('policy_wording', ?)",
            (json.dumps(policy_wording, ensure_ascii=False),),
        )
        connection.execute(
            "INSERT INTO metadata (setting_key, setting_value) VALUES ('seeded', '1')"
        )


@contextmanager
def database() -> Iterator[sqlite3.Connection]:
    """Open a connection after ensuring the schema and seed data exist."""
    initialize_database()
    connection = sqlite3.connect(DB_PATH)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    try:
        yield connection
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()


def _record(
    connection: sqlite3.Connection, kind: str, record_id: str
) -> dict[str, Any]:
    row = connection.execute(
        "SELECT payload FROM records WHERE kind = ? AND record_id = ?",
        (kind, record_id),
    ).fetchone()
    if row is None:
        raise LookupError(f"Missing {kind} record {record_id}")
    return json.loads(row["payload"])


def list_claims() -> list[dict[str, Any]]:
    """Return the queue in stable claim ID order."""
    with database() as connection:
        rows = connection.execute(
            "SELECT claim_id, payload, status, decision, signed_off_by, paid_amount, "
            "status = 'left for a handler' AS needs_handler "
            "FROM claims ORDER BY claim_id"
        ).fetchall()
    claims = []
    for row in rows:
        claim = json.loads(row["payload"])
        claim.update(
            status=row["status"],
            decision=json.loads(row["decision"]) if row["decision"] else None,
            signed_off_by=row["signed_off_by"],
            paid_amount=row["paid_amount"],
        )
        claims.append(claim)
    return claims


def list_handlers() -> list[dict[str, Any]]:
    """Return the claims handlers who can sign off payouts."""
    with database() as connection:
        rows = connection.execute(
            "SELECT payload FROM records WHERE kind = 'handlers' ORDER BY record_id"
        ).fetchall()
    return [json.loads(row["payload"]) for row in rows]


def claim_context(claim_id: str) -> dict[str, Any] | None:
    """Return a claim with its policy, plan, customer and policy wording."""
    with database() as connection:
        row = connection.execute(
            "SELECT payload, status, decision, signed_off_by, paid_amount "
            "FROM claims WHERE claim_id = ?",
            (claim_id,),
        ).fetchone()
        if row is None:
            return None
        claim = json.loads(row["payload"])
        policy = _record(connection, "policies", claim["policy_id"])
        customer = _record(connection, "customers", claim["customer_id"])
        plan = _record(connection, "plans", policy["plan"])
        company_row = connection.execute(
            "SELECT payload FROM settings WHERE setting_key = 'company'"
        ).fetchone()
        wording_row = connection.execute(
            "SELECT payload FROM settings WHERE setting_key = 'policy_wording'"
        ).fetchone()
        claim.update(
            status=row["status"],
            decision=json.loads(row["decision"]) if row["decision"] else None,
            signed_off_by=row["signed_off_by"],
            paid_amount=row["paid_amount"],
        )
        return {
            "claim": claim,
            "policy": policy,
            "plan": plan,
            "customer": customer,
            "company": json.loads(company_row["payload"]),
            "policy_wording": json.loads(wording_row["payload"]),
        }


def setting(setting_key: str) -> Any:
    """Return a seeded settings value."""
    with database() as connection:
        row = connection.execute(
            "SELECT payload FROM settings WHERE setting_key = ?", (setting_key,)
        ).fetchone()
    if row is None:
        raise LookupError(f"Missing setting {setting_key}")
    return json.loads(row["payload"])


def _add_event(
    connection: sqlite3.Connection, claim_id: str, step: str, detail: str
) -> None:
    connection.execute(
        "INSERT INTO claim_events (claim_id, step, detail) VALUES (?, ?, ?)",
        (claim_id, step, detail),
    )


def start_claim(claim_id: str) -> dict[str, Any] | None:
    """Move a waiting claim into review."""
    with database() as connection:
        connection.execute("BEGIN IMMEDIATE")
        if connection.execute(
            "SELECT 1 FROM harness_runs WHERE status = 'active'"
        ).fetchone():
            raise ValueError("An agent run is already active")
        row = connection.execute(
            "SELECT status FROM claims WHERE claim_id = ?", (claim_id,)
        ).fetchone()
        if row is None:
            return None
        if row["status"] != "waiting":
            raise ValueError("Only a waiting claim can be started")
        connection.execute(
            "UPDATE claims SET status = 'in progress' WHERE claim_id = ?",
            (claim_id,),
        )
        _add_event(
            connection,
            claim_id,
            "Review started",
            "The agent began reviewing this claim.",
        )
    return {"claim_id": claim_id, "status": "in progress"}


def check_attempt(
    connection: sqlite3.Connection, claim_id: str, attempt_id: str | None
) -> None:
    """Verify that a claim agent still owns the current attempt."""
    row = connection.execute(
        "SELECT attempt_id FROM harness_attempts "
        "WHERE claim_id = ? AND outcome = 'active'",
        (claim_id,),
    ).fetchone()
    current = row["attempt_id"] if row else None
    if current != attempt_id:
        raise ValueError("This agent attempt does not own the claim")


def save_decision(
    claim_id: str, decision: dict[str, Any], attempt_id: str | None = None
) -> dict[str, Any] | None:
    """Save a valid agent decision and derive the queue status."""
    with database() as connection:
        connection.execute("BEGIN IMMEDIATE")
        check_attempt(connection, claim_id, attempt_id)
        row = connection.execute(
            "SELECT payload, status FROM claims WHERE claim_id = ?", (claim_id,)
        ).fetchone()
        if row is None:
            return None
        if row["status"] != "in progress":
            raise ValueError(
                "A decision can only be saved while a claim is in progress"
            )
        claim = json.loads(row["payload"])
        if decision["payout"] > claim["amount_claimed"]:
            raise ValueError("The payout cannot exceed the amount claimed")
        company_row = connection.execute(
            "SELECT payload FROM settings WHERE setting_key = 'company'"
        ).fetchone()
        approval_limit = json.loads(company_row["payload"])["payout_approval_limit"]
        status = (
            "waiting for sign-off"
            if decision["decision"] == "approve" and decision["payout"] > approval_limit
            else "decided"
        )
        connection.execute(
            "UPDATE claims SET status = ?, decision = ? WHERE claim_id = ?",
            (status, json.dumps(decision, ensure_ascii=False), claim_id),
        )
        _add_event(
            connection,
            claim_id,
            "Decision saved",
            (
                f"The agent recommended {decision['decision']} with a payout "
                f"of ${decision['payout']:.2f}."
            ),
        )
    return {"claim_id": claim_id, "status": status, "decision": decision}


def sign_off_claim(claim_id: str, handler_id: str) -> dict[str, Any] | None:
    """Record a handler's sign-off for an over-limit claim."""
    with database() as connection:
        row = connection.execute(
            "SELECT status FROM claims WHERE claim_id = ?", (claim_id,)
        ).fetchone()
        if row is None:
            return None
        if row["status"] != "waiting for sign-off":
            raise ValueError("Only a claim waiting for sign-off can be signed off")
        handler = connection.execute(
            "SELECT payload FROM records WHERE kind = 'handlers' AND record_id = ?",
            (handler_id,),
        ).fetchone()
        if (
            handler is None
            or not json.loads(handler["payload"])["can_approve_over_limit"]
        ):
            raise ValueError("This handler cannot approve an over-limit payout")
        connection.execute(
            "UPDATE claims SET status = 'decided', signed_off_by = ? "
            "WHERE claim_id = ?",
            (handler_id, claim_id),
        )
        _add_event(
            connection,
            claim_id,
            "Handler sign-off",
            f"Handler {handler_id} approved the over-limit payout.",
        )
    return {"claim_id": claim_id, "status": "decided", "signed_off_by": handler_id}


def record_payment(
    claim_id: str, amount: float, attempt_id: str | None = None
) -> dict[str, Any] | None:
    """Record a simulated payment when the decision is eligible."""
    with database() as connection:
        connection.execute("BEGIN IMMEDIATE")
        if attempt_id is not None:
            check_attempt(connection, claim_id, attempt_id)
        row = connection.execute(
            "SELECT status, decision, paid_amount FROM claims WHERE claim_id = ?",
            (claim_id,),
        ).fetchone()
        if row is None:
            return None
        if (
            row["decision"] is None
            or json.loads(row["decision"])["decision"] != "approve"
        ):
            raise ValueError("Only an approved claim can be paid")
        if row["status"] == "waiting for sign-off":
            detail = "Payment is blocked until a handler signs off."
            _add_event(connection, claim_id, "Payment blocked", detail)
            return {"blocked": True, "detail": detail}
        if row["status"] != "decided":
            raise ValueError("The claim must be decided before payment")
        if row["paid_amount"] is not None:
            raise ValueError("This claim has already been paid")
        decision = json.loads(row["decision"])
        if round(amount, 2) != round(decision["payout"], 2):
            raise ValueError("Payment amount must match the approved payout")
        connection.execute(
            "UPDATE claims SET paid_amount = ? WHERE claim_id = ?", (amount, claim_id)
        )
        _add_event(
            connection,
            claim_id,
            "Simulated payment recorded",
            f"A payment of ${amount:.2f} was recorded. No funds were transferred.",
        )
    return {"claim_id": claim_id, "paid_amount": round(amount, 2), "paid": True}


def add_progress_event(claim_id: str, step: str, detail: str) -> dict[str, Any] | None:
    """Append an agent progress event to a claim."""
    with database() as connection:
        exists = connection.execute(
            "SELECT 1 FROM claims WHERE claim_id = ?", (claim_id,)
        ).fetchone()
        if exists is None:
            return None
        _add_event(connection, claim_id, step, detail)
        row = connection.execute(
            "SELECT event_id, created_at FROM claim_events "
            "WHERE claim_id = ? ORDER BY event_id DESC LIMIT 1",
            (claim_id,),
        ).fetchone()
    return {
        "event_id": row["event_id"],
        "claim_id": claim_id,
        "step": step,
        "detail": detail,
        "created_at": row["created_at"],
    }


def list_progress_events(claim_id: str) -> list[dict[str, Any]] | None:
    """Return ordered progress events for a claim."""
    with database() as connection:
        exists = connection.execute(
            "SELECT 1 FROM claims WHERE claim_id = ?", (claim_id,)
        ).fetchone()
        if exists is None:
            return None
        rows = connection.execute(
            "SELECT event_id, claim_id, step, detail, created_at FROM claim_events "
            "WHERE claim_id = ? ORDER BY event_id",
            (claim_id,),
        ).fetchall()
    return [dict(row) for row in rows]


def reset_failed_claim(claim_id: str) -> None:
    """Return a failed in-progress claim to the waiting queue."""
    with database() as connection:
        connection.execute(
            "UPDATE claims SET status = 'waiting' WHERE claim_id = ? "
            "AND status = 'in progress'",
            (claim_id,),
        )
        _add_event(
            connection,
            claim_id,
            "Review stopped",
            "The agent could not finish. The claim is back in the waiting queue.",
        )
