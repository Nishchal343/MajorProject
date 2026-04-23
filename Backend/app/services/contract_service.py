"""
Smart Contract Interaction Service (Phase 10) — Web3 ↔ Ganache bridge.

Connects FastAPI to the deployed LandRecord smart contract via web3.py.
Provides Python wrappers for every contract function:
    - store_document_hash()    → calls storeDocument() on-chain
    - verify_document_hash()   → calls verifyDocument() (read-only)
    - get_document_record()    → calls getDocument()    (read-only)
    - transfer_property()      → calls transferProperty() on-chain
    - get_transfer_record()    → calls getTransfer()     (read-only)
    - get_contract_stats()     → documentCount + transferCount

Prerequisites:
    1. Ganache running on http://127.0.0.1:7545
    2. Contract deployed via: python scripts/deploy_contract.py
    3. blockchain_config.py updated with CONTRACT_ADDRESS
"""

import os
import json
from datetime import datetime

from app.blockchain_config import (
    GANACHE_URL,
    CONTRACT_ADDRESS,
    CONTRACT_ABI_PATH,
    DEPLOYER_ADDRESS,
    DEFAULT_GAS,
    GAS_PRICE,
)
from app.services.blockchain_service import get_web3, WEB3_AVAILABLE


# ── Module-level contract instance (lazy singleton) ──────────
_contract_instance = None


def _get_abi() -> list:
    """Load the contract ABI from the JSON file."""
    if not CONTRACT_ABI_PATH:
        raise RuntimeError(
            "CONTRACT_ABI_PATH is not set in blockchain_config.py. "
            "Deploy the contract first: python scripts/deploy_contract.py"
        )

    # Resolve path relative to project root
    base_dir = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    abi_path = os.path.join(base_dir, CONTRACT_ABI_PATH)

    if not os.path.exists(abi_path):
        raise FileNotFoundError(f"ABI file not found: {abi_path}")

    with open(abi_path, "r") as f:
        return json.load(f)


def get_contract():
    """
    Returns a web3 Contract instance connected to the deployed LandRecord.
    Uses a lazy singleton pattern.

    Raises:
        RuntimeError: If web3 is not installed or contract is not deployed.
        ConnectionError: If Ganache is not reachable.
    """
    global _contract_instance

    if not WEB3_AVAILABLE:
        raise RuntimeError("web3 is not installed. Run: pip install web3")

    if not CONTRACT_ADDRESS:
        raise RuntimeError(
            "CONTRACT_ADDRESS is not set. Deploy the contract first: "
            "python scripts/deploy_contract.py"
        )

    if _contract_instance is not None:
        return _contract_instance

    w3 = get_web3()
    abi = _get_abi()
    _contract_instance = w3.eth.contract(
        address=w3.to_checksum_address(CONTRACT_ADDRESS),
        abi=abi,
    )
    return _contract_instance


# ══════════════════════════════════════════════════════════════
#  PHASE 10: Document Hash Storage on Blockchain
# ══════════════════════════════════════════════════════════════

def store_document_hash(document_hash: str, case_id: int, uploader: str) -> dict:
    """
    Store a document's SHA-256 hash on the blockchain.

    Calls the storeDocument() function on the LandRecord smart contract.
    Only the contract owner (deployer) can call this.

    Args:
        document_hash: SHA-256 hex string of the document.
        case_id:       Associated case ID.
        uploader:      Username of the uploader.

    Returns:
        dict with tx_hash, block_number, gas_used, and status.
    """
    w3 = get_web3()
    contract = get_contract()
    deployer = w3.to_checksum_address(DEPLOYER_ADDRESS)

    # Build the transaction
    tx = contract.functions.storeDocument(
        document_hash, case_id, uploader
    ).build_transaction({
        "from": deployer,
        "nonce": w3.eth.get_transaction_count(deployer),
        "gas": DEFAULT_GAS,
        "gasPrice": GAS_PRICE,
    })

    # Send transaction (Ganache allows unsigned sends from known accounts)
    tx_hash = w3.eth.send_transaction({
        "from": deployer,
        "to": CONTRACT_ADDRESS,
        "data": tx["data"],
        "gas": DEFAULT_GAS,
        "gasPrice": GAS_PRICE,
    })

    # Wait for mining
    receipt = w3.eth.wait_for_transaction_receipt(tx_hash)

    return {
        "success": True,
        "tx_hash": receipt["transactionHash"].hex(),
        "block_number": receipt["blockNumber"],
        "gas_used": receipt["gasUsed"],
        "status": "stored" if receipt["status"] == 1 else "failed",
        "document_hash": document_hash,
        "case_id": case_id,
        "uploader": uploader,
    }


