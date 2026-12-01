"""Request schemas for claim workflow operations."""

import re
from typing import Literal, Self

from pydantic import BaseModel, ConfigDict, Field, model_validator


class ClaimDecision(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    decision: Literal["approve", "decline", "refer"]
    payout: float = Field(ge=0, allow_inf_nan=False)
    calculation: str = Field(min_length=1)
    explanation: str = Field(min_length=1)
    policy_section: str = Field(min_length=1)

    @model_validator(mode="after")
    def validate_decision(self) -> Self:
        sentences = re.split(r"(?<=[.!?])\s+", self.explanation.strip())
        if len(sentences) not in {2, 3}:
            raise ValueError("The explanation must have two or three sentences")
        if self.decision == "approve" and self.payout == 0:
            raise ValueError("An approved claim must have a positive payout")
        if self.decision != "approve" and self.payout != 0:
            raise ValueError("Declined and referred claims must have a zero payout")
        return self


class HandlerSignOff(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    handler_id: str = Field(min_length=1)


class PaymentRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    amount: float = Field(gt=0, allow_inf_nan=False)


class ProgressEvent(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    step: str = Field(min_length=1)
    detail: str = Field(min_length=1)


class CappedRun(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    cap: int = Field(gt=0, le=2**63 - 1)


class HarnessDecision(ClaimDecision):
    manual_sections: list[str]


class AttemptResult(BaseModel):
    detail: str
