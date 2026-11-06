import json

from fastapi import status
from fastapi.testclient import TestClient

from backend.main import app
from backend.storage import DATA_PATH


def test_queue_contains_only_seed_claims(client: TestClient):
    queue = client.get("/api/claims")

    with (DATA_PATH / "claims.json").open(encoding="utf-8") as source_file:
        source_claims = json.load(source_file)

    assert queue.status_code == status.HTTP_200_OK
    assert len(queue.json()) == 25
    assert {claim["claim_id"] for claim in queue.json()} == {
        claim["claim_id"] for claim in source_claims
    }
    assert {claim["status"] for claim in queue.json()} == {"waiting"}


def test_handlers_are_available_for_sign_off(client: TestClient):
    response = client.get("/api/handlers")

    assert response.status_code == status.HTTP_200_OK
    assert len(response.json()) == 3
    assert all(handler["can_approve_over_limit"] for handler in response.json())


def test_claim_has_customer_policy_plan_and_wording(client: TestClient):
    response = client.get("/api/claims/CLM-1001")
    context = response.json()

    assert response.status_code == status.HTTP_200_OK
    assert context["claim"]["story"]
    assert context["claim"]["items"]
    assert context["claim"]["documents"]
    assert context["customer"]["previous_claims"] is not None
    assert context["policy"]["policy_id"] == "POL-2001"
    assert context["plan"]["plan"] == "premium"
    assert "## 3. Trip Delay" in context["policy_wording"]
    assert context["claim"]["status"] == "waiting"


def test_unknown_claim_returns_not_found(client: TestClient):
    response = client.get("/api/claims/not-a-claim")

    assert response.status_code == status.HTTP_404_NOT_FOUND


def test_agent_instructions_are_read_only(client: TestClient):
    response = client.get("/api/agent/instructions")
    openapi = app.openapi()

    assert response.status_code == status.HTTP_200_OK
    assert "policy wording" in response.json()["instructions"]
    assert set(openapi["paths"]["/api/agent/instructions"]) == {"get"}


def test_api_operations_have_ids_docstrings_and_no_optional_inputs():
    openapi = app.openapi()

    for path, methods in openapi["paths"].items():
        if not path.startswith("/api/"):
            continue
        for operation in methods.values():
            assert operation["operationId"]
            assert operation["description"]
            assert "\n" not in operation["description"]
            assert not any(
                parameter["in"] == "query" and not parameter["required"]
                for parameter in operation.get("parameters", [])
            )
            request_body = operation.get("requestBody")
            if request_body:
                assert request_body["required"] is True
                schema = request_body["content"]["application/json"]["schema"]
                if "$ref" in schema:
                    name = schema["$ref"].rsplit("/", maxsplit=1)[-1]
                    schema = openapi["components"]["schemas"][name]
                assert set(schema["required"]) == set(schema["properties"])
