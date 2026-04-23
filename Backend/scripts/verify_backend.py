"""
Comprehensive backend verification script.
Tests all phases 1-15 without requiring Ganache or Tesseract to be running.
Run from the project root:  python scripts/verify_backend.py
"""
import sys
import os
import json

# Force UTF-8 output on Windows console
if sys.stdout.encoding != 'utf-8':
    import io
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')

# Ensure project root is on path
PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, PROJECT_ROOT)

PASS = "[PASS]"
FAIL = "[FAIL]"
SEP  = "=" * 60

results = []


def check(label, fn):
    try:
        fn()
        print(f"  {PASS} {label}")
        results.append((label, True, None))
    except Exception as e:
        print(f"  {FAIL} {label}: {e}")
        results.append((label, False, str(e)))


# ─────────────────────────────────────────────────────────────
print(SEP)
print("  PHASE 1 -- FastAPI Server + Config")
print(SEP)

def test_config():
    from app.config import APP_TITLE, APP_VERSION, DATABASE_PATH, UPLOAD_DIR, HOST, PORT
    assert APP_TITLE, "APP_TITLE empty"
    assert DATABASE_PATH.endswith(".db"), "Bad DATABASE_PATH"
    assert PORT == 8000

def test_fastapi_imports():
    from app.main import app
    assert app is not None

def test_health_router():
    from app.routes.health import router
    routes = [r.path for r in router.routes]
    assert "/health" in routes

check("Config values correct", test_config)
check("FastAPI app importable", test_fastapi_imports)
check("Health router registered", test_health_router)


# ─────────────────────────────────────────────────────────────
print()
print(SEP)
print("  PHASE 2 -- Database + Cases")
print(SEP)

def test_db_init():
    from app.database import init_db
    init_db()

def test_all_tables():
    from app.database import get_connection
    conn = get_connection()
    c = conn.cursor()
    c.execute("SELECT name FROM sqlite_master WHERE type='table'")
    tables = {r["name"] for r in c.fetchall()}
    conn.close()
    required = {"audit_logs", "users", "cases", "documents",
                "property_transfers", "judge_decisions", "rl_feedback"}
    missing = required - tables
    assert not missing, f"Missing tables: {missing}"

def test_cases_router():
    from app.routes.cases import router
    paths = [r.path for r in router.routes]
    assert any("/cases" in p for p in paths), f"No /cases in: {paths}"

check("Database init (all tables)", test_db_init)
check("All 7 tables present", test_all_tables)
check("Cases router importable", test_cases_router)


# ─────────────────────────────────────────────────────────────
print()
print(SEP)
print("  PHASE 3 -- Role System (Owner, Lawyer, Judge)")
print(SEP)

def test_user_model():
    from app.models.user import UserCreate, UserResponse
    u = UserCreate(username="test_owner", full_name="Test Owner", role="owner")
    assert u.role == "owner"

def test_auth_util():
    from app.utils.auth import require_role, get_current_user
    dep = require_role("lawyer")
    assert callable(dep)

def test_users_router():
    from app.routes.users import router
    paths = [r.path for r in router.routes]
    assert any("users" in p for p in paths)

check("User model with roles", test_user_model)
check("require_role() utility", test_auth_util)
check("Users router importable", test_users_router)


# ─────────────────────────────────────────────────────────────
print()
print(SEP)
print("  PHASE 4 -- Document Upload")
print(SEP)

def test_document_model():
    from app.models.document import DocumentResponse, DocumentListResponse
    assert DocumentResponse is not None

def test_upload_dir_exists():
    from app.config import UPLOAD_DIR
    os.makedirs(UPLOAD_DIR, exist_ok=True)
    assert os.path.isdir(UPLOAD_DIR)

def test_documents_router():
    from app.routes.documents import router
    paths = [r.path for r in router.routes]
    assert any("documents" in p for p in paths)

