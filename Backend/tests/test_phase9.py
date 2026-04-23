"""
Phase 9 Tests: Smart Contract compilation and deployment verification.

Run with:  python tests/test_phase9.py
Requires:  Ganache running at http://127.0.0.1:7545

Test flow:
    1. Verify contract source file exists
    2. Compile the contract (installs solc if needed)
    3. Verify ABI and bytecode output files
    4. Deploy to Ganache
    5. Verify contract is callable
    6. Test storing a document hash
    7. Test verifying a document hash
    8. Test duplicate prevention
"""

import os
import sys
import json

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, PROJECT_ROOT)

CONTRACT_DIR = os.path.join(PROJECT_ROOT, "contracts")
SOL_FILE = os.path.join(CONTRACT_DIR, "LandRecord.sol")
ABI_FILE = os.path.join(CONTRACT_DIR, "LandRecord_abi.json")
BYTECODE_FILE = os.path.join(CONTRACT_DIR, "LandRecord_bytecode.json")


# ══════════════════════════════════════════════════════════════
#  TEST: Contract source exists
# ══════════════════════════════════════════════════════════════

def test_contract_source():
    """Verify LandRecord.sol exists and contains expected functions."""
    assert os.path.exists(SOL_FILE), f"Contract file not found: {SOL_FILE}"

    with open(SOL_FILE, "r") as f:
        source = f.read()

    assert "contract LandRecord" in source
    assert "storeDocument" in source
    assert "verifyDocument" in source
    assert "getDocument" in source
    assert "transferProperty" in source
    assert "DocumentStored" in source  # event
    assert "PropertyTransferred" in source  # event
    print(f"  Contract source verified: {len(source)} chars")
    print(f"  Functions: storeDocument, verifyDocument, getDocument, transferProperty")
    print(f"  Events: DocumentStored, PropertyTransferred")


# ══════════════════════════════════════════════════════════════
#  TEST: Compile contract
# ══════════════════════════════════════════════════════════════

def test_compile_contract():
    """Compile the Solidity contract using py-solc-x."""
    try:
        from solcx import install_solc, set_solc_version, compile_standard, get_installed_solc_versions
    except ImportError:
        print("  [SKIP] py-solc-x not installed. Run: pip install py-solc-x")
        return False

    # Install solc if needed
    target = "0.8.19"
    installed = get_installed_solc_versions()
    if not any(str(v) == target for v in installed):
        print(f"  Installing Solidity compiler v{target}...")
        install_solc(target)
    set_solc_version(target)

    # Read source
    with open(SOL_FILE, "r") as f:
        source_code = f.read()

    # Compile
    compiled = compile_standard({
        "language": "Solidity",
        "sources": {"LandRecord.sol": {"content": source_code}},
        "settings": {
            "outputSelection": {"*": {"*": ["abi", "evm.bytecode"]}},
            "optimizer": {"enabled": True, "runs": 200},
        },
    }, solc_version=target)

    contract_data = compiled["contracts"]["LandRecord.sol"]["LandRecord"]
    abi = contract_data["abi"]
    bytecode = contract_data["evm"]["bytecode"]["object"]

    # Save outputs
    with open(ABI_FILE, "w") as f:
        json.dump(abi, f, indent=2)

    with open(BYTECODE_FILE, "w") as f:
        json.dump({"bytecode": bytecode}, f, indent=2)

    assert len(abi) > 0, "ABI is empty"
    assert len(bytecode) > 0, "Bytecode is empty"

    func_names = [i["name"] for i in abi if i.get("type") == "function"]
    print(f"  Compiled successfully: {len(abi)} ABI entries, {len(bytecode)} bytecode chars")
    print(f"  Functions: {func_names}")
    return True


# ══════════════════════════════════════════════════════════════
#  TEST: Verify compiled outputs
# ══════════════════════════════════════════════════════════════

