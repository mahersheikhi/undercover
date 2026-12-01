from collections.abc import Iterable

import pytest
from fastapi.testclient import TestClient
from langchain_core.callbacks import BaseCallbackHandler
from langchain_core.language_models.fake_chat_models import GenericFakeChatModel
from langchain_core.messages import AIMessage

from agent import main, queue
from backend import harness


class StubModel(GenericFakeChatModel):
    """A chat model that returns scripted tool calls instead of using a provider."""

    def bind_tools(self, tools, **kwargs):
        return self


class ClientContext:
    """Keep the fixture client open while the agent uses it as a context manager."""

    def __init__(self, client: TestClient):
        self.client = client

    def __enter__(self) -> TestClient:
        return self.client

    def __exit__(self, exc_type, exc_value, traceback) -> None:
        return None


class PromptRecorder(BaseCallbackHandler):
    """Capture the initial prompt from each fresh helper."""

    def __init__(self) -> None:
        self.initial_messages: list[str] = []

    def on_chat_model_start(self, serialized, messages, **kwargs) -> None:
        if len(messages[0]) == 2:
            self.initial_messages.append(messages[0][-1].text)


def _tool_call(name: str, args: dict[str, object], call_id: str) -> AIMessage:
    return AIMessage(
        content="",
        tool_calls=[{"name": name, "args": args, "id": call_id}],
    )


def _decision(outcome: str, payout: float) -> dict[str, object]:
    return {
        "decision": outcome,
        "payout": payout,
        "calculation": "Covered costs within the policy limit.",
        "explanation": (
            "The evidence supports this result under the policy. "
            "The calculation follows the applicable benefit limit."
        ),
        "policy_section": "Section 3: Trip Delay",
        "manual_sections": ["9"],
    }


def _fake_model(replies: Iterable[AIMessage]) -> StubModel:
    return StubModel(messages=iter(replies))


def _use_backend(monkeypatch, client: TestClient) -> None:
    monkeypatch.setattr(main, "backend", lambda: ClientContext(client))


def test_run_approves_and_pays_a_claim_under_the_limit(client: TestClient, monkeypatch):
    _use_backend(monkeypatch, client)
    replies = [
        _tool_call("claim_context", {}, "context"),
        _tool_call("find_sections", {"document": "manual", "query": "repeat"}, "find"),
        _tool_call("read_section", {"document": "manual", "section": "9"}, "read"),
        _tool_call("submit_decision", _decision("approve", 420.0), "decision"),
        _tool_call("pay_claim", {"amount": 420.0}, "payment"),
        AIMessage(content="Approved for $420.00 and simulated payment recorded."),
    ]

    result = main.run("CLM-1001", "thread-1", _fake_model(replies))

    assert "payment recorded" in result
    claim = client.get("/api/claims/CLM-1001").json()["claim"]
    assert claim["status"] == "decided"
    assert claim["decision"]["decision"] == "approve"
    assert claim["paid_amount"] == 420.0
    events = client.get("/api/claims/CLM-1001/events").json()
    assert [event["step"] for event in events] == [
        "Review started",
        "Instructions loaded",
        "Claim and policy read",
        "Reference search",
        "Claims manual 2026.2 · 9. Repeat claims",
        "Decision saved",
        "Simulated payment recorded",
        "Review completed",
    ]


def test_run_cannot_pay_an_over_limit_claim_before_sign_off(
    client: TestClient, monkeypatch
):
    _use_backend(monkeypatch, client)
    replies = [
        _tool_call("submit_decision", _decision("approve", 2400.0), "decision"),
        _tool_call("pay_claim", {"amount": 2400.0}, "payment"),
        AIMessage(content="Approved. Payment is waiting for handler sign-off."),
    ]

    main.run("CLM-1003", "thread-2", _fake_model(replies))

    claim = client.get("/api/claims/CLM-1003").json()["claim"]
    assert claim["status"] == "waiting for sign-off"
    assert claim["paid_amount"] is None
    assert client.get("/api/claims/CLM-1003/events").json()[-2]["step"] == (
        "Payment blocked"
    )


