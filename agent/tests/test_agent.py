from collections.abc import Iterable

import pytest
from fastapi.testclient import TestClient
from langchain_core.language_models.fake_chat_models import GenericFakeChatModel
from langchain_core.messages import AIMessage

from agent import main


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
    }


def _fake_model(replies: Iterable[AIMessage]) -> StubModel:
    return StubModel(messages=iter(replies))


def _use_backend(monkeypatch, client: TestClient) -> None:
    monkeypatch.setattr(main, "backend", lambda: ClientContext(client))


def test_run_approves_and_pays_a_claim_under_the_limit(client: TestClient, monkeypatch):
    _use_backend(monkeypatch, client)
    replies = [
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
        "Coverage assessment",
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
    assert main.model().model_name == "openai/gpt-6-luna"
    assert main.model().reasoning_effort == "low"
    monkeypatch.setenv("MODEL_NAME", "openrouter/free")
    assert main.model().model_name == "openrouter/free"