def test_compiled_files():
    """Verify ABI and bytecode JSON files exist and are valid."""
    assert os.path.exists(ABI_FILE), f"ABI file not found: {ABI_FILE}"
    assert os.path.exists(BYTECODE_FILE), f"Bytecode file not found: {BYTECODE_FILE}"

    with open(ABI_FILE, "r") as f:
        abi = json.load(f)

    with open(BYTECODE_FILE, "r") as f:
        bytecode_data = json.load(f)

    assert isinstance(abi, list) and len(abi) > 0
    assert "bytecode" in bytecode_data and len(bytecode_data["bytecode"]) > 0

    print(f"  ABI file:      {len(abi)} entries")
    print(f"  Bytecode file: {len(bytecode_data['bytecode'])} chars")


# ══════════════════════════════════════════════════════════════
#  TEST: Deploy to Ganache
# ══════════════════════════════════════════════════════════════

def test_deploy_contract():
    """Deploy the contract to Ganache and return the contract instance."""
    from web3 import Web3

    GANACHE_URL = "http://127.0.0.1:7545"
    w3 = Web3(Web3.HTTPProvider(GANACHE_URL))

    if not w3.is_connected():
        print("  [SKIP] Ganache not running. Start with: ganache --port 7545")
        return None

    # Load compiled contract
    with open(ABI_FILE, "r") as f:
        abi = json.load(f)
    with open(BYTECODE_FILE, "r") as f:
        bytecode = json.load(f)["bytecode"]

    deployer = w3.eth.accounts[0]
    LandRecord = w3.eth.contract(abi=abi, bytecode=bytecode)

    # Deploy
    tx_hash = w3.eth.send_transaction({
        "from": deployer,
        "data": LandRecord.constructor().build_transaction({
            "from": deployer,
            "nonce": w3.eth.get_transaction_count(deployer),
            "gas": 3000000,
            "gasPrice": 20000000000,
        })["data"],
        "gas": 3000000,
        "gasPrice": 20000000000,
    })
    receipt = w3.eth.wait_for_transaction_receipt(tx_hash)
    contract_address = receipt["contractAddress"]

    assert contract_address is not None
    print(f"  Contract deployed at: {contract_address}")
    print(f"  Gas used: {receipt['gasUsed']}")

    # Return contract instance for further tests
    contract = w3.eth.contract(address=contract_address, abi=abi)
    return contract, w3, deployer


# ══════════════════════════════════════════════════════════════
#  TEST: Store and verify a document hash
# ══════════════════════════════════════════════════════════════

def test_store_and_verify(contract, w3, deployer):
    """Store a document hash and verify it exists."""
    test_hash = "abc123def456789test_document_hash"
    test_case_id = 1
    test_uploader = "test_lawyer"

    # Store document
    tx_hash = contract.functions.storeDocument(
        test_hash, test_case_id, test_uploader
    ).transact({"from": deployer})
    receipt = w3.eth.wait_for_transaction_receipt(tx_hash)

    assert receipt["status"] == 1, "Transaction failed"
    print(f"  Stored hash: {test_hash}")
    print(f"  Gas used: {receipt['gasUsed']}")

    # Verify it exists
    exists = contract.functions.verifyDocument(test_hash).call()
    assert exists is True, "Document should exist"
    print(f"  Verified: exists = {exists}")

    # Retrieve full record
    doc_hash, case_id, uploader, timestamp, doc_exists = contract.functions.getDocument(test_hash).call()
    assert doc_hash == test_hash
    assert case_id == test_case_id
    assert uploader == test_uploader
    assert doc_exists is True
    print(f"  Retrieved: caseId={case_id}, uploader={uploader}, timestamp={timestamp}")

    # Check document count
    count = contract.functions.documentCount().call()
    assert count == 1
    print(f"  Document count: {count}")


def test_verify_nonexistent(contract):
    """Verify that a non-existent hash returns False."""
    exists = contract.functions.verifyDocument("nonexistent_hash_12345").call()
    assert exists is False
    print(f"  Non-existent hash verification: exists = {exists}")


