"""
End-to-end live API test for all 15 phases.
Run with the server already started: python run.py
Usage: python scripts/e2e_live_test.py
"""
import sys
import os
import io
import json
import requests

# Fix Windows encoding
if sys.stdout.encoding != 'utf-8':
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')

BASE = "http://127.0.0.1:8000"
PASS = "[PASS]"
FAIL = "[FAIL]"
SEP = "=" * 60
results = []

# Test image path
PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TEST_IMG = os.path.join(PROJECT_ROOT, "tests", "test_land_doc.png")


def check(label, fn):
    try:
        fn()
        print(f"  {PASS} {label}")
        results.append((label, True, None))
    except Exception as e:
        print(f"  {FAIL} {label}: {e}")
        results.append((label, False, str(e)))


# ── PHASE 1: Health Check ────────────────────────────────────
print(SEP)
print("  PHASE 1 -- Server Health")
print(SEP)


def test_root():
    r = requests.get(f"{BASE}/")
    assert r.status_code == 200, f"Status {r.status_code}"
    d = r.json()
    assert "message" in d
    assert "version" in d


def test_health():
    r = requests.get(f"{BASE}/health")
    assert r.status_code == 200
    d = r.json()
    assert d["status"] == "ok", f"Status: {d['status']}, error: {d.get('error')}"
    assert d["database"] == "healthy"


check("Root endpoint /", test_root)
check("Health check /health", test_health)

# ── PHASE 3: Users ───────────────────────────────────────────
print(f"\n{SEP}")
print("  PHASE 3 -- User Registration")
print(SEP)

created_users = {}


def test_register_owner():
    r = requests.post(f"{BASE}/users", json={
        "username": "e2e_owner",
        "full_name": "E2E Test Owner",
        "role": "owner",
    })
    assert r.status_code == 201, f"Status {r.status_code}: {r.text}"
    created_users["owner"] = r.json()


def test_register_buyer():
    """Register a second owner to act as buyer in transfers."""
    r = requests.post(f"{BASE}/users", json={
        "username": "e2e_buyer",
        "full_name": "E2E Test Buyer",
        "role": "owner",
    })
    assert r.status_code == 201, f"Status {r.status_code}: {r.text}"
    created_users["buyer"] = r.json()


def test_register_lawyer():
    r = requests.post(f"{BASE}/users", json={
        "username": "e2e_lawyer",
        "full_name": "E2E Test Lawyer",
        "role": "lawyer",
    })
    assert r.status_code == 201, f"Status {r.status_code}: {r.text}"
    created_users["lawyer"] = r.json()


def test_register_judge():
    r = requests.post(f"{BASE}/users", json={
        "username": "e2e_judge",
        "full_name": "E2E Test Judge",
        "role": "judge",
    })
    assert r.status_code == 201, f"Status {r.status_code}: {r.text}"
    created_users["judge"] = r.json()


def test_list_users():
    r = requests.get(f"{BASE}/users")
    assert r.status_code == 200
    d = r.json()
    assert d["total"] >= 3


def test_get_user():
    r = requests.get(f"{BASE}/users/e2e_owner")
    assert r.status_code == 200
    assert r.json()["role"] == "owner"


check("Register owner", test_register_owner)
check("Register buyer", test_register_buyer)
check("Register lawyer", test_register_lawyer)
check("Register judge", test_register_judge)
check("List users", test_list_users)
check("Get single user", test_get_user)

# ── PHASE 2: Cases ───────────────────────────────────────────
print(f"\n{SEP}")
print("  PHASE 2 -- Case Management")
print(SEP)

case_data = {}


def test_create_case():
    r = requests.post(f"{BASE}/cases", json={
        "title": "E2E Land Verification Test - Plot 99X",
        "description": "End-to-end test case for verifying ownership of Plot 99X in District 5.",
        "property_id": "PLOT-99X-D5",
        "owner_username": "e2e_owner",
    }, headers={"X-Username": "e2e_owner"})
    assert r.status_code == 201, f"Status {r.status_code}: {r.text}"
    case_data["case"] = r.json()
    case_data["case_id"] = r.json()["id"]


