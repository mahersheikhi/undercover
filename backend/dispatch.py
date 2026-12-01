"""Run claim helpers and reconcile authoritative outcomes."""

import json
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from functools import partial

from agent.queue import run_queue
from backend import harness, storage

AgentRunner = Callable[[str, str], str]
ATTEMPT_TIMEOUT = 180
SUMMARY_LIMIT = 180


def _review(runner: AgentRunner, claim_id: str, attempt_id: str) -> str:
    worker = ThreadPoolExecutor(max_workers=1)
    try:
        worker.submit(runner, claim_id, attempt_id).result(timeout=ATTEMPT_TIMEOUT)
    except TimeoutError:
        return "The claim attempt timed out."
    except Exception as error:
        return f"The claim attempt failed ({type(error).__name__})."
    finally:
        worker.shutdown(wait=False, cancel_futures=True)
    return ""


def work_claim(run_id: str, runner: AgentRunner, claim_id: str) -> str:
    """Work one claim, recording failures and returning a concise outcome."""
    try:
        attempt_id = harness.begin_attempt(run_id, claim_id)
    except ValueError as error:
        return str(error)
    detail = _review(runner, claim_id, attempt_id)
    outcome = harness.end_attempt(attempt_id, detail)
    if outcome != "done":
        return f"{claim_id}: {outcome}. {detail or 'No decision saved.'}"
    claim = _claim_record(claim_id)
    decision = claim["decision"]
    if (
        decision["decision"] == "approve"
        and claim["status"] == "decided"
        and claim["paid_amount"] is None
    ):
        try:
            storage.record_payment(claim_id, decision["payout"])
        except ValueError:
            # A handler may have recorded the payment in the meantime.
            if _claim_record(claim_id)["paid_amount"] is None:
                raise
    return f"{claim_id}: {decision['decision']}, ${decision['payout']:.2f}."


def _claim_record(claim_id: str) -> dict:
    with storage.database() as connection:
        row = dict(
            connection.execute(
                "SELECT decision, status, paid_amount FROM claims WHERE claim_id = ?",
                (claim_id,),
            ).fetchone()
        )
    row["decision"] = json.loads(row["decision"])
    return row


def dispatch(run_id: str, runner: AgentRunner, use_queue: bool) -> None:
    """Execute a run and check for work the agent missed."""
    delegate = partial(work_claim, run_id, runner)
    summary = ""
    try:
        if use_queue:
            reply = run_queue(run_id, delegate).strip()
            if "\n" not in reply and len(reply) <= SUMMARY_LIMIT:
                summary = reply
    except Exception as error:
        summary = f"Queue agent stopped ({type(error).__name__})."
    try:
        # Check again after each attempt since a failed claim can become eligible.
        eligible = harness.eligible(run_id)
        if eligible:
            summary = ""
        while eligible:
            delegate(eligible[0])
            eligible = harness.eligible(run_id)
    finally:
        run = harness.read_run(run_id)
        if run is not None:
            for attempt in run["attempts"]:
                if attempt["outcome"] == "active":
                    harness.end_attempt(attempt["attempt_id"], "The run stopped.")
            done = sum(item["state"] == "done" for item in run["items"])
            left = sum(item["state"] == "left for a handler" for item in run["items"])
            sign_off = sum(
                item["status"] == "waiting for sign-off" for item in run["items"]
            )
            counts = (
                f"{done} decided, {left} left for a handler, "
                f"{sign_off} awaiting sign-off."
            )
            harness.finish_run(run_id, f"{counts} {summary}".strip())