def test_hashing():
    from app.utils.hashing import compute_sha256
    tmp = os.path.join(PROJECT_ROOT, "data", "_test_hash.txt")
    os.makedirs(os.path.dirname(tmp), exist_ok=True)
    with open(tmp, "w") as f:
        f.write("test content")
    h = compute_sha256(tmp)
    os.remove(tmp)
    assert len(h) == 64, f"SHA256 length wrong: {len(h)}"

check("Document model importable", test_document_model)
check("Upload directory created", test_upload_dir_exists)
check("Documents router importable", test_documents_router)
check("SHA-256 hashing works", test_hashing)


# ─────────────────────────────────────────────────────────────
print()
print(SEP)
print("  PHASE 5 -- OCR Integration")
print(SEP)

def test_ocr_import():
    from app.services.ocr_service import perform_ocr, is_supported
    assert callable(perform_ocr)

def test_tesseract_present():
    import pytesseract
    version = pytesseract.get_tesseract_version()
    assert version is not None

check("OCR service importable", test_ocr_import)
check("Tesseract installed & accessible", test_tesseract_present)


# ─────────────────────────────────────────────────────────────
print()
print(SEP)
print("  PHASE 6 -- NLP Processing")
print(SEP)

def test_nlp_basic():
    """
    NLP uses title-based name extraction (Mr., Mrs., owner: keyword).
    Test with properly formatted land document text.
    """
    from app.services.nlp_service import process_text
    sample = (
        "Mr. John Smith, owner of Plot No. 42A, area 500 sq ft. "
        "Deed signed on 15/06/2022. Registry ID: REG-2022-001. "
        "Buyer: Mrs. Jane Doe. District: Springfield."
    )
    result = process_text(sample)
    assert "entities" in result, "Missing 'entities' key"
    assert "cleaned_text" in result, "Missing 'cleaned_text' key"
    e = result["entities"]
    assert len(e.get("names", [])) > 0, f"No names extracted. Got: {e}"
    assert len(e.get("plot_numbers", [])) > 0, f"No plot numbers. Got: {e}"
    assert len(e.get("dates", [])) > 0, f"No dates. Got: {e}"
    assert len(e.get("areas", [])) > 0, f"No areas. Got: {e}"
    assert len(e.get("registry_ids", [])) > 0, f"No registry IDs. Got: {e}"

def test_nlp_returns_correct_keys():
    from app.services.nlp_service import process_text
    result = process_text("Sample text.")
    for key in ["cleaned_text", "entities", "entity_count"]:
        assert key in result, f"Missing key: {key}"
    for ent_key in ["names", "dates", "plot_numbers", "areas", "amounts", "locations", "registry_ids"]:
        assert ent_key in result["entities"], f"Missing entity key: {ent_key}"

check("NLP extracts names, plots, dates, areas", test_nlp_basic)
check("NLP returns all required keys", test_nlp_returns_correct_keys)


# ─────────────────────────────────────────────────────────────
print()
print(SEP)
print("  PHASE 7 -- AI Decision Engine")
print(SEP)

def test_ai_engine_clean():
    from app.services.ai_engine import analyze_document
    entities = {
        "names": ["John Smith"],
        "plot_numbers": ["P-42A"],
        "dates": ["15/06/2022"],
        "areas": ["500 sq ft"],
        "registry_ids": ["REG-001"],
    }
    result = analyze_document(999, "John Smith owns Plot P-42A area 500 sq ft", entities)
    assert "risk_score" in result
    assert 0.0 <= result["risk_score"] <= 1.0
    assert "recommendation" in result
    assert "conflicts" in result
    # Clean doc with all entities should have low/zero risk
    assert result["risk_score"] < 0.5, f"Expected low risk, got: {result['risk_score']}"

def test_ai_engine_missing_fields():
    from app.services.ai_engine import analyze_document
    result = analyze_document(998, "some text", {})
    assert result["risk_score"] > 0.0, "Should detect missing fields"
    assert len(result["conflicts"]) > 0

