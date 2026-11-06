import pytest
from fastapi import status
from fastapi.testclient import TestClient


def _decision(
    outcome: str,
    payout: float,
    calculation: str = "Eligible expenses less the deductible.",
) -> dict[str, object]:
    return {
        "decision": outcome,
        "payout": payout,
        "calculation": calculation,
        "explanation": (
            "The evidence supports this result under the policy. "
            "The payout follows the stated benefit limit."
        ),
        "policy_section": "Section 3: Trip Delay",
    }


def _start(client: TestClient, claim_id: str) -> None:
    response = client.post(f"/api/claims/{claim_id}/start")
    assert response.status_code == status.HTTP_200_OK


def test_approved_claim_under_limit_can_be_paid(client: TestClient):
    _start(client, "CLM-1001")
    decision = client.post(
        "/api/claims/CLM-1001/decision", json=_decision("approve", 420.0)
    )

    assert decision.status_code == status.HTTP_200_OK
    assert decision.json()["status"] == "decided"
    saved_decision = client.get("/api/claims/CLM-1001").json()["claim"]["decision"]
    assert saved_decision["calculation"] == "Eligible expenses less the deductible."
    assert saved_decision["policy_section"] == "Section 3: Trip Delay"
    assert len(saved_decision["explanation"].split(". ")) == 2
    payment = client.post("/api/claims/CLM-1001/pay", json={"amount": 420.0})

    assert payment.status_code == status.HTTP_200_OK
    assert payment.json() == {
        "claim_id": "CLM-1001",
        "paid_amount": 420.0,
        "paid": True,
    }
    assert client.get("/api/claims/CLM-1001").json()["claim"]["paid_amount"] == 420.0


def test_over_limit_payment_waits_for_handler_sign_off(client: TestClient):
    _start(client, "CLM-1003")
    decision = client.post(
        "/api/claims/CLM-1003/decision", json=_decision("approve", 2400.0)
    )

    assert decision.status_code == status.HTTP_200_OK
    assert decision.json()["status"] == "waiting for sign-off"
    blocked = client.post("/api/claims/CLM-1003/pay", json={"amount": 2400.0})
    assert blocked.status_code == status.HTTP_409_CONFLICT
    assert "signs off" in blocked.json()["detail"]

    sign_off = client.post(
        "/api/claims/CLM-1003/sign-off", json={"handler_id": "HND-01"}
    )
    assert sign_off.status_code == status.HTTP_200_OK
    assert sign_off.json()["status"] == "decided"

    wrong_amount = client.post("/api/claims/CLM-1003/pay", json={"amount": 2300.0})
    assert wrong_amount.status_code == status.HTTP_409_CONFLICT
    paid = client.post("/api/claims/CLM-1003/pay", json={"amount": 2400.0})
    assert paid.status_code == status.HTTP_200_OK


@pytest.mark.parametrize("outcome", ["decline", "refer"])
def test_declined_or_referred_claim_cannot_be_paid(client: TestClient, outcome: str):
    claim_id = "CLM-1004" if outcome == "decline" else "CLM-1005"
    _start(client, claim_id)
    decision = client.post(
        f"/api/claims/{claim_id}/decision", json=_decision(outcome, 0.0)
    )

    assert decision.status_code == status.HTTP_200_OK
    assert decision.json()["status"] == "decided"
    payment = client.post(f"/api/claims/{claim_id}/pay", json={"amount": 1.0})
    assert payment.status_code == status.HTTP_409_CONFLICT


def test_invalid_decision_and_payment_inputs_are_rejected(client: TestClient):
    _start(client, "CLM-1001")
    invalid = _decision("approve", 50.0)
    invalid["explanation"] = "Only one sentence."
    response = client.post("/api/claims/CLM-1001/decision", json=invalid)

    assert response.status_code == status.HTTP_422_UNPROCESSABLE_CONTENT
    assert client.post("/api/claims/CLM-1001/pay").status_code == (
        status.HTTP_422_UNPROCESSABLE_CONTENT
    )


def test_payout_cannot_exceed_amount_claimed(client: TestClient):
    _start(client, "CLM-1001")
    response = client.post(
        "/api/claims/CLM-1001/decision", json=_decision("approve", 500.0)
    )

    assert response.status_code == status.HTTP_409_CONFLICT


def test_only_known_handlers_can_sign_off(client: TestClient):
    _start(client, "CLM-1003")
    client.post("/api/claims/CLM-1003/decision", json=_decision("approve", 2400.0))
    response = client.post(
        "/api/claims/CLM-1003/sign-off", json={"handler_id": "HND-UNKNOWN"}
    )

    assert response.status_code == status.HTTP_409_CONFLICT
