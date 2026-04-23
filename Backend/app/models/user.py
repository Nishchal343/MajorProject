"""
Pydantic models for User / Role management.

Roles:
    - owner   : Property owner who initiates cases
    - lawyer  : Uploads and manages documents for a case
    - judge   : Reviews evidence and makes final decisions
"""

from enum import Enum
from typing import Optional
from datetime import datetime
from pydantic import BaseModel, Field


# ── Role Enum ─────────────────────────────────────────────────
class UserRole(str, Enum):
    """Allowed roles in the system."""
    OWNER = "owner"
    LAWYER = "lawyer"
    JUDGE = "judge"


# ── Request Schemas ───────────────────────────────────────────
class UserCreate(BaseModel):
    """Payload to register a new user."""
    username: str = Field(..., min_length=3, max_length=50, description="Unique username")
    full_name: str = Field(..., min_length=1, max_length=100, description="Full legal name")
    role: UserRole = Field(..., description="User role: owner, lawyer, or judge")

    model_config = {
        "json_schema_extra": {
            "examples": [
                {
                    "username": "john_owner",
                    "full_name": "John Doe",
                    "role": "owner",
                }
            ]
        }
    }


class UserUpdate(BaseModel):
    """Payload to update an existing user (partial update)."""
    full_name: Optional[str] = Field(None, min_length=1, max_length=100)
    role: Optional[UserRole] = None


# ── Response Schemas ──────────────────────────────────────────
class UserResponse(BaseModel):
    """Single user returned by the API."""
    id: int
    username: str
    full_name: str
    role: UserRole
    is_active: bool
    created_at: str

    model_config = {"from_attributes": True}


class UserListResponse(BaseModel):
    """Paginated list of users."""
    total: int
    users: list[UserResponse]
