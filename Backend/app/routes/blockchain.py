"""
Blockchain routes (Phase 8, 10, 11).

Endpoints:
    GET  /blockchain/status         — Check Ganache connection status
    GET  /blockchain/accounts       — List all Ganache accounts & balances
    GET  /blockchain/stats          — Contract document + transfer counts
    POST /blockchain/store-hash     — Store a document hash on-chain (Phase 11)
    GET  /blockchain/verify/{hash}  — Verify a document hash on-chain
    GET  /blockchain/record/{hash}  — Get full on-chain record for a hash
"""

from fastapi import APIRouter, HTTPException, Depends, status
from pydantic import BaseModel, Field
from typing import Optional

from app.services.blockchain_service import (
    check_ganache_connection,
    list_ganache_accounts,
    WEB3_AVAILABLE,
)
from app.utils.auth import require_role
from app.database import log_audit


router = APIRouter(prefix="/blockchain", tags=["Blockchain"])


# ── Request / Response schemas for hash storage ──────────────
class StoreHashRequest(BaseModel):
    """Payload to store a document hash on the blockchain."""
    document_hash: str = Field(..., description="SHA-256 hash of the document")
    case_id: int = Field(..., description="Associated case ID")
    uploader: str = Field(..., description="Username of the uploader")


class StoreHashResponse(BaseModel):
    """Response after storing a hash on-chain."""
    success: bool
    tx_hash: str
    block_number: int
    gas_used: int
    status: str
    document_hash: str
    case_id: int
    uploader: str
    message: str


class VerifyHashResponse(BaseModel):
    """Response for hash verification."""
    document_hash: str
    exists_on_chain: bool
    on_chain_record: Optional[dict] = None
    message: str


# ══════════════════════════════════════════════════════════════
#  PHASE 8: Basic Ganache connectivity
# ══════════════════════════════════════════════════════════════

@router.get("/status", summary="Check Ganache connection")
def blockchain_status():
    """
    Returns the connection status of the local Ganache blockchain.
    Includes: connected flag, network ID, current block number, account count.
    """
    result = check_ganache_connection()
    return result


@router.get("/accounts", summary="List Ganache accounts")
def blockchain_accounts():
    """
    Returns all accounts on the Ganache network with ETH balances.
    Ganache must be running for this to work.
    """
    if not WEB3_AVAILABLE:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="web3 package not installed. Run: pip install web3",
        )

    try:
        accounts = list_ganache_accounts()
        return {"total": len(accounts), "accounts": accounts}
    except ConnectionError as e:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=str(e),
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Blockchain error: {str(e)}",
        )


# ══════════════════════════════════════════════════════════════
#  PHASE 10 + 11: Smart Contract Interaction — Hash Storage
# ══════════════════════════════════════════════════════════════

@router.get("/stats", summary="Get contract statistics")
def contract_stats():
    """
    Returns the smart contract's document count and transfer count.
    The contract must be deployed and Ganache running.
    """
    if not WEB3_AVAILABLE:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="web3 package not installed.",
        )

    try:
        from app.services.contract_service import get_contract_stats
        stats = get_contract_stats()
        return stats
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Contract error: {str(e)}",
        )


@router.post(
    "/store-hash",
    response_model=StoreHashResponse,
    summary="Store a document hash on blockchain",
)
def store_hash(
    payload: StoreHashRequest,
    user: dict = Depends(require_role("lawyer", "judge")),
):
    """
    Store a document's SHA-256 hash on the blockchain via the
    LandRecord smart contract (Phase 11).

    Only **lawyers** and **judges** can store hashes.
    The blockchain stores ONLY hashes — never full documents.
    """
    if not WEB3_AVAILABLE:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="web3 package not installed.",
        )

    try:
        from app.services.contract_service import store_document_hash
        result = store_document_hash(
            document_hash=payload.document_hash,
            case_id=payload.case_id,
            uploader=payload.uploader,
        )

        log_audit(
            action="STORE_HASH_BLOCKCHAIN",
            performed_by=user["username"],
            role=user["role"],
            details=(
                f"Stored hash on blockchain: {payload.document_hash[:16]}... "
                f"case=#{payload.case_id} tx={result['tx_hash'][:16]}..."
            ),
        )

        return {**result, "message": "Document hash stored on blockchain successfully."}

    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Blockchain storage failed: {str(e)}",
        )


@router.get(
    "/verify/{document_hash}",
    response_model=VerifyHashResponse,
    summary="Verify a document hash on blockchain",
)
def verify_hash(document_hash: str):
    """
    Verify if a document hash exists on the blockchain (Phase 11).
    This is a read-only operation — no gas cost.
    """
    if not WEB3_AVAILABLE:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="web3 package not installed.",
        )

    try:
        from app.services.contract_service import verify_document_hash
        result = verify_document_hash(document_hash)

        if result["exists_on_chain"]:
            message = "Document hash VERIFIED on blockchain."
        else:
            message = "Document hash NOT FOUND on blockchain."

        return {**result, "message": message}

    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Verification failed: {str(e)}",
        )


@router.get(
    "/record/{document_hash}",
    summary="Get on-chain record for a document hash",
)
def get_record(document_hash: str):
    """
    Retrieve the full on-chain record for a document hash.
    Returns case_id, uploader, and timestamp stored on the blockchain.
    """
    if not WEB3_AVAILABLE:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="web3 package not installed.",
        )

    try:
        from app.services.contract_service import get_document_record
        result = get_document_record(document_hash)
        return result

    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Record retrieval failed: {str(e)}",
        )
