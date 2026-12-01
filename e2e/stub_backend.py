"""FastAPI app for Playwright's deterministic, model-free workflow test."""

from pathlib import Path
from tempfile import TemporaryDirectory

from backend import dispatch, harness, storage
from backend.main import app, get_agent_runner, read_section

_DATABASE_DIRECTORY = TemporaryDirectory(prefix="undercover-e2e-")
storage.DB_PATH = Path(_DATABASE_DIRECTORY.name) / "undercover.sqlite3"


def run_stubbed_agent(claim_id: str, thread_id: str) -> str:
    """Complete one fixed over-limit claim workflow without an LLM call."""
    storage.add_progress_event(
        claim_id, "Instructions loaded", "Pilot instructions read from the API."
    )
    storage.add_progress_event(
        claim_id, "Claim and policy read", "Claim context loaded from the API."
    )
    storage.add_progress_event(
        claim_id, "Coverage assessment", "The stub evaluated the policy wording."
    )
    decision = {
        "decision": "approve",
        "payout": 2400.0,
        "calculation": "$2,400.00 eligible medical expenses within the plan limit.",
        "explanation": (
            "The treatment followed a sudden injury during the covered trip. "
            "The eligible amount is within the plan's medical maximum."
        ),
        "policy_section": "Section 7: Emergency Medical",
    }
    if claim_id == "CLM-1002":
        raise RuntimeError("Simulated provider error")
    if claim_id == "CLM-1001":
        run = harness.read_run(None)
        if sum(item["claim_id"] == claim_id for item in run["attempts"]) == 1:
            raise TimeoutError("Simulated timeout")
    read_section(claim_id, thread_id, "manual", "9")
    if claim_id != "CLM-1003":
        decision.update(decision="decline", payout=0.0)
    storage.save_decision(claim_id, decision, thread_id)
    if claim_id == "CLM-1003":
        storage.record_payment(claim_id, 2400.0, thread_id)
    storage.add_progress_event(
        claim_id, "Review completed", f"Stub thread {thread_id} completed the review."
    )
    return "Stub review complete."


app.dependency_overrides[get_agent_runner] = lambda: run_stubbed_agent


def run_stubbed_queue(run_id, delegate):
    """Choose claims for the capped browser run."""
    for claim_id in ("CLM-1002", "CLM-1001", "CLM-1004"):
        harness.plan_claim(run_id, claim_id)
        delegate(claim_id)
    return ""


dispatch.run_queue = run_stubbed_queue
