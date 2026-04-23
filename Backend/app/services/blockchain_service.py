"""
Blockchain Service (Phase 8) — Ganache connectivity and Web3 utilities.

Connects to the local Ganache Ethereum blockchain and provides:
    - Connection health check
    - Account listing
    - Balance queries
    - Network info

Prerequisites:
    1. Install Ganache (GUI or CLI):
       - GUI: https://trufflesuite.com/ganache/
       - CLI: npm install -g ganache
    2. Start Ganache:
       - GUI: Create workspace on port 7545
       - CLI: ganache --port 7545 --networkId 5777
    3. pip install web3
"""

from app.blockchain_config import (
    GANACHE_URL,
    NETWORK_ID,
    DEPLOYER_ADDRESS,
    DEPLOYER_PRIVATE_KEY,
    DEFAULT_GAS,
    GAS_PRICE,
)

# ── Web3 import (graceful fallback) ───────────────────────────
try:
    from web3 import Web3
    WEB3_AVAILABLE = True
except ImportError:
    Web3 = None
    WEB3_AVAILABLE = False


# ── Module-level connection (lazy singleton) ──────────────────
_w3_instance = None


def get_web3() -> object:
    """
    Returns a Web3 instance connected to Ganache.
    Uses a lazy singleton so we don't reconnect on every call.

    Raises:
        RuntimeError: If web3 is not installed.
        ConnectionError: If Ganache is not reachable.
    """
    global _w3_instance

    if not WEB3_AVAILABLE:
        raise RuntimeError(
            "web3 is not installed. Run: pip install web3"
        )

    if _w3_instance is not None and _w3_instance.is_connected():
        return _w3_instance

    _w3_instance = Web3(Web3.HTTPProvider(GANACHE_URL))

    if not _w3_instance.is_connected():
        _w3_instance = None
        raise ConnectionError(
            f"Cannot connect to Ganache at {GANACHE_URL}. "
            "Make sure Ganache is running."
        )

    return _w3_instance


def check_ganache_connection() -> dict:
    """
    Test connectivity to Ganache and return status info.

    Returns:
        dict with keys:
            - connected (bool)
            - url (str)
            - network_id (int | None)
            - block_number (int | None)
            - account_count (int | None)
            - error (str | None)
    """
    if not WEB3_AVAILABLE:
        return {
            "connected": False,
            "url": GANACHE_URL,
            "network_id": None,
            "block_number": None,
            "account_count": None,
            "error": "web3 package not installed. Run: pip install web3",
        }

    try:
        w3 = get_web3()
        chain_id = w3.eth.chain_id
        block_number = w3.eth.block_number
        accounts = w3.eth.accounts

        return {
            "connected": True,
            "url": GANACHE_URL,
            "network_id": chain_id,
            "block_number": block_number,
            "account_count": len(accounts),
            "error": None,
        }
    except Exception as e:
        return {
            "connected": False,
            "url": GANACHE_URL,
            "network_id": None,
            "block_number": None,
            "account_count": None,
            "error": str(e),
        }


def list_ganache_accounts() -> list[dict]:
    """
    List all accounts on the Ganache network with their balances.

    Returns:
        List of dicts: [{"address": "0x...", "balance_eth": "100.0"}, ...]

    Raises:
        RuntimeError: If web3 is not installed.
        ConnectionError: If Ganache is not reachable.
    """
    w3 = get_web3()
    accounts = w3.eth.accounts
    result = []

    for addr in accounts:
        balance_wei = w3.eth.get_balance(addr)
        balance_eth = w3.from_wei(balance_wei, "ether")
        result.append({
            "address": addr,
            "balance_eth": str(balance_eth),
        })

    return result


def get_account_balance(address: str) -> dict:
    """
    Get the balance of a specific Ethereum address.

    Args:
        address: Ethereum address (0x...).

    Returns:
        dict with address, balance in Wei and Ether.
    """
    w3 = get_web3()

    if not w3.is_address(address):
        raise ValueError(f"Invalid Ethereum address: {address}")

    checksum = w3.to_checksum_address(address)
    balance_wei = w3.eth.get_balance(checksum)
    balance_eth = w3.from_wei(balance_wei, "ether")

    return {
        "address": checksum,
        "balance_wei": str(balance_wei),
        "balance_eth": str(balance_eth),
    }
