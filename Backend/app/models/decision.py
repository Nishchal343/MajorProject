"""
Pydantic models for Judge Decision System (Phase 13).

Decisions represent a judge's ruling on a case:
    - approved     → case is cleared for transfer
    - rejected     → case is denied
    - needs_review → judge requests additional information/documents

The AI engine provides advisory risk scores, but only
the judge can issue binding decisions.
"""

from enum import Enum
from typing import Optional
from pydantic import BaseModel, Field


# ── Decision Verdict Enum ─────────────────────────────────────
class Verdict(str, Enum):
    """Possible judge verdicts."""
    APPROVED = "approved"
    REJECTED = "rejected"
    NEEDS_REVIEW = "needs_review"


# ── Request Schemas ───────────────────────────────────────────
class DecisionCreate(BaseModel):
    """Payload for a judge to issue a decision on a case."""
    case_id: int = Field(..., description="Case to decide on")
    verdict: Verdict = Field(..., description="Judge's verdict")
    reasoning: str = Field(
        ..., min_length=10, max_length=5000,
        description="Judge's reasoning for the decision",
    )

    model_config = {
        "json_schema_extra": {
            "examples": [
                {
                    "case_id": 1,
                    "verdict": "approved",
                    "reasoning": "All documents verified. No conflicts detected. Transfer approved.",
                }
            ]
        }
    }


# ── Response Schemas ──────────────────────────────────────────
class DecisionResponse(BaseModel):
    """Single decision returned by the API."""
    id: int
    case_id: int
    judge_username: str
    verdict: Verdict
    reasoning: str
    ai_risk_score: Optional[float]
    ai_recommendation: Optional[str]
    created_at: str

    model_config = {"from_attributes": True}


class DecisionListResponse(BaseModel):
    """List of decisions."""
    total: int
    decisions: list[DecisionResponse]