def test_list_cases():
    r = requests.get(f"{BASE}/cases")
    assert r.status_code == 200
    assert r.json()["total"] >= 1


def test_get_case():
    r = requests.get(f"{BASE}/cases/{case_data['case_id']}")
    assert r.status_code == 200
    assert r.json()["property_id"] == "PLOT-99X-D5"


def test_assign_lawyer():
    r = requests.post(
        f"{BASE}/cases/{case_data['case_id']}/assign-lawyer?lawyer_username=e2e_lawyer",
        headers={"X-Username": "e2e_owner"},
    )
    assert r.status_code == 200, f"Status {r.status_code}: {r.text}"
    assert r.json()["assigned_lawyer"] == "e2e_lawyer"


def test_assign_judge():
    r = requests.post(
        f"{BASE}/cases/{case_data['case_id']}/assign-judge?judge_username=e2e_judge",
        headers={"X-Username": "e2e_owner"},
    )
    assert r.status_code == 200, f"Status {r.status_code}: {r.text}"
    assert r.json()["assigned_judge"] == "e2e_judge"


check("Create case", test_create_case)
check("List cases", test_list_cases)
check("Get single case", test_get_case)
check("Assign lawyer to case", test_assign_lawyer)
check("Assign judge to case", test_assign_judge)

# ── PHASE 4: Document Upload ─────────────────────────────────
print(f"\n{SEP}")
print("  PHASE 4 -- Document Upload")
print(SEP)

doc_data = {}


def test_upload_document():
    if not os.path.exists(TEST_IMG):
        # Create a simple test image if it doesn't exist
        from PIL import Image, ImageDraw, ImageFont
        img = Image.new("RGB", (800, 400), "white")
        draw = ImageDraw.Draw(img)
        text = (
            "LAND OWNERSHIP DOCUMENT\n"
            "Owner: Mr. John Smith\n"
            "Plot No. 99X\n"
            "Area: 500 sq ft\n"
            "Date: 15/06/2022\n"
            "District: Springfield\n"
            "Registry ID: REG-2022-099\n"
            "Buyer: Mrs. Jane Doe"
        )
        draw.text((50, 50), text, fill="black")
        img.save(TEST_IMG)

    with open(TEST_IMG, "rb") as f:
        r = requests.post(
            f"{BASE}/cases/{case_data['case_id']}/documents",
            files={"file": ("test_land_doc.png", f, "image/png")},
            headers={"X-Username": "e2e_lawyer"},
        )
    assert r.status_code == 201, f"Status {r.status_code}: {r.text}"
    doc_data["doc"] = r.json()
    doc_data["doc_id"] = r.json()["id"]
    doc_data["sha256_hash"] = r.json()["sha256_hash"]
    assert doc_data["sha256_hash"] is not None, "SHA-256 hash should be computed"


def test_list_documents():
    r = requests.get(f"{BASE}/cases/{case_data['case_id']}/documents")
    assert r.status_code == 200
    assert r.json()["total"] >= 1


def test_get_document():
    r = requests.get(f"{BASE}/documents/{doc_data['doc_id']}")
    assert r.status_code == 200
    assert r.json()["status"] == "uploaded"


check("Upload document (lawyer)", test_upload_document)
check("List case documents", test_list_documents)
check("Get single document", test_get_document)

# ── PHASE 5: OCR ─────────────────────────────────────────────
print(f"\n{SEP}")
print("  PHASE 5 -- OCR Processing")
print(SEP)


def test_run_ocr():
    r = requests.post(
        f"{BASE}/documents/{doc_data['doc_id']}/ocr",
        headers={"X-Username": "e2e_lawyer"},
    )
    assert r.status_code == 200, f"Status {r.status_code}: {r.text}"
    d = r.json()
    assert d["status"] == "ocr_done"
    assert d["extracted_text_length"] > 0, "OCR should extract some text"
    doc_data["ocr_length"] = d["extracted_text_length"]
    print(f"      Extracted {d['extracted_text_length']} characters")


