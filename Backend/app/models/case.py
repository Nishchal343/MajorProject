"""
Pydantic models for Case management.

A case represents a land dispute or verification request.
Each case is created by an owner and handled by a lawyer.
A judge will eventually review and decide on the case.
"""

from enum import Enum
from typing import Optional
from pydantic import BaseModel, Field


# ── Case Status Enum ──────────────────────────────────────────
class CaseStatus(str, Enum):
    """Lifecycle statuses for a case."""
    OPEN = "open"                       # newly created
    DOCUMENTS_UPLOADED = "documents_uploaded"  # lawyer uploaded docs
    UNDER_REVIEW = "under_review"       # judge is reviewing
    APPROVED = "approved"               # judge approved
    REJECTED = "rejected"               # judge rejected
    NEEDS_REVIEW = "needs_review"       # judge wants more info


# ── Request Schemas ───────────────────────────────────────────
class CaseCreate(BaseModel):
    """Payload to create a new case (submitted by owner)."""
    title: str = Field(..., min_length=5, max_length=200, description="Case title")
    description: str = Field(..., min_length=10, max_length=2000, description="Detailed description")
    property_id: str = Field(..., min_length=1, max_length=100, description="Unique property identifier")
    owner_username: str = Field(..., description="Username of the property owner")

    model_config = {
        "json_schema_extra": {
            "examples": [
                {
                    "title": "Land Ownership Verification - Plot 42A",
                    "description": "Requesting verification of ownership for Plot 42A in District 7.",
                    "property_id": "PLOT-42A-D7",
                    "owner_username": "john_owner",
                }
            ]
        }
    }


class CaseUpdate(BaseModel):
    """Payload to update case details (partial update)."""
    title: Optional[str] = Field(None, min_length=5, max_length=200)
    description: Optional[str] = Field(None, min_length=10, max_length=2000)
    status: Optional[CaseStatus] = None
    assigned_lawyer: Optional[str] = None
    assigned_judge: Optional[str] = None


# ── Response Schemas ──────────────────────────────────────────
class CaseResponse(BaseModel):
    """Single case returned by the API."""
    id: int
    title: str
    description: str
    property_id: str
    owner_username: str
    assigned_lawyer: Optional[str]
    assigned_judge: Optional[str]
    status: CaseStatus
    created_at: str
    updated_at: str

    model_config = {"from_attributes": True}


class CaseListResponse(BaseModel):
    """Paginated list of cases."""
    total: int
    cases: list[CaseResponse]