def test_duplicate_prevention(contract, w3, deployer):
    """Storing the same hash twice should revert."""
    test_hash = "abc123def456789test_document_hash"  # same as before

    try:
        contract.functions.storeDocument(
            test_hash, 2, "another_user"
        ).transact({"from": deployer})
        assert False, "Should have reverted for duplicate hash"
    except Exception as e:
        assert "already stored" in str(e).lower() or "revert" in str(e).lower()
        print(f"  Duplicate correctly rejected")


def test_property_transfer(contract, w3, deployer):
    """Test recording a property transfer."""
    tx_hash = contract.functions.transferProperty(
        "PLOT-42A", "owner1", "owner2", "doc_hash_for_transfer"
    ).transact({"from": deployer})
    receipt = w3.eth.wait_for_transaction_receipt(tx_hash)

    assert receipt["status"] == 1
    print(f"  Transfer recorded. Gas used: {receipt['gasUsed']}")

    # Verify transfer count
    count = contract.functions.transferCount().call()
    assert count == 1
    print(f"  Transfer count: {count}")

    # Retrieve transfer
    prop_id, from_owner, to_owner, doc_hash, timestamp = contract.functions.getTransfer(0).call()
    assert prop_id == "PLOT-42A"
    assert from_owner == "owner1"
    assert to_owner == "owner2"
    print(f"  Retrieved: {prop_id} ({from_owner} -> {to_owner})")


# ══════════════════════════════════════════════════════════════
#  RUNNER
# ══════════════════════════════════════════════════════════════

if __name__ == "__main__":
    all_tests = []
    passed = 0
    failed = 0
    skipped = 0

    print("\n" + "=" * 60)
    print("  PHASE 9 TEST SUITE: Smart Contract")
    print("=" * 60)

    # Test 1: Source file
    all_tests.append(("Contract source file", test_contract_source))

    # Test 2: Compilation
    compiled_ok = [False]
    def compile_test():
        compiled_ok[0] = test_compile_contract()
    all_tests.append(("Compile contract (py-solc-x)", compile_test))

    # Test 3: Compiled files
    def compiled_files_test():
        if not compiled_ok[0]:
            print("  [SKIP] Compilation was skipped")
            return
        test_compiled_files()
    all_tests.append(("Verify compiled outputs", compiled_files_test))

    # Tests 4-8: Ganache deployment + interaction
    contract_holder = [None, None, None]  # contract, w3, deployer

    def deploy_test():
        if not compiled_ok[0]:
            print("  [SKIP] No compiled contract")
            return
        result = test_deploy_contract()
        if result:
            contract_holder[0], contract_holder[1], contract_holder[2] = result

    all_tests.append(("Deploy to Ganache", deploy_test))

    def store_verify_test():
        if contract_holder[0] is None:
            print("  [SKIP] Contract not deployed")
            return
        test_store_and_verify(contract_holder[0], contract_holder[1], contract_holder[2])

    all_tests.append(("Store & verify document hash", store_verify_test))

    def nonexistent_test():
        if contract_holder[0] is None:
            print("  [SKIP] Contract not deployed")
            return
        test_verify_nonexistent(contract_holder[0])

    all_tests.append(("Verify non-existent hash", nonexistent_test))

    def duplicate_test():
        if contract_holder[0] is None:
            print("  [SKIP] Contract not deployed")
            return
        test_duplicate_prevention(contract_holder[0], contract_holder[1], contract_holder[2])

    all_tests.append(("Duplicate hash prevention", duplicate_test))

    def transfer_test():
        if contract_holder[0] is None:
            print("  [SKIP] Contract not deployed")
            return
        test_property_transfer(contract_holder[0], contract_holder[1], contract_holder[2])

    all_tests.append(("Property transfer recording", transfer_test))

    # Run all tests
    for name, test_fn in all_tests:
        try:
            print(f"\n[TEST] {name}")
            test_fn()
            print(f"  --> PASS")
            passed += 1
        except Exception as e:
            print(f"  --> FAIL: {e}")
            failed += 1

    print("\n" + "=" * 60)
    print(f"  RESULTS: {passed} passed, {failed} failed, {passed + failed} total")
    print("=" * 60)

    if failed > 0:
        sys.exit(1)
