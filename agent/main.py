"""The UnderCover Agent."""

import json
import os
from typing import Literal

import httpx
from dotenv import load_dotenv
from langchain.agents import create_agent
from langchain_core.language_models import BaseChatModel
from langchain_core.tools import StructuredTool
from langchain_openai import ChatOpenAI
from pydantic import SecretStr

from backend.schemas import ClaimDecision, PaymentRequest

load_dotenv(override=True)

BACKEND_URL = os.getenv("BACKEND_URL", "http://localhost:8000")
OPENROUTER_BASE_URL = "https://openrouter.ai/api/v1"
DEFAULT_MODEL = "openai/gpt-6-luna"


def backend() -> httpx.Client:
    """Return a client for the UnderCover backend."""
    return httpx.Client(base_url=BACKEND_URL, timeout=30)


def model() -> ChatOpenAI:
    """Return the model named in MODEL_NAME, or GPT-6 Luna by default."""
    name = os.getenv("MODEL_NAME")
    return ChatOpenAI(
        model=name or DEFAULT_MODEL,
        base_url=OPENROUTER_BASE_URL,
        api_key=SecretStr(os.environ["OPENROUTER_API_KEY"]),
        reasoning_effort=None if name else "low",
    )


def _progress(claim_id: str, step: str, detail: str) -> None:
    with backend() as client:
        response = client.post(
            f"/api/claims/{claim_id}/events", json={"step": step, "detail": detail}
        )
    response.raise_for_status()


def _decision_tool(claim_id: str) -> StructuredTool:
    def submit_decision(
        decision: Literal["approve", "decline", "refer"],
        payout: float,
        calculation: str,
        explanation: str,
        policy_section: str,
    ) -> str:
        payload = {
            "decision": decision,
            "payout": payout,
            "calculation": calculation,
            "explanation": explanation,
            "policy_section": policy_section,
        }
        with backend() as client:
            response = client.post(f"/api/claims/{claim_id}/decision", json=payload)
        if response.is_error:
            return f"The backend rejected the decision: {response.json()['detail']}"
        return json.dumps(response.json())

    return StructuredTool.from_function(
        submit_decision,
        name="submit_decision",
        description="Save an approve, decline or refer decision and its explanation.",
        args_schema=ClaimDecision,
    )


def _payment_tool(claim_id: str) -> StructuredTool:
    def pay_claim(amount: float) -> str:
        with backend() as client:
            response = client.post(
                f"/api/claims/{claim_id}/pay", json={"amount": amount}
            )
        if response.is_error:
            return f"Payment not recorded: {response.json()['detail']}"
        return json.dumps(response.json())

    return StructuredTool.from_function(
        pay_claim,
        name="pay_claim",
        description="Try to record a simulated payment for an approved claim.",
        args_schema=PaymentRequest,
    )


def _run_claim(
    claim_id: str,
    thread_id: str,
    llm: BaseChatModel | None,
    start_claim: bool,
) -> str:
    with backend() as client:
        if start_claim:
            response = client.post(f"/api/claims/{claim_id}/start")
            response.raise_for_status()
        instruction_response = client.get("/api/agent/instructions")
        instruction_response.raise_for_status()
        instructions = instruction_response.json()["instructions"]
        context_response = client.get(f"/api/claims/{claim_id}")
        context_response.raise_for_status()
        context = context_response.json()

    customer = context["customer"]
    context["customer"] = {
        "customer_id": customer["customer_id"],
        "name": customer["name"],
        "previous_claims": customer["previous_claims"],
    }
    _progress(
        claim_id,
        "Instructions loaded",
        "The agent loaded its current instructions from the backend.",
    )
    _progress(
        claim_id,
        "Claim and policy read",
        "The agent read the claim, policy, plan and customer claim history.",
    )
    _progress(
        claim_id,
        "Coverage assessment",
        "The agent is comparing the evidence with the policy wording.",
    )
    system_prompt = (
        f"{instructions}\n\nAfter reviewing the claim, call submit_decision exactly "
        "once with your outcome, payout calculation and explanation. If the "
        "outcome is approve, call pay_claim once with the approved payout. The "
        "backend may hold payment for handler sign-off; never say a payment was "
        "made unless the tool confirms it. Do not call pay_claim for decline or "
        "refer decisions."
    )
    agent = create_agent(
        llm or model(),
        tools=[_decision_tool(claim_id), _payment_tool(claim_id)],
        system_prompt=system_prompt,
    )
    result = agent.invoke(
        {
            "messages": [
                {
                    "role": "user",
                    "content": (
                        "Review this claim using the supplied records and decide it.\n"
                    )
                    + json.dumps(context, ensure_ascii=False),
                }
            ]
        },
        config={"configurable": {"thread_id": thread_id}},
    )
    final_message = result["messages"][-1]
    _progress(claim_id, "Review completed", "The agent finished its review.")
    return final_message.text


def run(claim_id: str, thread_id: str, llm: BaseChatModel | None = None) -> str:
    """Run the agent on one waiting claim."""
    return _run_claim(claim_id, thread_id, llm, start_claim=True)


def run_started_claim(
    claim_id: str, thread_id: str, llm: BaseChatModel | None = None
) -> str:
    """Run the agent on a claim already marked in progress."""
    return _run_claim(claim_id, thread_id, llm, start_claim=False)