def verify_document_hash(document_hash: str) -> dict:
    """
    Verify if a document hash exists on the blockchain (read-only).

    Args:
        document_hash: SHA-256 hex string to verify.

    Returns:
        dict with exists flag and on-chain record details.
    """
    contract = get_contract()
    exists = contract.functions.verifyDocument(document_hash).call()

    result = {
        "document_hash": document_hash,
        "exists_on_chain": exists,
    }

    if exists:
        record = contract.functions.getDocument(document_hash).call()
        result["on_chain_record"] = {
            "document_hash": record[0],
            "case_id": record[1],
            "uploader": record[2],
            "timestamp": record[3],
            "stored_at": datetime.utcfromtimestamp(record[3]).isoformat() + "Z",
        }

    return result


def get_document_record(document_hash: str) -> dict:
    """
    Retrieve the full on-chain record for a document hash.

    Args:
        document_hash: SHA-256 hex string.

    Returns:
        dict with all record fields, or error if not found.
    """
    contract = get_contract()
    record = contract.functions.getDocument(document_hash).call()

    if not record[4]:  # exists flag is False
        return {"exists": False, "document_hash": document_hash}

    return {
        "exists": True,
        "document_hash": record[0],
        "case_id": record[1],
        "uploader": record[2],
        "timestamp": record[3],
        "stored_at": datetime.utcfromtimestamp(record[3]).isoformat() + "Z",
    }


# ══════════════════════════════════════════════════════════════
#  PHASE 12: Property Transfer on Blockchain
# ══════════════════════════════════════════════════════════════

def record_transfer_on_chain(
    property_id: str, from_owner: str, to_owner: str, document_hash: str
) -> dict:
    """
    Record a property transfer on the blockchain.

    Calls transferProperty() on the LandRecord smart contract.

    Args:
        property_id:   Unique property identifier.
        from_owner:    Previous owner username.
        to_owner:      New owner username.
        document_hash: Supporting document hash.

    Returns:
        dict with tx_hash, block_number, gas_used, and status.
    """
    w3 = get_web3()
    contract = get_contract()
    deployer = w3.to_checksum_address(DEPLOYER_ADDRESS)

    tx = contract.functions.transferProperty(
        property_id, from_owner, to_owner, document_hash
    ).build_transaction({
        "from": deployer,
        "nonce": w3.eth.get_transaction_count(deployer),
        "gas": DEFAULT_GAS,
        "gasPrice": GAS_PRICE,
    })

    tx_hash = w3.eth.send_transaction({
        "from": deployer,
        "to": CONTRACT_ADDRESS,
        "data": tx["data"],
        "gas": DEFAULT_GAS,
        "gasPrice": GAS_PRICE,
    })

    receipt = w3.eth.wait_for_transaction_receipt(tx_hash)

    return {
        "success": True,
        "tx_hash": receipt["transactionHash"].hex(),
        "block_number": receipt["blockNumber"],
        "gas_used": receipt["gasUsed"],
        "status": "recorded" if receipt["status"] == 1 else "failed",
        "property_id": property_id,
        "from_owner": from_owner,
        "to_owner": to_owner,
    }


def get_transfer_record(index: int) -> dict:
    """
    Retrieve a property transfer record from the blockchain by index.

    Args:
        index: Zero-based index of the transfer.

    Returns:
        dict with transfer details.
    """
    contract = get_contract()
    record = contract.functions.getTransfer(index).call()

    return {
        "index": index,
        "property_id": record[0],
        "from_owner": record[1],
        "to_owner": record[2],
        "document_hash": record[3],
        "timestamp": record[4],
        "transferred_at": datetime.utcfromtimestamp(record[4]).isoformat() + "Z",
    }


def get_contract_stats() -> dict:
    """
    Get contract statistics: document count and transfer count.

    Returns:
        dict with document_count and transfer_count.
    """
    contract = get_contract()
    return {
        "document_count": contract.functions.documentCount().call(),
        "transfer_count": contract.functions.transferCount().call(),
        "contract_address": CONTRACT_ADDRESS,
    }
