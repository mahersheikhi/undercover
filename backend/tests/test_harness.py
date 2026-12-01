from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from backend import dispatch as worker
from backend import harness, references, storage
from backend.main import app, get_agent_runner

DECISION = {
    "decision": "approve",
    "payout": 10.0,
    "calculation": "Eligible expense.",
    "explanation": "The evidence confirms the expense. The policy covers it.",
    "policy_section": "3",
    "manual_sections": ["9"],
}


@pytest.mark.parametrize(
    ("path", "body", "count"), [("capped", {"cap": 5}, 5), ("all", {}, 25)]
)
def test_queue_respects_cap_and_recovers(
    client: TestClient, monkeypatch, path, body, count
):
    seen = []

    def runner(claim_id, attempt_id):
        seen.append(claim_id)
        if claim_id == "CLM-1025":
            raise RuntimeError("offline")
        if claim_id == "CLM-1001" and seen.count(claim_id) == 1:
            return ""
        storage.save_decision(claim_id, DECISION, attempt_id)
        return "done"

    def queue(run_id, delegate):
        assert client.get(f"/api/runs/{run_id}/eligible").json()[-1] == "CLM-1025"
        assert (
            client.put(f"/api/runs/{run_id}/items/CLM-1025").json()["state"] == "to do"
        )
        assert client.get(f"/api/runs/{run_id}").json()["items"][0]["state"] == "to do"
        assert client.post("/api/runs/all").status_code == 409
        delegate("CLM-1025")
        return "Finished early."

    monkeypatch.setattr(worker, "run_queue", queue)
    app.dependency_overrides[get_agent_runner] = lambda: runner
    response = client.post(f"/api/runs/{path}", json=body)
    assert response.status_code == 202
    result = client.get("/api/runs/current").json()
    assert result["status"] == "complete"
    assert len(result["items"]) == count
    assert seen[0] == "CLM-1025"
    assert seen.count("CLM-1025") == seen.count("CLM-1001") == 2
    assert result["items"][0]["state"] == "left for a handler"
    assert result["items"][1]["state"] == "done"
    assert (
        sum(c["status"] == "waiting" for c in client.get("/api/claims").json())
        == 25 - count
    )
    assert "1 left for a handler" in result["summary"]


def test_attempt_ownership_and_duplicate_writes(client: TestClient):
    claim_id = "CLM-1001"
    run_id = harness.create_run("capped", 1, None)
    first = harness.begin_attempt(run_id, claim_id)
    assert harness.end_attempt(first, "timeout") == "retry"
    assert harness.eligible(run_id) == [claim_id]
    attempt = harness.begin_attempt(run_id, claim_id)
    path = f"/api/agent/claims/{claim_id}/attempts"
    assert client.post(f"{path}/{first}/decision", json=DECISION).status_code == 409
    assert client.post(f"{path}/{attempt}/decision", json=DECISION).status_code == 200
    assert client.post(f"{path}/{attempt}/decision", json=DECISION).status_code == 409
    payment = {"amount": 10.0}
    assert client.post(f"{path}/{first}/pay", json=payment).status_code == 409
    assert client.post(f"{path}/{attempt}/pay", json=payment).status_code == 200
    assert client.post(f"{path}/{attempt}/pay", json=payment).status_code == 409
    assert harness.end_attempt(attempt, "connection lost") == "done"
    assert harness.finish_run(run_id, "Done")
    assert (
        len(
            [
                e
                for e in storage.list_progress_events(claim_id) or []
                if e["step"] == "Decision saved"
            ]
        )
        == 1
    )


def test_reference_tools_return_sections_and_log_actual_reads(client: TestClient):
    claim_id = "CLM-1001"
    run_id = harness.create_run("named", 1, claim_id)
    attempt = harness.begin_attempt(run_id, claim_id)
    path = f"/api/agent/claims/{claim_id}"
    context = client.get(path).json()
    assert "policy_wording" not in context
    assert "previous_claims" in context["customer"]
    search = client.get(
        "/api/references/manual/search", params={"query": "wild animals"}
    )
    assert any(item["section"] == "7" and "text" not in item for item in search.json())
    assert client.get("/api/references/unknown").status_code == 422
    read = f"{path}/attempts/{attempt}/references"
    assert client.get(f"{read}/manual/999").status_code == 404
    section = client.get(f"{read}/manual/7").json()
    assert "Wild animals" in section["text"]
    events = client.get(f"/api/claims/{claim_id}/events").json()
    assert len(events) == 2
    assert events[-1]["detail"] == section["text"]
    decision = client.post(f"{path}/attempts/{attempt}/decision", json=DECISION)
    assert decision.json()["decision"]["manual_version"] == "2026.2"


def test_run_errors_are_reported_by_the_api(client: TestClient):
    for cap in (0, -1, 1.5, True):
        assert client.post("/api/runs/capped", json={"cap": cap}).status_code == 422
    assert client.get("/api/runs/unknown").status_code == 404
    assert client.post("/api/claims/unknown/run").status_code == 404
    assert client.get("/api/runs/current").json() is None


def test_existing_pilot_records_survive_harness_schema_creation(client: TestClient):
    claim_id = "CLM-1001"
    assert client.post(f"/api/claims/{claim_id}/start").is_success
    legacy = {key: value for key, value in DECISION.items() if key != "manual_sections"}
    assert client.post(f"/api/claims/{claim_id}/decision", json=legacy).is_success
    assert client.post(f"/api/claims/{claim_id}/pay", json={"amount": 10.0}).is_success
    with storage.database() as connection:
        connection.executescript(
            "DROP TABLE harness_attempts; DROP TABLE harness_items; "
            "DROP TABLE harness_runs;"
        )
    assert client.get("/api/runs/current").json() is None
    claim = client.get(f"/api/claims/{claim_id}").json()["claim"]
    assert claim["decision"] == legacy
    assert claim["paid_amount"] == 10.0
    assert len(client.get("/api/claims").json()) == 25


def test_finish_does_not_report_success_with_unworked_claims(client: TestClient):
    run_id = harness.create_run("capped", 1, None)
    harness.plan_claim(run_id, "CLM-1001")
    assert not harness.finish_run(run_id, "Stopped.")
    storage.initialize_database()
    run = client.get("/api/runs/current").json()
    assert run["status"] == "incomplete"
    assert run["items"][0]["state"] == "to do"
    assert client.get("/api/claims/CLM-1001").json()["claim"]["status"] == "waiting"


def test_harness_reads_only_the_named_business_files(client: TestClient, monkeypatch):
    original_open = Path.open
    reads = set()

    def record_read(path, *args, **kwargs):
        if path.is_relative_to(storage.DATA_PATH):
            reads.add(path.relative_to(storage.DATA_PATH).as_posix())
        return original_open(path, *args, **kwargs)

    monkeypatch.setattr(Path, "open", record_read)
    references.sections.cache_clear()
    assert client.get("/api/claims").is_success
    assert client.get("/api/references/policy").is_success
    assert client.get("/api/references/manual").is_success
    assert reads == {
        "claims.json",
        "policies.json",
        "customers.json",
        "plans.json",
        "handlers.json",
        "company.json",
        "policy_wording.md",
        "claims_manual.md",
    }