@pytest.mark.parametrize(
    ("outcome", "claim_id"), [("decline", "CLM-1004"), ("refer", "CLM-1005")]
)
def test_agent_handles_decline_and_refer_outcomes(
    client: TestClient, monkeypatch, outcome: str, claim_id: str
):
    _use_backend(monkeypatch, client)
    replies = [
        _tool_call("submit_decision", _decision(outcome, 0.0), outcome),
        AIMessage(content=f"{outcome.title()} under the policy wording."),
    ]

    main.run(claim_id, "thread-3", _fake_model(replies))
    claim = client.get(f"/api/claims/{claim_id}").json()["claim"]
    assert claim["status"] == "decided"
    assert claim["decision"]["decision"] == outcome
    assert claim["paid_amount"] is None


def test_model_name_can_be_configured(monkeypatch):
    monkeypatch.setenv("OPENROUTER_API_KEY", "test-key")
    monkeypatch.delenv("MODEL_NAME", raising=False)
    assert main.model().model_name == "deepseek/deepseek-v4.1-flash"
    assert main.model().reasoning_effort == "low"
    monkeypatch.setenv("MODEL_NAME", "openrouter/free")
    assert main.model().model_name == "openrouter/free"


def test_queue_model_plans_and_delegates_in_its_chosen_order(client, monkeypatch):
    monkeypatch.setattr(queue, "backend", lambda: ClientContext(client))
    run_id = harness.create_run("capped", 2, None)
    chosen = ["CLM-1025", "CLM-1001"]
    delegated = []

    def delegate(claim_id: str) -> str:
        delegated.append(claim_id)
        return f"{claim_id}: decline, $0.00."

    replies = [_tool_call("eligible_claims", {}, "eligible")]
    for claim_id in chosen:
        replies.extend(
            [
                _tool_call("plan_claim", {"claim_id": claim_id}, f"plan-{claim_id}"),
                _tool_call("work_claim", {"claim_id": claim_id}, f"work-{claim_id}"),
            ]
        )
    replies.append(AIMessage(content="Both reviews finished."))

    assert (
        queue.run_queue(run_id, delegate, _fake_model(replies))
        == "Both reviews finished."
    )
    assert delegated == chosen
    result = client.get(f"/api/runs/{run_id}").json()
    assert [item["claim_id"] for item in result["items"]] == chosen


@pytest.mark.parametrize(
    "case",
    [
        ("9", "refer", 0.0, "Third claim in twelve months requires review."),
        ("7", "approve", 70.0, "Wild-animal damage is accidental damage."),
        ("10", "approve", 35.0, "One traveler and one day at the meal allowance."),
    ],
)
def test_helper_records_manual_based_decisions(client, monkeypatch, case):
    section, outcome, payout, calculation = case
    _use_backend(monkeypatch, client)
    decision = _decision(outcome, payout)
    decision.update(manual_sections=[section], calculation=calculation)
    replies = [
        _tool_call("claim_context", {}, "context"),
        _tool_call(
            "read_section", {"document": "manual", "section": section}, "manual"
        ),
        _tool_call("read_section", {"document": "policy", "section": "3"}, "wording"),
        _tool_call("submit_decision", decision, "decision"),
        AIMessage(content="Review complete."),
    ]
    assert (
        main.run("CLM-1001", "manual-case", _fake_model(replies)) == "Review complete."
    )
    saved = client.get("/api/claims/CLM-1001").json()["claim"]["decision"]
    assert saved["manual_sections"] == [section]
    assert saved["manual_version"] == "2026.2"
    assert saved["payout"] == payout


def test_fresh_helper_messages_across_claims_and_retries(client, monkeypatch):
    _use_backend(monkeypatch, client)
    recorder = PromptRecorder()
    llm = StubModel(
        messages=iter(
            [
                AIMessage(content="Stopped before deciding."),
                _tool_call("submit_decision", _decision("decline", 0.0), "first"),
                AIMessage(content="First review finished."),
                _tool_call("submit_decision", _decision("decline", 0.0), "second"),
                AIMessage(content="Second review finished."),
            ]
        ),
        callbacks=[recorder],
    )
    assert main.run("CLM-1001", "same-thread", llm) == "First review finished."
    assert main.run("CLM-1002", "same-thread", llm) == "Second review finished."
    assert recorder.initial_messages == [
        "Review and decide claim CLM-1001.",
        "Review and decide claim CLM-1001.",
        "Review and decide claim CLM-1002.",
    ]
