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

from backend.schemas import HarnessDecision, PaymentRequest

load_dotenv()

BACKEND_URL = os.getenv("BACKEND_URL", "http://localhost:8000")
OPENROUTER_BASE_URL = "https://openrouter.ai/api/v1"
DEFAULT_MODEL = "deepseek/deepseek-v4.1-flash"


def backend() -> httpx.Client:
    """Return a client for the UnderCover backend."""
    return httpx.Client(base_url=BACKEND_URL, timeout=30)


def model() -> ChatOpenAI:
    """Return the configured OpenRouter model."""
    name = os.getenv("MODEL_NAME")
    return ChatOpenAI(
        model=name or DEFAULT_MODEL,
        base_url=OPENROUTER_BASE_URL,
        api_key=SecretStr(os.environ["OPENROUTER_API_KEY"]),
        reasoning_effort=None if name else "low",
        timeout=30,
        max_retries=1,
    )


def _progress(claim_id: str, attempt_id: str, step: str, detail: str) -> None:
    with backend() as client:
        response = client.post(
            f"/api/agent/claims/{claim_id}/attempts/{attempt_id}/events",
            json={"step": step, "detail": detail},
        )
    response.raise_for_status()


def _decision_tool(claim_id: str, attempt_id: str) -> StructuredTool:
    def submit_decision(**payload: object) -> str:
        with backend() as client:
            path = f"/api/agent/claims/{claim_id}/attempts/{attempt_id}"
            response = client.post(f"{path}/decision", json=payload)
        if response.is_error:
            detail = f"The backend rejected the decision: {response.json()['detail']}"
            _progress(claim_id, attempt_id, "Decision rejected", detail)
            return detail
        return json.dumps(response.json())

    return StructuredTool.from_function(
        submit_decision,
        name="submit_decision",
        description="Save an approve, decline or refer decision and its explanation.",
        args_schema=HarnessDecision,
    )


def _payment_tool(claim_id: str, attempt_id: str) -> StructuredTool:
    def pay_claim(amount: float) -> str:
        with backend() as client:
            path = f"/api/agent/claims/{claim_id}/attempts/{attempt_id}"
            response = client.post(f"{path}/pay", json={"amount": amount})
        if response.is_error:
            return f"Payment not recorded: {response.json()['detail']}"
        return json.dumps(response.json())

    return StructuredTool.from_function(
        pay_claim,
        name="pay_claim",
        description="Try to record a simulated payment for an approved claim.",
        args_schema=PaymentRequest,
    )


def _get(path: str, **params: str) -> str:
    with backend() as client:
        response = client.get(path, params=params)
        if response.is_error:
            return f"Request rejected: {response.json()['detail']}"
        return json.dumps(response.json(), ensure_ascii=False)


def _reference_tools(claim_id: str, attempt_id: str) -> list[StructuredTool]:
    def find_sections(document: Literal["policy", "manual"], query: str) -> str:
        """Find sections by keyword, or use an empty query for all headings."""
        result = _get(f"/api/references/{document}/search", query=query)
        _progress(
            claim_id,
            attempt_id,
            "Reference search",
            f"{document}: {query or 'All headings'}",
        )
        return result

    def read_section(document: Literal["policy", "manual"], section: str) -> str:
        """Read one numbered reference section and record it on this claim."""
        return _get(
            f"/api/agent/claims/{claim_id}/attempts/{attempt_id}/references/{document}/{section}"
        )

    def claim_context() -> str:
        """Read this claim's evidence, policy, plan and prior claim history."""
        context = _get(f"/api/agent/claims/{claim_id}")
        _progress(
            claim_id,
            attempt_id,
            "Claim and policy read",
            "The agent retrieved the claim records.",
        )
        return context

    return [
        StructuredTool.from_function(tool)
        for tool in (find_sections, read_section, claim_context)
    ]


def _run_claim(
    claim_id: str,
    thread_id: str,
    llm: BaseChatModel | None,
    attempt_id: str,
) -> str:
    with backend() as client:
        instruction_response = client.get("/api/agent/instructions")
        instruction_response.raise_for_status()
        instructions = instruction_response.json()["instructions"]
    _progress(
        claim_id,
        attempt_id,
        "Instructions loaded",
        "The agent loaded its current instructions from the backend.",
    )
    system_prompt = (
        f"{instructions}\n\n"
        "Read the claim context and relevant reference sections first. "
        "After reviewing the claim, call submit_decision exactly "
        "once with your outcome, payout calculation and explanation. If the "
        "outcome is approve, call pay_claim once with the approved payout. The "
        "backend may hold payment for handler sign-off; never say a payment was "
        "made unless the tool confirms it. Do not call pay_claim for decline or "
        "refer decisions."
    )
    tools = [_decision_tool(claim_id, attempt_id), _payment_tool(claim_id, attempt_id)]
    tools.extend(_reference_tools(claim_id, attempt_id))
    agent = create_agent(
        llm or model(),
        tools=tools,
        system_prompt=system_prompt,
    )
    result = agent.invoke(
        {
            "messages": [
                {
                    "role": "user",
                    "content": f"Review and decide claim {claim_id}.",
                }
            ]
        },
        config={"configurable": {"thread_id": thread_id}, "recursion_limit": 40},
    )
    final_message = result["messages"][-1]
    _progress(
        claim_id, attempt_id, "Review completed", "The agent finished its review."
    )
    return final_message.text


def run(claim_id: str, thread_id: str, llm: BaseChatModel | None = None) -> str:
    """Run the agent on one waiting claim."""
    with backend() as client:
        response = client.post(f"/api/agent/claims/{claim_id}/attempts")
        response.raise_for_status()
        run_id, attempt_id = (response.json()[key] for key in ("run_id", "attempt_id"))
    for _ in range(2):
        detail = ""
        result = ""
        try:
            result = _run_claim(claim_id, f"{thread_id}-{attempt_id}", llm, attempt_id)
        except Exception as error:
            detail = f"The claim attempt failed ({type(error).__name__})."
        with backend() as client:
            response = client.post(
                f"/api/runs/{run_id}/attempts/{attempt_id}/finish",
                json={"detail": detail},
            )
            response.raise_for_status()
            payload = response.json()
        if payload["outcome"] != "retry":
            return result if payload["outcome"] == "done" else payload["outcome"]
        attempt_id = payload["attempt_id"]
    raise RuntimeError("The claim exceeded its attempt limit")


def run_started_claim(claim_id: str, thread_id: str) -> str:
    """Run the agent on a claim already marked in progress."""
    return _run_claim(claim_id, thread_id, None, thread_id)