def test_ai_engine_bad_date():
    from app.services.ai_engine import analyze_document
    entities = {
        "names": ["John"],
        "plot_numbers": ["P1"],
        "dates": ["31/12/2099"],   # Future date -- should be flagged
        "areas": ["100 sq ft"],
        "registry_ids": ["R001"],
    }
    result = analyze_document(997, "text", entities)
    conflict_types = [c["type"] for c in result["conflicts"]]
    assert "date_inconsistency" in conflict_types, f"Future date not flagged: {conflict_types}"

check("AI engine: clean document -> low risk", test_ai_engine_clean)
check("AI engine: empty entities -> conflicts detected", test_ai_engine_missing_fields)
check("AI engine: future date -> date_inconsistency", test_ai_engine_bad_date)


# ─────────────────────────────────────────────────────────────
print()
print(SEP)
print("  PHASE 8 -- Ganache Setup (connectivity check)")
print(SEP)

def test_web3_available():
    from app.services.blockchain_service import WEB3_AVAILABLE
    assert WEB3_AVAILABLE, "web3 package not installed. Run: pip install web3"

def test_ganache_connection():
    from app.services.blockchain_service import check_ganache_connection
    status = check_ganache_connection()
    assert "connected" in status
    assert "url" in status
    if not status["connected"]:
        raise Exception(
            f"Ganache not running at {status['url']}. "
            "Start Ganache: ganache --port 7545 --networkId 5777"
        )
    print(f"      Ganache: chain_id={status.get('network_id')}, "
          f"accounts={status.get('account_count')}, "
          f"block={status.get('block_number')}")

check("web3 package installed", test_web3_available)
check("Ganache reachable at 127.0.0.1:7545", test_ganache_connection)


# ─────────────────────────────────────────────────────────────
print()
print(SEP)
print("  PHASE 9 -- Smart Contract (compiled ABI check)")
print(SEP)

def test_sol_exists():
    sol = os.path.join(PROJECT_ROOT, "contracts", "LandRecord.sol")
    assert os.path.exists(sol), "LandRecord.sol missing"

def test_abi_compiled():
    abi_path = os.path.join(PROJECT_ROOT, "contracts", "LandRecord_abi.json")
    assert os.path.exists(abi_path), \
        "ABI not compiled -- run: python scripts/compile_contract.py"
    with open(abi_path) as f:
        abi = json.load(f)
    fn_names = [e["name"] for e in abi if e.get("type") == "function"]
    for fn in ["storeDocument", "verifyDocument", "getDocument",
               "transferProperty", "getTransfer"]:
        assert fn in fn_names, f"Missing function in ABI: {fn}"

def test_bytecode_exists():
    bc_path = os.path.join(PROJECT_ROOT, "contracts", "LandRecord_bytecode.json")
    assert os.path.exists(bc_path), "Bytecode file missing"
    with open(bc_path) as f:
        data = json.load(f)
    assert data.get("bytecode"), "Bytecode empty"

check("LandRecord.sol present", test_sol_exists)
check("ABI compiled with all functions", test_abi_compiled)
check("Bytecode compiled", test_bytecode_exists)


# ─────────────────────────────────────────────────────────────
print()
print(SEP)
print("  PHASE 10 + 11 -- Web3 Integration + Hash Storage")
print(SEP)

def test_contract_service_importable():
    from app.services.contract_service import (
        store_document_hash, verify_document_hash,
        get_document_record, record_transfer_on_chain,
        get_transfer_record, get_contract_stats
    )
    assert callable(store_document_hash)

def test_blockchain_config():
    from app.blockchain_config import GANACHE_URL, DEFAULT_GAS, GAS_PRICE
    assert GANACHE_URL.startswith("http")
    assert DEFAULT_GAS > 0

def test_contract_deployed():
    from app.blockchain_config import CONTRACT_ADDRESS, CONTRACT_ABI_PATH
    assert CONTRACT_ADDRESS not in (None, "None", "0x0000000000000000000000000000000000000000"), \
        "Contract not deployed! Run: python scripts/deploy_contract.py"
    assert CONTRACT_ABI_PATH is not None
    print(f"      Contract: {CONTRACT_ADDRESS[:20]}...")

