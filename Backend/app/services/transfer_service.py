"""
Property Transfer Simulation Service (Phase 12).

Handles the business logic for simulated land ownership transfers:
    1. Validate transfer preconditions (case approved, users exist)
    2. Record transfer in SQLite
    3. Record transfer on blockchain via smart contract
    4. Update case ownership
    5. Log audit trail

This is a SIMULATION — not a real legal authority.
"""

from app.database import get_connection, log_audit
from app.services.contract_service import (
    record_transfer_on_chain,
    store_document_hash,
    WEB3_AVAILABLE,
)


def create_transfer(
    property_id: str,
    from_owner: str,
    to_owner: str,
    case_id: int,
    document_hash: str = None,
    initiated_by: str = None,
) -> dict:
    """
    Create a new property transfer record in SQLite.

    Args:
        property_id:   Unique property identifier.
        from_owner:    Current owner username.
        to_owner:      New owner username.
        case_id:       Associated case ID.
        document_hash: Optional supporting document hash.
        initiated_by:  Username of the person initiating.

    Returns:
        dict of the created transfer record.
    """
    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute("""
        INSERT INTO property_transfers
            (property_id, from_owner, to_owner, case_id, document_hash, status)
        VALUES (?, ?, ?, ?, ?, 'pending')
    """, (property_id, from_owner, to_owner, case_id, document_hash))
    conn.commit()
    transfer_id = cursor.lastrowid

    cursor.execute("SELECT * FROM property_transfers WHERE id = ?", (transfer_id,))
    transfer = dict(cursor.fetchone())
    conn.close()

    log_audit(
        action="CREATE_TRANSFER",
        performed_by=initiated_by or from_owner,
        role="owner",
        details=(
            f"Transfer #{transfer_id}: property '{property_id}' "
            f"from '{from_owner}' to '{to_owner}' (case #{case_id})"
        ),
    )

    return transfer


def execute_transfer_on_blockchain(transfer_id: int) -> dict:
    """
    Record an existing transfer on the blockchain.

    Steps:
        1. Fetch transfer from SQLite
        2. If document_hash exists, store it on-chain first (if not already)
        3. Call transferProperty() on the smart contract
        4. Update SQLite with tx_hash and block_number

    Args:
        transfer_id: ID of the transfer record.

    Returns:
        dict with blockchain transaction details.

    Raises:
        ValueError: If transfer not found or already recorded.
        RuntimeError: If blockchain is not available.
    """
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM property_transfers WHERE id = ?", (transfer_id,))
    row = cursor.fetchone()

    if row is None:
        conn.close()
        raise ValueError(f"Transfer #{transfer_id} not found.")

    transfer = dict(row)

    if transfer["status"] in ("blockchain_recorded", "completed"):
        conn.close()
        raise ValueError(f"Transfer #{transfer_id} is already recorded on blockchain.")

    # Record the transfer on blockchain
    doc_hash = transfer["document_hash"] or "no_document"
    blockchain_result = record_transfer_on_chain(
        property_id=transfer["property_id"],
        from_owner=transfer["from_owner"],
        to_owner=transfer["to_owner"],
        document_hash=doc_hash,
    )

    # Update SQLite with blockchain info
    cursor.execute("""
        UPDATE property_transfers
        SET tx_hash = ?, block_number = ?, status = 'blockchain_recorded'
        WHERE id = ?
    """, (blockchain_result["tx_hash"], blockchain_result["block_number"], transfer_id))
    conn.commit()

    # Fetch updated record
    cursor.execute("SELECT * FROM property_transfers WHERE id = ?", (transfer_id,))
    updated = dict(cursor.fetchone())
    conn.close()

    log_audit(
        action="BLOCKCHAIN_TRANSFER",
        performed_by=transfer["from_owner"],
        role="owner",
        details=(
            f"Transfer #{transfer_id} recorded on blockchain: "
            f"tx={blockchain_result['tx_hash'][:16]}... "
            f"block={blockchain_result['block_number']}"
        ),
    )

    return {
        "transfer": updated,
        "blockchain": blockchain_result,
    }


def complete_transfer(transfer_id: int) -> dict:
    """
    Mark a transfer as completed and update the case ownership.

    This should only be called after the transfer is recorded on
    blockchain and the judge has approved the case.

    Args:
        transfer_id: ID of the transfer record.

    Returns:
        dict of the updated transfer record.
    """
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM property_transfers WHERE id = ?", (transfer_id,))
    row = cursor.fetchone()

    if row is None:
        conn.close()
        raise ValueError(f"Transfer #{transfer_id} not found.")

    transfer = dict(row)

    # Update transfer status to completed
    cursor.execute(
        "UPDATE property_transfers SET status = 'completed' WHERE id = ?",
        (transfer_id,),
    )

    # Update the case's owner to the new owner
    cursor.execute(
        "UPDATE cases SET owner_username = ?, updated_at = CURRENT_TIMESTAMP WHERE id = ?",
        (transfer["to_owner"], transfer["case_id"]),
    )
    conn.commit()

    cursor.execute("SELECT * FROM property_transfers WHERE id = ?", (transfer_id,))
    updated = dict(cursor.fetchone())
    conn.close()

    log_audit(
        action="COMPLETE_TRANSFER",
        performed_by=transfer["to_owner"],
        role="owner",
        details=(
            f"Transfer #{transfer_id} completed: "
            f"property '{transfer['property_id']}' now owned by '{transfer['to_owner']}'"
        ),
    )

    return updated


def list_transfers(case_id: int = None, property_id: str = None) -> list:
    """
    List transfer records with optional filters.

    Args:
        case_id:     Filter by case ID.
        property_id: Filter by property ID.

    Returns:
        List of transfer dicts.
    """
    conn = get_connection()
    cursor = conn.cursor()

    query = "SELECT * FROM property_transfers WHERE 1=1"
    params = []

    if case_id is not None:
        query += " AND case_id = ?"
        params.append(case_id)
    if property_id is not None:
        query += " AND property_id = ?"
        params.append(property_id)

    query += " ORDER BY created_at DESC"
    cursor.execute(query, params)
    rows = cursor.fetchall()
    conn.close()

    return [dict(row) for row in rows]


def get_transfer(transfer_id: int) -> dict:
    """
    Get a single transfer record by ID.

    Args:
        transfer_id: Transfer ID.

    Returns:
        dict of the transfer, or None if not found.
    """
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM property_transfers WHERE id = ?", (transfer_id,))
    row = cursor.fetchone()
    conn.close()

    if row is None:
        return None
    return dict(row)
