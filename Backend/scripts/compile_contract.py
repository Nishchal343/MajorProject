"""
Compile the LandRecord.sol Solidity smart contract (Phase 9).

Uses py-solc-x to install the Solidity compiler and compile the contract.
Outputs ABI and bytecode as JSON files in the contracts/ directory.

Usage:
    python scripts/compile_contract.py

Output:
    contracts/LandRecord_abi.json      — Contract ABI (for web3.py interaction)
    contracts/LandRecord_bytecode.json — Contract bytecode (for deployment)
"""

import os
import sys
import json

# Add project root to path
PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, PROJECT_ROOT)

# ── Solidity compiler setup ───────────────────────────────────
SOLC_VERSION = "0.8.19"
CONTRACT_DIR = os.path.join(PROJECT_ROOT, "contracts")
CONTRACT_FILE = os.path.join(CONTRACT_DIR, "LandRecord.sol")
ABI_OUTPUT = os.path.join(CONTRACT_DIR, "LandRecord_abi.json")
BYTECODE_OUTPUT = os.path.join(CONTRACT_DIR, "LandRecord_bytecode.json")


def install_solc():
    """Install the Solidity compiler if not already installed."""
    from solcx import install_solc, get_installed_solc_versions, set_solc_version

    installed = get_installed_solc_versions()
    target = SOLC_VERSION

    if any(str(v) == target for v in installed):
        print(f"[OK] Solidity compiler v{target} already installed.")
    else:
        print(f"[->] Installing Solidity compiler v{target}...")
        install_solc(target)
        print(f"[OK] Solidity compiler v{target} installed.")

    set_solc_version(target)


def compile_contract():
    """Compile the LandRecord.sol contract and save ABI + bytecode."""
    from solcx import compile_standard

    # Read the Solidity source
    with open(CONTRACT_FILE, "r") as f:
        source_code = f.read()

    print(f"[->] Compiling {CONTRACT_FILE}...")

    # Compile using standard JSON input
    compiled = compile_standard(
        {
            "language": "Solidity",
            "sources": {
                "LandRecord.sol": {
                    "content": source_code,
                }
            },
            "settings": {
                "outputSelection": {
                    "*": {
                        "*": ["abi", "evm.bytecode"]
                    }
                },
                "optimizer": {
                    "enabled": True,
                    "runs": 200,
                },
            },
        },
        solc_version=SOLC_VERSION,
    )

    # Extract ABI and bytecode
    contract_data = compiled["contracts"]["LandRecord.sol"]["LandRecord"]
    abi = contract_data["abi"]
    bytecode = contract_data["evm"]["bytecode"]["object"]

    # Save ABI
    with open(ABI_OUTPUT, "w") as f:
        json.dump(abi, f, indent=2)
    print(f"[OK] ABI saved to: {ABI_OUTPUT}")

    # Save bytecode
    with open(BYTECODE_OUTPUT, "w") as f:
        json.dump({"bytecode": bytecode}, f, indent=2)
    print(f"[OK] Bytecode saved to: {BYTECODE_OUTPUT}")

    # Print summary
    print(f"\n--- Compilation Summary ---")
    print(f"  Contract:  LandRecord")
    print(f"  Solidity:  v{SOLC_VERSION}")
    print(f"  ABI:       {len(abi)} entries")
    print(f"  Bytecode:  {len(bytecode)} hex chars")
    print(f"  Functions:")
    for item in abi:
        if item.get("type") == "function":
            inputs = ", ".join(f"{i['type']} {i['name']}" for i in item.get("inputs", []))
            print(f"    - {item['name']}({inputs})")
    print(f"  Events:")
    for item in abi:
        if item.get("type") == "event":
            print(f"    - {item['name']}")

    return abi, bytecode


if __name__ == "__main__":
    try:
        import solcx
    except ImportError:
        print("[ERROR] py-solc-x not installed. Run: pip install py-solc-x")
        sys.exit(1)

    install_solc()
    compile_contract()
    print("\n[DONE] Contract compiled successfully. Ready for deployment (Phase 10).")