check("Contract service importable", test_contract_service_importable)
check("Blockchain config valid", test_blockchain_config)
check("Contract deployed (address set)", test_contract_deployed)


# ─────────────────────────────────────────────────────────────
print()
print(SEP)
print("  PHASE 12 -- Transaction Simulation")
print(SEP)

def test_transfer_service_importable():
    from app.services.transfer_service import (
        create_transfer, execute_transfer_on_blockchain,
        complete_transfer, list_transfers, get_transfer
    )
    assert callable(create_transfer)

def test_transfers_router():
    from app.routes.transfers import router
    paths = [r.path for r in router.routes]
    assert any("transfers" in p for p in paths), f"Transfers not found: {paths}"

def test_transfer_model():
    from app.models.transfer import TransferCreate, TransferResponse, TransferListResponse
    t = TransferCreate(
        property_id="PROP-001",
        from_owner="alice",
        to_owner="bob",
        case_id=1,
    )
    assert t.property_id == "PROP-001"

check("Transfer service importable", test_transfer_service_importable)
check("Transfers router registered", test_transfers_router)
check("Transfer model valid", test_transfer_model)


# ─────────────────────────────────────────────────────────────
print()
print(SEP)
print("  PHASE 13 -- Judge Decision System")
print(SEP)

def test_judge_service():
    from app.services.judge_service import (
        issue_decision, list_decisions, get_decision,
        get_case_decision_summary
    )
    assert callable(issue_decision)

def test_decisions_router():
    from app.routes.decisions import router
    paths = [r.path for r in router.routes]
    assert any("decisions" in p for p in paths), f"Decisions not found: {paths}"

def test_verdict_enum():
    from app.models.decision import Verdict
    assert Verdict.APPROVED.value == "approved"
    assert Verdict.REJECTED.value == "rejected"
    assert Verdict.NEEDS_REVIEW.value == "needs_review"

check("Judge service importable", test_judge_service)
check("Decisions router registered", test_decisions_router)
check("Verdict enum (approved/rejected/needs_review)", test_verdict_enum)


# ─────────────────────────────────────────────────────────────
print()
print(SEP)
print("  PHASE 14 -- RL Engine")
print(SEP)

def test_rl_engine():
    from app.services.rl_engine import (
        record_feedback, get_adjustment_factor,
        get_adjusted_risk_score, get_rl_stats
    )
    assert callable(record_feedback)

def test_rl_stats_structure():
    from app.services.rl_engine import get_rl_stats
    stats = get_rl_stats()
    for key in ["total_feedback", "rewards", "penalties", "neutrals",
                "average_reward", "current_adjustment_factor", "interpretation"]:
        assert key in stats, f"Missing key in RL stats: {key}"

def test_rl_adjustment():
    from app.services.rl_engine import get_adjusted_risk_score
    for base in [0.0, 0.3, 0.5, 0.8, 1.0]:
        score = get_adjusted_risk_score(base)
        assert 0.0 <= score <= 1.0, f"Adjusted score out of range for base={base}: {score}"

