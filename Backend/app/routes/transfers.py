"""
Property Transfer Simulation routes (Phase 12).

Endpoints:
    POST   /transfers                        — Create a new transfer
    GET    /transfers                        — List all transfers (optional filters)
    GET    /transfers/{transfer_id}          — Get a single transfer
    POST   /transfers/{transfer_id}/execute  — Record transfer on blockchain
    POST   /transfers/{transfer_id}/complete — Mark transfer as completed
"""

from fastapi import APIRouter, HTTPException, Depends, Query, status
from typing import Optional

from app.utils.auth import require_role
from app.database import get_connection
from app.models.transfer import (
    TransferCreate,
    TransferResponse,
    TransferListResponse,
    TransferBlockchainResponse,
)
from app.services.transfer_service import (
    create_transfer,
    execute_transfer_on_blockchain,
    complete_transfer,
    list_transfers,
    get_transfer,
)

router = APIRouter(prefix="/transfers", tags=["Transfers"])


# ── POST /transfers — Create a transfer ──────────────────────
@router.post(
    "",
    response_model=TransferResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a property transfer",
)
def create_new_transfer(
    payload: TransferCreate,
    user: dict = Depends(require_role("owner", "lawyer")),
):
    """
    Initiate a property ownership transfer simulation.

    Only **owners** and **lawyers** can create transfers.
    The case must exist and be in 'approved' status.
    """
    # Verify the case exists and is approved
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM cases WHERE id = ?", (payload.case_id,))
    case = cursor.fetchone()
    conn.close()

    if case is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Case #{payload.case_id} not found.",
        )

    case = dict(case)
    if case["status"] != "approved":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=(
                f"Case #{payload.case_id} is not approved (status: '{case['status']}'). "
                "Only approved cases can have transfers."
            ),
        )

    # Verify from_owner matches the case owner
    if payload.from_owner != case["owner_username"]:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=(
                f"from_owner '{payload.from_owner}' does not match "
                f"case owner '{case['owner_username']}'."
            ),
        )

    # Verify to_owner exists
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM users WHERE username = ?", (payload.to_owner,))
    to_user = cursor.fetchone()
    conn.close()

    if to_user is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"User '{payload.to_owner}' not found.",
        )

    # Get document hash if not provided
    doc_hash = payload.document_hash
    if not doc_hash:
        conn = get_connection()
        cursor = conn.cursor()
        cursor.execute(
            "SELECT sha256_hash FROM documents WHERE case_id = ? AND sha256_hash IS NOT NULL LIMIT 1",
            (payload.case_id,),
        )
        row = cursor.fetchone()
        conn.close()
        if row:
            doc_hash = row["sha256_hash"]

    transfer = create_transfer(
        property_id=payload.property_id,
        from_owner=payload.from_owner,
        to_owner=payload.to_owner,
        case_id=payload.case_id,
        document_hash=doc_hash,
        initiated_by=user["username"],
    )

    return transfer


# ── GET /transfers — List transfers ──────────────────────────
@router.get("", response_model=TransferListResponse, summary="List all transfers")
def list_all_transfers(
    case_id: Optional[int] = Query(None, description="Filter by case ID"),
    property_id: Optional[str] = Query(None, description="Filter by property ID"),
):
    """Returns all property transfers with optional filters."""
    transfers = list_transfers(case_id=case_id, property_id=property_id)
    return {"total": len(transfers), "transfers": transfers}


# ── GET /transfers/{id} — Get a single transfer ─────────────
@router.get("/{transfer_id}", response_model=TransferResponse, summary="Get a transfer")
def get_single_transfer(transfer_id: int):
    """Returns a single transfer by ID."""
    transfer = get_transfer(transfer_id)
    if transfer is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Transfer #{transfer_id} not found.",
        )
    return transfer


# ── POST /transfers/{id}/execute — Record on blockchain ──────
@router.post(
    "/{transfer_id}/execute",
    response_model=TransferBlockchainResponse,
    summary="Record transfer on blockchain",
)
def execute_transfer(
    transfer_id: int,
    user: dict = Depends(require_role("owner", "lawyer")),
):
    """
    Record a pending transfer on the blockchain via the smart contract.

    The transfer must be in 'pending' status. This calls
    transferProperty() on the LandRecord contract.
    """
    try:
        result = execute_transfer_on_blockchain(transfer_id)
        bc = result["blockchain"]
        return {
            "transfer_id": transfer_id,
            "property_id": bc["property_id"],
            "from_owner": bc["from_owner"],
            "to_owner": bc["to_owner"],
            "tx_hash": bc["tx_hash"],
            "block_number": bc["block_number"],
            "gas_used": bc["gas_used"],
            "status": bc["status"],
            "message": f"Transfer #{transfer_id} recorded on blockchain.",
        }
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e),
        )
    except RuntimeError as e:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=str(e),
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Blockchain error: {str(e)}",
        )


# ── POST /transfers/{id}/complete — Finalize ─────────────────
@router.post(
    "/{transfer_id}/complete",
    response_model=TransferResponse,
    summary="Complete a transfer",
)
def finalize_transfer(
    transfer_id: int,
    user: dict = Depends(require_role("owner", "judge")),
):
    """
    Mark a transfer as completed and update case ownership.

    The transfer should be in 'blockchain_recorded' status.
    """
    try:
        updated = complete_transfer(transfer_id)
        return updated
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e),
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Error completing transfer: {str(e)}",
        )