check("Run OCR on document", test_run_ocr)

# ── PHASE 6: NLP ─────────────────────────────────────────────
print(f"\n{SEP}")
print("  PHASE 6 -- NLP Entity Extraction")
print(SEP)


def test_run_nlp():
    r = requests.post(
        f"{BASE}/documents/{doc_data['doc_id']}/nlp",
        headers={"X-Username": "e2e_lawyer"},
    )
    assert r.status_code == 200, f"Status {r.status_code}: {r.text}"
    d = r.json()
    assert d["status"] == "nlp_done"
    entities = d["entities"]
    print(f"      Entities: names={len(entities.get('names', []))}, "
          f"dates={len(entities.get('dates', []))}, "
          f"plots={len(entities.get('plot_numbers', []))}")


check("Run NLP on document", test_run_nlp)

# ── PHASE 7: AI Analysis ─────────────────────────────────────
print(f"\n{SEP}")
print("  PHASE 7 -- AI Decision Engine")
print(SEP)


def test_run_ai():
    r = requests.post(
        f"{BASE}/documents/{doc_data['doc_id']}/analyze",
        headers={"X-Username": "e2e_lawyer"},
    )
    assert r.status_code == 200, f"Status {r.status_code}: {r.text}"
    d = r.json()
    assert "risk_score" in d
    assert 0.0 <= d["risk_score"] <= 1.0
    assert "recommendation" in d
    doc_data["risk_score"] = d["risk_score"]
    print(f"      Risk score: {d['risk_score']}, Conflicts: {len(d['conflicts'])}")
    print(f"      Recommendation: {d['recommendation'][:80]}...")


check("Run AI analysis on document", test_run_ai)

# ── PHASE 8 + 10: Blockchain ─────────────────────────────────
print(f"\n{SEP}")
print("  PHASE 8/10 -- Blockchain Connectivity + Contract")
print(SEP)


def test_blockchain_status():
    r = requests.get(f"{BASE}/blockchain/status")
    assert r.status_code == 200
    d = r.json()
    assert d["connected"] is True, f"Ganache not connected: {d.get('error')}"
    print(f"      Connected to Ganache, block={d['block_number']}")


def test_blockchain_accounts():
    r = requests.get(f"{BASE}/blockchain/accounts")
    assert r.status_code == 200
    d = r.json()
    assert d["total"] >= 2
    print(f"      {d['total']} accounts available")


def test_contract_stats():
    r = requests.get(f"{BASE}/blockchain/stats")
    assert r.status_code == 200
    d = r.json()
    assert "document_count" in d
    assert "transfer_count" in d
    print(f"      Docs on-chain: {d['document_count']}, Transfers: {d['transfer_count']}")


check("Blockchain status (Ganache connected)", test_blockchain_status)
check("List blockchain accounts", test_blockchain_accounts)
check("Contract stats", test_contract_stats)

# ── PHASE 11: Hash Storage ───────────────────────────────────
print(f"\n{SEP}")
print("  PHASE 11 -- Store Document Hash on Blockchain")
print(SEP)

blockchain_data = {}


def test_store_hash():
    r = requests.post(f"{BASE}/blockchain/store-hash", json={
        "document_hash": doc_data["sha256_hash"],
        "case_id": case_data["case_id"],
        "uploader": "e2e_lawyer",
    }, headers={"X-Username": "e2e_lawyer"})
    assert r.status_code == 200, f"Status {r.status_code}: {r.text}"
    d = r.json()
    assert d["success"] is True
    blockchain_data["tx_hash"] = d["tx_hash"]
    print(f"      tx_hash: {d['tx_hash'][:20]}...")
    print(f"      block: {d['block_number']}, gas: {d['gas_used']}")