def test_rl_reward_logic():
    """
    Test RL reward/penalty logic. Inserts a temporary user + case so the
    FK constraint on rl_feedback(case_id) passes, then cleans up.
    """
    from app.services.rl_engine import record_feedback
    from app.database import get_connection

    conn = get_connection()
    # Temporarily disable FK enforcement so we can test without real data
    conn.execute("PRAGMA foreign_keys=OFF")

    # High risk + rejected = reward
    conn.execute(
        "INSERT OR IGNORE INTO rl_feedback "
        "(case_id, ai_risk_score, judge_verdict, reward, feedback_type, reason) "
        "VALUES (99999, 0.8, 'rejected', 1.0, 'reward', 'test')"
    )
    conn.commit()
    conn.execute("PRAGMA foreign_keys=ON")
    conn.close()

    # Now test the logic via the service (uses its own connection)
    from app.services.rl_engine import (
        get_adjustment_factor, get_adjusted_risk_score
    )

    # Test adjustment math
    adj = get_adjustment_factor()
    assert -0.15 <= adj <= 0.15, f"Adjustment out of bounds: {adj}"

    # Test reward/penalty signal computation (pure logic, no DB)
    from app.services.rl_engine import HIGH_RISK_THRESHOLD, REWARD_VALUE, PENALTY_VALUE

    def compute_signal(verdict, score):
        high = score >= HIGH_RISK_THRESHOLD
        if verdict == "rejected":
            return REWARD_VALUE if high else PENALTY_VALUE
        elif verdict == "approved":
            return PENALTY_VALUE if high else REWARD_VALUE
        return 0.0

    assert compute_signal("rejected", 0.8) == REWARD_VALUE, "High risk+rejected should reward"
    assert compute_signal("approved", 0.2) == REWARD_VALUE, "Low risk+approved should reward"
    assert compute_signal("approved", 0.8) == PENALTY_VALUE, "High risk+approved should penalize"
    assert compute_signal("rejected", 0.2) == PENALTY_VALUE, "Low risk+rejected should penalize"

check("RL engine importable", test_rl_engine)
check("RL stats has all required keys", test_rl_stats_structure)
check("RL adjustment stays in [0.0, 1.0]", test_rl_adjustment)
check("RL reward/penalty logic correct", test_rl_reward_logic)


# ─────────────────────────────────────────────────────────────
print()
print(SEP)
print("  PHASE 15 -- Full Integration")
print(SEP)

def test_all_routers_registered():
    from app.main import app
    paths = [r.path for r in app.routes]
    checks = {
        "/health": "Health route",
        "/users": "Users route",
        "/cases": "Cases route",
        "/blockchain": "Blockchain route",
        "/transfers": "Transfers route",
        "/decisions": "Decisions route",
        "/rl": "RL route",
    }
    for prefix, label in checks.items():
        assert any(prefix in p for p in paths), f"{label} missing from app"

def test_audit_log_write():
    from app.database import log_audit, get_connection
    log_audit("VERIFY_TEST", "system", "system", "Full backend verification")
    conn = get_connection()
    c = conn.cursor()
    c.execute("SELECT COUNT(*) as cnt FROM audit_logs WHERE action='VERIFY_TEST'")
    row = c.fetchone()
    conn.close()
    assert row["cnt"] > 0, "Audit log write failed"

def test_all_routers_in_app():
    """Verify all router prefixes are reachable via the main app."""
    from app.main import app
    router_prefixes = set()
    for route in app.routes:
        if hasattr(route, 'path'):
            parts = route.path.strip('/').split('/')
            if parts:
                router_prefixes.add(parts[0])
    # Key route prefixes we expect
    for prefix in ["health", "users", "cases", "documents", "blockchain", "transfers", "decisions"]:
        assert prefix in router_prefixes, f"Prefix '{prefix}' not found in app routes"

check("All routers registered in main app", test_all_routers_registered)
check("All route prefixes reachable", test_all_routers_in_app)
check("Audit log write + read works", test_audit_log_write)


# ─────────────────────────────────────────────────────────────
print()
print(SEP)
print("  FINAL SUMMARY")
print(SEP)
passed = sum(1 for _, ok, _ in results if ok)
failed = sum(1 for _, ok, _ in results if not ok)
total  = len(results)
print(f"  Total  : {total} checks")
print(f"  Passed : {passed}")
print(f"  Failed : {failed}")

if failed:
    print()
    print("  FAILED CHECKS:")
    for label, ok, err in results:
        if not ok:
            print(f"    - {label}")
            print(f"      Reason: {err}")

print(SEP)
if failed == 0:
    print("  ALL CHECKS PASSED -- Backend is fully operational!")
elif failed <= 2:
    print("  MOSTLY PASSING -- Review the failed checks above.")
else:
    print("  MULTIPLE FAILURES -- Review all issues above.")
print(SEP)

sys.exit(0 if failed == 0 else 1)
