"""Use a queue agent to choose, plan and delegate claim work."""

import json
from collections.abc import Callable

from langchain.agents import create_agent
from langchain_core.language_models import BaseChatModel

from agent.main import backend, model


def run_queue(
    run_id: str, delegate: Callable[[str], str], llm: BaseChatModel | None = None
) -> str:
    """Run a queue agent with concise tools scoped to one run."""
    path = f"/api/runs/{run_id}"
    with backend() as client:
        response = client.get("/api/agent/instructions")
        response.raise_for_status()
        instructions = response.json()["queue"]
        response = client.get(path)
        response.raise_for_status()
        cap = response.json()["cap"]

    def eligible_claims() -> str:
        """List claim IDs still available within the run's cap."""
        with backend() as client:
            response = client.get(f"{path}/eligible")
            response.raise_for_status()
            return json.dumps(response.json())

    def plan_claim(claim_id: str) -> str:
        """Add one eligible claim to the visible to-do list."""
        with backend() as client:
            response = client.put(f"{path}/items/{claim_id}")
        return "Added to the list." if response.is_success else "Claim unavailable."

    def work_claim(claim_id: str) -> str:
        """Delegate one eligible claim and return its outcome."""
        return delegate(claim_id)

    queue = create_agent(
        llm or model(),
        tools=[eligible_claims, plan_claim, work_claim],
        system_prompt=instructions,
    )
    scope = (
        "Work every eligible claim."
        if cap is None
        else f"Choose up to {cap} distinct claims. Only plan those claims."
    )
    result = queue.invoke(
        {
            "messages": [
                {
                    "role": "user",
                    "content": f"{scope} End with one sentence for handlers.",
                }
            ]
        },
        config={"recursion_limit": 240},
    )
    return result["messages"][-1].text