def test_verify_hash():
    r = requests.get(f"{BASE}/blockchain/verify/{doc_data['sha256_hash']}")
    assert r.status_code == 200
    d = r.json()
    assert d["exists_on_chain"] is True, "Hash should exist on-chain"
    print(f"      Hash verified on blockchain!")


def test_get_record():
    r = requests.get(f"{BASE}/blockchain/record/{doc_data['sha256_hash']}")
    assert r.status_code == 200
    d = r.json()
    assert d["exists"] is True
    assert d["uploader"] == "e2e_lawyer"


check("Store document hash on blockchain", test_store_hash)
check("Verify hash exists on-chain", test_verify_hash)
check("Get on-chain record", test_get_record)

# ── PHASE 13: Judge Decision ─────────────────────────────────
print(f"\n{SEP}")
print("  PHASE 13 -- Judge Decision")
print(SEP)

decision_data = {}


def test_judge_approve():
    r = requests.post(f"{BASE}/decisions", json={
        "case_id": case_data["case_id"],
        "verdict": "approved",
        "reasoning": "All documents verified. OCR extraction complete. NLP entities match. "
                     "AI risk score is acceptable. No conflicts detected. Approving transfer.",
    }, headers={"X-Username": "e2e_judge"})
    assert r.status_code == 201, f"Status {r.status_code}: {r.text}"
    d = r.json()
    assert d["verdict"] == "approved"
    decision_data["decision_id"] = d["id"]
    print(f"      Decision #{d['id']}: {d['verdict'].upper()}")


def test_list_decisions():
    r = requests.get(f"{BASE}/decisions")
    assert r.status_code == 200
    assert r.json()["total"] >= 1


def test_case_decision_summary():
    r = requests.get(f"{BASE}/decisions/case/{case_data['case_id']}/summary")
    assert r.status_code == 200
    d = r.json()
    assert d["total_decisions"] >= 1
    print(f"      Verdict counts: {d['verdict_counts']}")


check("Judge approves case", test_judge_approve)
check("List decisions", test_list_decisions)
check("Case decision summary", test_case_decision_summary)

# ── PHASE 14: RL Feedback ────────────────────────────────────
print(f"\n{SEP}")
print("  PHASE 14 -- RL Feedback Engine")
print(SEP)


def test_rl_stats():
    r = requests.get(f"{BASE}/rl/stats")
    assert r.status_code == 200
    d = r.json()
    assert "total_feedback" in d
    assert d["total_feedback"] >= 1, "RL feedback should have been triggered by judge decision"
    print(f"      Total feedback: {d['total_feedback']}, "
          f"Rewards: {d['rewards']}, Penalties: {d['penalties']}")
    print(f"      Adjustment: {d['current_adjustment_factor']}")
    print(f"      Interpretation: {d['interpretation']}")


def test_rl_adjusted_score():
    r = requests.get(f"{BASE}/rl/adjusted-score?base_score=0.5")
    assert r.status_code == 200
    d = r.json()
    assert "adjusted_score" in d
    assert 0.0 <= d["adjusted_score"] <= 1.0
    print(f"      Base: {d['base_score']} -> Adjusted: {d['adjusted_score']}")


check("RL feedback stats", test_rl_stats)
check("RL adjusted risk score", test_rl_adjusted_score)

# ── PHASE 12: Property Transfer ──────────────────────────────
print(f"\n{SEP}")
print("  PHASE 12 -- Property Transfer Simulation")
print(SEP)

transfer_data = {}


def test_create_transfer():
    # Case should be approved now
    r = requests.get(f"{BASE}/cases/{case_data['case_id']}")
    case = r.json()
    assert case["status"] == "approved", f"Case status: {case['status']}, expected 'approved'"

    r = requests.post(f"{BASE}/transfers", json={
        "property_id": "PLOT-99X-D5",
        "from_owner": "e2e_owner",
        "to_owner": "e2e_buyer",
        "case_id": case_data["case_id"],
        "document_hash": doc_data["sha256_hash"],
    }, headers={"X-Username": "e2e_owner"})
    assert r.status_code == 201, f"Status {r.status_code}: {r.text}"
    transfer_data["transfer"] = r.json()
    transfer_data["transfer_id"] = r.json()["id"]
    assert r.json()["status"] == "pending"
    print(f"      Transfer #{r.json()['id']} created (pending)")


