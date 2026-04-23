"""
Blockchain configuration for Ganache local Ethereum network (Phase 8).

This module stores all settings needed to connect to Ganache
via Web3.py in later phases (9-12).

Setup Instructions:
    1. Install Ganache: https://trufflesuite.com/ganache/
       Or install Ganache CLI: npm install -g ganache
    2. Start Ganache (GUI or CLI):
       - GUI: Open Ganache, create a new workspace
       - CLI: ganache --port 7545 --networkId 5777
    3. Note the RPC Server URL (default: http://127.0.0.1:7545)
    4. Note at least 2 private keys from the Accounts tab
    5. Update the values below if your setup differs
"""

# ── Ganache Connection Settings ───────────────────────────────
# Default Ganache RPC URL (GUI uses 7545, CLI may use 8545)
GANACHE_URL = "http://127.0.0.1:7545"
NETWORK_ID = 5777

# ── Account Settings ─────────────────────────────────────────
# These are default Ganache test accounts. Replace with your actual keys.
# WARNING: Never use real private keys here. These are for LOCAL testing only.
#
# You can find these in Ganache GUI under the "Accounts" tab,
# or they're printed when you start ganache CLI.
#
# Account 0 (deployer / system account):
DEPLOYER_ADDRESS = "0x90F8bf6A479f320ead074411a4B0e7944Ea8c9C1"
DEPLOYER_PRIVATE_KEY = "0x4f3edf983ac636a65a842ce7c78d9aa706d3b113bce9c46f30d7d21715b23b1d"

# Account 1 (transaction account):
TRANSACTION_ADDRESS = "0xFFcf8FDEE72ac11b5c542428B35EEF5769C409f0"
TRANSACTION_PRIVATE_KEY = "0x6cbed15c793ce57650b9877cf6fa156fbef513c4e6134f022a85b1ffdd59b2a1"

# ── Smart Contract Settings ───────────────────────────────────
# Will be populated after contract deployment (Phase 9-10)
CONTRACT_ADDRESS = "0xe78A0F7E598Cc8b0Bb87894B0F60dD2a88d6a8Ab"
CONTRACT_ABI_PATH = "contracts/LandRecord_abi.json"

# ── Gas Settings ──────────────────────────────────────────────
DEFAULT_GAS = 3000000
GAS_PRICE = 20000000000  # 20 Gwei (Ganache default)
