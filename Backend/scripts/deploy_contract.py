"""
Deploy the LandRecord contract to Ganache (Phase 9).

Reads the compiled ABI and bytecode, then deploys to the local
Ganache blockchain. Updates blockchain_config.py with the deployed
contract address.

Prerequisites:
    1. Ganache must be running on http://127.0.0.1:7545
    2. Contract must be compiled first: python scripts/compile_contract.py
    3. pip install web3

Usage:
    python scripts/deploy_contract.py
"""

import os
import sys
import json

# Add project root to path
PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, PROJECT_ROOT)

CONTRACT_DIR = os.path.join(PROJECT_ROOT, "contracts")
ABI_PATH = os.path.join(CONTRACT_DIR, "LandRecord_abi.json")
BYTECODE_PATH = os.path.join(CONTRACT_DIR, "LandRecord_bytecode.json")
CONFIG_PATH = os.path.join(PROJECT_ROOT, "app", "blockchain_config.py")


def load_compiled_contract():
    """Load ABI and bytecode from compiled output files."""
    if not os.path.exists(ABI_PATH):
        print(f"[ERROR] ABI file not found: {ABI_PATH}")
        print("  Run first: python scripts/compile_contract.py")
        sys.exit(1)

    if not os.path.exists(BYTECODE_PATH):
        print(f"[ERROR] Bytecode file not found: {BYTECODE_PATH}")
        print("  Run first: python scripts/compile_contract.py")
        sys.exit(1)

    with open(ABI_PATH, "r") as f:
        abi = json.load(f)

    with open(BYTECODE_PATH, "r") as f:
        bytecode_data = json.load(f)
        bytecode = bytecode_data["bytecode"]

    print(f"[OK] Loaded ABI ({len(abi)} entries) and bytecode ({len(bytecode)} chars)")
    return abi, bytecode


def deploy_to_ganache(abi, bytecode):
    """Deploy the contract to Ganache and return the contract address."""
    from web3 import Web3
    from app.blockchain_config import GANACHE_URL, DEFAULT_GAS, GAS_PRICE

    # Connect to Ganache
    w3 = Web3(Web3.HTTPProvider(GANACHE_URL))

    if not w3.is_connected():
        print(f"[ERROR] Cannot connect to Ganache at {GANACHE_URL}")
        print("  Make sure Ganache is running:")
        print("    ganache --port 7545 --networkId 5777")
        sys.exit(1)

    chain_id = w3.eth.chain_id
    block_number = w3.eth.block_number
    accounts = w3.eth.accounts

    print(f"[OK] Connected to Ganache")
    print(f"  Chain ID:     {chain_id}")
    print(f"  Block number: {block_number}")
    print(f"  Accounts:     {len(accounts)}")

    # Use the first account as deployer
    deployer = accounts[0]
    balance = w3.from_wei(w3.eth.get_balance(deployer), "ether")
    print(f"  Deployer:     {deployer}")
    print(f"  Balance:      {balance} ETH")

    # Create the contract object
    LandRecord = w3.eth.contract(abi=abi, bytecode=bytecode)

    # Build deployment transaction
    print(f"\n[->] Deploying LandRecord contract...")
    tx = LandRecord.constructor().build_transaction({
        "from": deployer,
        "nonce": w3.eth.get_transaction_count(deployer),
        "gas": DEFAULT_GAS,
        "gasPrice": GAS_PRICE,
    })

    # Sign and send
    # On Ganache, we can send transactions directly without signing
    tx_hash = w3.eth.send_transaction({
        "from": deployer,
        "data": tx["data"],
        "gas": DEFAULT_GAS,
        "gasPrice": GAS_PRICE,
    })

    # Wait for receipt
    tx_receipt = w3.eth.wait_for_transaction_receipt(tx_hash)
    contract_address = tx_receipt["contractAddress"]

    print(f"[OK] Contract deployed successfully!")
    print(f"  Contract address: {contract_address}")
    print(f"  Transaction hash: {tx_hash.hex()}")
    print(f"  Gas used:         {tx_receipt['gasUsed']}")
    print(f"  Block number:     {tx_receipt['blockNumber']}")

    return contract_address, deployer


def update_config(contract_address, deployer_address):
    """Update blockchain_config.py with the deployed contract address."""
    abi_rel_path = "contracts/LandRecord_abi.json"

    # Read current config
    with open(CONFIG_PATH, "r") as f:
        config_content = f.read()

    # Update CONTRACT_ADDRESS
    config_content = config_content.replace(
        'CONTRACT_ADDRESS = None',
        f'CONTRACT_ADDRESS = "{contract_address}"',
    )

    # Update CONTRACT_ABI_PATH
    config_content = config_content.replace(
        'CONTRACT_ABI_PATH = None',
        f'CONTRACT_ABI_PATH = "{abi_rel_path}"',
    )

    # Update DEPLOYER_ADDRESS
    config_content = config_content.replace(
        'DEPLOYER_ADDRESS = "0x0000000000000000000000000000000000000000"',
        f'DEPLOYER_ADDRESS = "{deployer_address}"',
    )

    with open(CONFIG_PATH, "w") as f:
        f.write(config_content)

    print(f"\n[OK] Updated {CONFIG_PATH}:")
    print(f"  CONTRACT_ADDRESS  = \"{contract_address}\"")
    print(f"  CONTRACT_ABI_PATH = \"{abi_rel_path}\"")
    print(f"  DEPLOYER_ADDRESS  = \"{deployer_address}\"")


def verify_deployment(contract_address, abi):
    """Verify the contract is deployed and callable."""
    from web3 import Web3
    from app.blockchain_config import GANACHE_URL

    w3 = Web3(Web3.HTTPProvider(GANACHE_URL))
    contract = w3.eth.contract(address=contract_address, abi=abi)

    # Call read-only functions to verify
    doc_count = contract.functions.documentCount().call()
    transfer_count = contract.functions.transferCount().call()
    owner = contract.functions.owner().call()

    print(f"\n--- Deployment Verification ---")
    print(f"  Contract owner:     {owner}")
    print(f"  Document count:     {doc_count}")
    print(f"  Transfer count:     {transfer_count}")
    print(f"  Status:             VERIFIED [OK]")


if __name__ == "__main__":
    try:
        from web3 import Web3
    except ImportError:
        print("[ERROR] web3 not installed. Run: pip install web3")
        sys.exit(1)

    # Step 1: Load compiled contract
    abi, bytecode = load_compiled_contract()

    # Step 2: Deploy to Ganache
    contract_address, deployer = deploy_to_ganache(abi, bytecode)

    # Step 3: Update config file
    update_config(contract_address, deployer)

    # Step 4: Verify deployment
    verify_deployment(contract_address, abi)

    print(f"\n[DONE] Phase 9 complete. Contract deployed and verified!")
    print(f"  Next: Phase 10 — Web3 integration with FastAPI")