def test_execute_transfer():
    r = requests.post(
        f"{BASE}/transfers/{transfer_data['transfer_id']}/execute",
        headers={"X-Username": "e2e_owner"},
    )
    assert r.status_code == 200, f"Status {r.status_code}: {r.text}"
    d = r.json()
    assert "tx_hash" in d
    print(f"      Blockchain tx: {d['tx_hash'][:20]}...")
    print(f"      Block: {d['block_number']}, Gas: {d['gas_used']}")


def test_complete_transfer():
    r = requests.post(
        f"{BASE}/transfers/{transfer_data['transfer_id']}/complete",
        headers={"X-Username": "e2e_owner"},
    )
    assert r.status_code == 200, f"Status {r.status_code}: {r.text}"
    assert r.json()["status"] == "completed"
    print(f"      Transfer completed! New owner: {r.json()['to_owner']}")


def test_list_transfers():
    r = requests.get(f"{BASE}/transfers")
    assert r.status_code == 200
    assert r.json()["total"] >= 1


check("Create property transfer", test_create_transfer)
check("Execute transfer on blockchain", test_execute_transfer)
check("Complete transfer", test_complete_transfer)
check("List transfers", test_list_transfers)

# ── PHASE 15: Audit Trail ────────────────────────────────────
print(f"\n{SEP}")
print("  PHASE 15 -- Audit Logs + Final Verification")
print(SEP)


def test_audit_logs():
    r = requests.get(f"{BASE}/audit-logs?limit=100")
    assert r.status_code == 200
    d = r.json()
    assert d["total"] >= 5, f"Expected many audit logs, got {d['total']}"
    actions = [log["action"] for log in d["logs"]]
    print(f"      Total audit entries: {d['total']}")
    print(f"      Actions: {', '.join(set(actions))}")


def test_final_contract_stats():
    r = requests.get(f"{BASE}/blockchain/stats")
    assert r.status_code == 200
    d = r.json()
    assert d["document_count"] >= 1, "Should have stored at least 1 doc hash"
    assert d["transfer_count"] >= 1, "Should have at least 1 transfer"
    print(f"      On-chain docs: {d['document_count']}, transfers: {d['transfer_count']}")


def test_case_ownership_updated():
    r = requests.get(f"{BASE}/cases/{case_data['case_id']}")
    assert r.status_code == 200
    case = r.json()
    assert case["owner_username"] == "e2e_buyer", \
        f"Owner should be 'e2e_buyer', got '{case['owner_username']}'"
    print(f"      Case #{case['id']} owner updated to: {case['owner_username']}")


check("Audit trail populated", test_audit_logs)
check("Final blockchain stats", test_final_contract_stats)
check("Case ownership transferred", test_case_ownership_updated)

# ── SUMMARY ──────────────────────────────────────────────────
print(f"\n{SEP}")
print("  FINAL SUMMARY -- End-to-End Live API Test")
print(SEP)
passed = sum(1 for _, ok, _ in results if ok)
failed = sum(1 for _, ok, _ in results if not ok)
total = len(results)
print(f"  Total  : {total} API tests")
print(f"  Passed : {passed}")
print(f"  Failed : {failed}")

if failed:
    print(f"\n  FAILED TESTS:")
    for label, ok, err in results:
        if not ok:
            print(f"    - {label}")
            print(f"      Reason: {err}")

print(SEP)
if failed == 0:
    print("  ALL API TESTS PASSED -- Full E2E flow verified!")
else:
    print("  SOME TESTS FAILED -- Review issues above.")
print(SEP)

sys.exit(0 if failed == 0 else 1)
