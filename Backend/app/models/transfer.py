"""
Pydantic models for Property Transfer Simulation (Phase 12).

Transfers represent simulated ownership changes for land properties.
Each transfer is recorded both in SQLite and on the blockchain.
"""

from enum import Enum
from typing import Optional
from pydantic import BaseModel, Field


# ── Transfer Status Enum ──────────────────────────────────────
class TransferStatus(str, Enum):
    """Lifecycle statuses for a property transfer."""
    PENDING = "pending"             # transfer requested
    BLOCKCHAIN_RECORDED = "blockchain_recorded"  # recorded on-chain
    COMPLETED = "completed"         # fully completed
    FAILED = "failed"               # transaction failed


# ── Request Schemas ───────────────────────────────────────────
class TransferCreate(BaseModel):
    """Payload to initiate a property transfer."""
    property_id: str = Field(..., min_length=1, max_length=100, description="Unique property identifier")
    from_owner: str = Field(..., description="Current owner username")
    to_owner: str = Field(..., description="New owner username")
    case_id: int = Field(..., description="Associated case ID")
    document_hash: Optional[str] = Field(None, description="Supporting document SHA-256 hash")

    model_config = {
        "json_schema_extra": {
            "examples": [
                {
                    "property_id": "PLOT-42A-D7",
                    "from_owner": "john_owner",
                    "to_owner": "jane_buyer",
                    "case_id": 1,
                    "document_hash": "abc123...",
                }
            ]
        }
    }


# ── Response Schemas ──────────────────────────────────────────
class TransferResponse(BaseModel):
    """Single transfer returned by the API."""
    id: int
    property_id: str
    from_owner: str
    to_owner: str
    case_id: int
    document_hash: Optional[str]
    tx_hash: Optional[str]
    block_number: Optional[int]
    status: TransferStatus
    created_at: str

    model_config = {"from_attributes": True}


class TransferListResponse(BaseModel):
    """List of transfers."""
    total: int
    transfers: list[TransferResponse]


class TransferBlockchainResponse(BaseModel):
    """Response after recording a transfer on blockchain."""
    transfer_id: int
    property_id: str
    from_owner: str
    to_owner: str
    tx_hash: str
    block_number: int
    gas_used: int
    status: str
    message: str
