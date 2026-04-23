"""
Live HTTP end-to-end test against the running FastAPI server.
Tests the COMPLETE workflow: register -> case -> document -> OCR -> NLP -> AI -> judge -> RL
Run AFTER starting the server: python run.py
Usage: python scripts/live_api_test.py
"""

import sys
import os
import json
import time
import urllib.request
import urllib.error
import urllib.parse

BASE = "http://127.0.0.1:8000"
PASS = "[PASS]"
FAIL = "[FAIL]"
INFO = "[INFO]"
SEP  = "=" * 62

results = []
ctx = {}  # shared context between tests (IDs, hashes, etc.)


# ─── HTTP Helpers ─────────────────────────────────────────────

def _request(method, path, body=None, headers=None, files=None):
    """Simple HTTP request helper (no external deps)."""
    url = BASE + path
    hdrs = {"Content-Type": "application/json", "Accept": "application/json"}
    if headers:
        hdrs.update(headers)

    data = None
    if body is not None:
        data = json.dumps(body).encode("utf-8")
    elif files is not None:
        # multipart/form-data
        boundary = "----FormBoundary7MA4YWxkTrZu0gW"
        hdrs["Content-Type"] = f"multipart/form-data; boundary={boundary}"
        parts = []
        for field_name, (fname, fbytes, ftype) in files.items():
            parts.append(
                f'--{boundary}\r\n'
                f'Content-Disposition: form-data; name="{field_name}"; filename="{fname}"\r\n'
                f'Content-Type: {ftype}\r\n\r\n'
            )
        body_bytes = b""
        for part in parts:
            body_bytes += part.encode()
            body_bytes += files["file"][1]
            body_bytes += b"\r\n"
        body_bytes += f"--{boundary}--\r\n".encode()
        data = body_bytes

    req = urllib.request.Request(url, data=data, headers=hdrs, method=method)
    try:
        with urllib.request.urlopen(req, timeout=10) as resp:
            raw = resp.read().decode("utf-8")
            return resp.status, json.loads(raw) if raw else {}
    except urllib.error.HTTPError as e:
        raw = e.read().decode("utf-8")
        try:
            detail = json.loads(raw)
        except Exception:
            detail = {"raw": raw}
        return e.code, detail


def get(path, headers=None):
    return _request("GET", path, headers=headers)

def post(path, body=None, headers=None, files=None):
    return _request("POST", path, body=body, headers=headers, files=files)

def patch(path, body=None, headers=None):
    return _request("PATCH", path, body=body, headers=headers)


def check(label, fn):
    try:
        fn()
        print(f"  {PASS} {label}")
        results.append((label, True, None))
        return True
    except AssertionError as e:
        print(f"  {FAIL} {label}: {e}")
        results.append((label, False, str(e)))
        return False
    except Exception as e:
        print(f"  {FAIL} {label}: {type(e).__name__}: {e}")
        results.append((label, False, str(e)))
        return False


# ══════════════════════════════════════════════════════════════

print(SEP)
print("  LIVE API TEST -- Blockchain Land Verification Backend")
print(f"  Server: {BASE}")
print(SEP)

# ── HEALTH ────────────────────────────────────────────────────
print()
print(SEP)
print("  [1] HEALTH CHECK")
print(SEP)

def test_health():
    status, body = get("/health")
    assert status == 200, f"Expected 200, got {status}: {body}"
    assert body.get("status") == "ok", f"Health not ok: {body}"
    print(f"      {body}")

check("GET /health returns 200 + status=ok", test_health)


# ── REGISTER USERS ────────────────────────────────────────────
print()
print(SEP)
print("  [2] USER REGISTRATION (Phase 3)")
print(SEP)

# Use timestamped names to avoid conflicts on re-runs
ts = str(int(time.time()))[-5:]
ctx["owner"]  = f"owner_{ts}"
ctx["lawyer"] = f"lawyer_{ts}"
ctx["judge"]  = f"judge_{ts}"
ctx["buyer"]  = f"buyer_{ts}"

def test_register_owner():
    s, b = post("/users", {"username": ctx["owner"], "full_name": "Alice Owner", "role": "owner"})
    assert s == 201, f"Expected 201, got {s}: {b}"
    assert b["role"] == "owner"

def test_register_lawyer():
    s, b = post("/users", {"username": ctx["lawyer"], "full_name": "Bob Lawyer", "role": "lawyer"})
    assert s == 201, f"Expected 201, got {s}: {b}"

def test_register_judge():
    s, b = post("/users", {"username": ctx["judge"], "full_name": "Carol Judge", "role": "judge"})
    assert s == 201, f"Expected 201, got {s}: {b}"

def test_register_buyer():
    s, b = post("/users", {"username": ctx["buyer"], "full_name": "Dave Buyer", "role": "owner"})
    assert s == 201, f"Expected 201, got {s}: {b}"

def test_list_users():
    s, b = get("/users")
    assert s == 200, f"Expected 200, got {s}"
    assert b["total"] >= 4

def test_get_user():
    s, b = get(f"/users/{ctx['owner']}")
    assert s == 200, f"Expected 200, got {s}"
    assert b["username"] == ctx["owner"]

def test_duplicate_user_blocked():
    s, b = post("/users", {"username": ctx["owner"], "full_name": "Dup", "role": "owner"})
    assert s == 409, f"Expected 409 for duplicate, got {s}: {b}"

def test_bad_role_blocked():
    s, b = post("/users", {"username": "baduser", "full_name": "Bad", "role": "hacker"})
    assert s == 422, f"Expected 422 for bad role, got {s}: {b}"

check("POST /users (owner)", test_register_owner)
check("POST /users (lawyer)", test_register_lawyer)
check("POST /users (judge)", test_register_judge)
check("POST /users (buyer/2nd owner)", test_register_buyer)
check("GET /users returns list", test_list_users)
check("GET /users/{username}", test_get_user)
check("Duplicate username returns 409", test_duplicate_user_blocked)
check("Invalid role returns 422", test_bad_role_blocked)


# ── CASE MANAGEMENT ───────────────────────────────────────────
print()
print(SEP)
print("  [3] CASE MANAGEMENT (Phase 2)")
print(SEP)

ctx["property_id"] = f"PROP-{ts}"

def test_create_case():
    s, b = post("/cases", {
        "title": f"Test Land Case {ts}",
        "description": "Verification of land ownership for Plot 42A",
        "property_id": ctx["property_id"],
        "owner_username": ctx["owner"],
    }, headers={"X-Username": ctx["owner"]})
    assert s == 201, f"Expected 201, got {s}: {b}"
    assert b["status"] == "open"
    ctx["case_id"] = b["id"]
    print(f"      Case ID: {ctx['case_id']}")

def test_list_cases():
    s, b = get("/cases")
    assert s == 200, f"Expected 200, got {s}"
    assert b["total"] >= 1

def test_get_case():
    s, b = get(f"/cases/{ctx['case_id']}")
    assert s == 200, f"Expected 200, got {s}"
    assert b["id"] == ctx["case_id"]

def test_assign_lawyer():
    s, b = patch(f"/cases/{ctx['case_id']}/assign-lawyer",
                 {"lawyer_username": ctx["lawyer"]},
                 headers={"X-Username": ctx["owner"]})
    assert s == 200, f"Expected 200, got {s}: {b}"
    assert b["assigned_lawyer"] == ctx["lawyer"]

def test_assign_judge():
    s, b = patch(f"/cases/{ctx['case_id']}/assign-judge",
                 {"judge_username": ctx["judge"]},
                 headers={"X-Username": ctx["owner"]})
    assert s == 200, f"Expected 200, got {s}: {b}"
    assert b["assigned_judge"] == ctx["judge"]

def test_owner_cannot_create_case_as_lawyer():
    # Lawyer creating a case should fail (owner role required)
    s, b = post("/cases", {
        "title": "Unauthorized",
        "description": "Should fail",
        "property_id": "BAD-PROP",
        "owner_username": ctx["lawyer"],
    }, headers={"X-Username": ctx["lawyer"]})
    assert s == 403, f"Expected 403, got {s}: {b}"

check("POST /cases (create case)", test_create_case)
check("GET /cases (list)", test_list_cases)
check("GET /cases/{id}", test_get_case)
check("PATCH /cases/{id}/assign-lawyer", test_assign_lawyer)
check("PATCH /cases/{id}/assign-judge", test_assign_judge)
check("Lawyer cannot create case (403)", test_owner_cannot_create_case_as_lawyer)


# ── DOCUMENT UPLOAD + PROCESSING ──────────────────────────────
print()
print(SEP)
print("  [4-7] DOCUMENT UPLOAD + OCR + NLP + AI (Phases 4-7)")
print(SEP)

# Create a minimal PNG for upload (1x1 white pixel)
# PNG bytes for a 1x1 white image
MINI_PNG = bytes([
    0x89,0x50,0x4E,0x47,0x0D,0x0A,0x1A,0x0A,  # PNG signature
    0x00,0x00,0x00,0x0D,0x49,0x48,0x44,0x52,  # IHDR chunk
    0x00,0x00,0x00,0x01,0x00,0x00,0x00,0x01,  # 1x1 px
    0x08,0x02,0x00,0x00,0x00,0x90,0x77,0x53,0xDE,
    0x00,0x00,0x00,0x0C,0x49,0x44,0x41,0x54,  # IDAT chunk
    0x08,0xD7,0x63,0xF8,0xFF,0xFF,0x3F,0x00,
    0x05,0xFE,0x02,0xFE,0xDC,0xCC,0x59,0xE7,
    0x00,0x00,0x00,0x00,0x49,0x45,0x4E,0x44,  # IEND
    0xAE,0x42,0x60,0x82,
])

def upload_doc_multipart(case_id, lawyer_username, file_bytes, filename):
    """Upload a document using multipart/form-data via raw urllib."""
    boundary = "----TestBoundary12345"
    body = (
        f"------TestBoundary12345\r\n"
        f'Content-Disposition: form-data; name="file"; filename="{filename}"\r\n'
        f"Content-Type: image/png\r\n\r\n"
    ).encode() + file_bytes + b"\r\n------TestBoundary12345--\r\n"

    req = urllib.request.Request(
        f"{BASE}/cases/{case_id}/documents",
        data=body,
        headers={
            "Content-Type": f"multipart/form-data; boundary=----TestBoundary12345",
            "X-Username": lawyer_username,
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=10) as resp:
            return resp.status, json.loads(resp.read().decode())
    except urllib.error.HTTPError as e:
        raw = e.read().decode()
        try:
            return e.code, json.loads(raw)
        except Exception:
            return e.code, {"raw": raw}

def test_upload_document():
    s, b = upload_doc_multipart(ctx["case_id"], ctx["lawyer"], MINI_PNG, "test_land_doc.png")
    assert s == 201, f"Expected 201, got {s}: {b}"
    assert "id" in b
    assert b["sha256_hash"] is not None
    ctx["doc_id"]   = b["id"]
    ctx["doc_hash"] = b["sha256_hash"]
    print(f"      Doc ID: {ctx['doc_id']}, Hash: {ctx['doc_hash'][:16]}...")

def test_non_lawyer_cannot_upload():
    s, b = upload_doc_multipart(ctx["case_id"], ctx["owner"], MINI_PNG, "bad.png")
    assert s == 403, f"Expected 403 for owner uploading, got {s}"

def test_list_documents():
    s, b = get(f"/cases/{ctx['case_id']}/documents")
    assert s == 200, f"Expected 200, got {s}"
    assert b["total"] >= 1

def test_get_document():
    s, b = get(f"/documents/{ctx['doc_id']}")
    assert s == 200, f"Expected 200, got {s}"
    assert b["id"] == ctx["doc_id"]

def test_run_ocr():
    s, b = post(f"/documents/{ctx['doc_id']}/ocr",
                headers={"X-Username": ctx["lawyer"]})
    assert s == 200, f"Expected 200, got {s}: {b}"
    assert b["status"] == "ocr_done"
    print(f"      OCR chars extracted: {b['extracted_text_length']}")

def test_run_nlp():
    s, b = post(f"/documents/{ctx['doc_id']}/nlp",
                headers={"X-Username": ctx["lawyer"]})
    assert s == 200, f"Expected 200, got {s}: {b}"
    assert b["status"] == "nlp_done"
    assert "entities" in b
    print(f"      NLP entities: {b['entities']}")

def test_run_ai():
    s, b = post(f"/documents/{ctx['doc_id']}/analyze",
                headers={"X-Username": ctx["lawyer"]})
    assert s == 200, f"Expected 200, got {s}: {b}"
    assert "risk_score" in b
    assert 0.0 <= b["risk_score"] <= 1.0
    assert "recommendation" in b
    ctx["risk_score"] = b["risk_score"]
    print(f"      Risk: {b['risk_score']} | {b['recommendation'][:60]}...")

check("POST /cases/{id}/documents (upload PNG)", test_upload_document)
check("Owner cannot upload (403)", test_non_lawyer_cannot_upload)
check("GET /cases/{id}/documents", test_list_documents)
check("GET /documents/{id}", test_get_document)
check("POST /documents/{id}/ocr (Tesseract)", test_run_ocr)
check("POST /documents/{id}/nlp (entity extraction)", test_run_nlp)
check("POST /documents/{id}/analyze (AI risk score)", test_run_ai)


# ── BLOCKCHAIN STATUS ─────────────────────────────────────────
print()
print(SEP)
print("  [8] BLOCKCHAIN STATUS (Phase 8)")
print(SEP)

def test_blockchain_status():
    s, b = get("/blockchain/status")
    assert s == 200, f"Expected 200, got {s}: {b}"
    assert "connected" in b
    assert "url" in b
    connected = b["connected"]
    print(f"      Ganache connected: {connected}")
    if not connected:
        print(f"      [NOTE] Ganache offline -- blockchain endpoints will be skipped")
    ctx["ganache_up"] = connected

check("GET /blockchain/status (returns info)", test_blockchain_status)

if ctx.get("ganache_up"):
    def test_blockchain_accounts():
        s, b = get("/blockchain/accounts")
        assert s == 200, f"Expected 200, got {s}"
        assert b["total"] > 0
        print(f"      Accounts: {b['total']}")
    check("GET /blockchain/accounts", test_blockchain_accounts)

    def test_store_hash():
        s, b = post("/blockchain/store-hash", {
            "document_hash": ctx["doc_hash"],
            "case_id": ctx["case_id"],
            "uploader": ctx["lawyer"],
        }, headers={"X-Username": ctx["lawyer"]})
        assert s == 200, f"Expected 200, got {s}: {b}"
        assert b["success"]
        ctx["tx_hash"] = b["tx_hash"]
        print(f"      TX Hash: {b['tx_hash'][:20]}... Block: {b['block_number']}")
    check("POST /blockchain/store-hash", test_store_hash)

    def test_verify_hash():
        s, b = get(f"/blockchain/verify/{ctx['doc_hash']}")
        assert s == 200
        assert b["exists_on_chain"]
        print(f"      Hash verified on-chain: {b['exists_on_chain']}")
    check("GET /blockchain/verify/{hash}", test_verify_hash)
else:
    print(f"  [SKIP] Blockchain endpoints (Ganache not running)")
    print(f"         Start with: ganache --port 7545 --networkId 5777")


# ── JUDGE DECISION ────────────────────────────────────────────
print()
print(SEP)
print("  [13] JUDGE DECISION SYSTEM (Phase 13)")
print(SEP)

def test_non_judge_cannot_decide():
    s, b = post("/decisions", {
        "case_id": ctx["case_id"],
        "verdict": "approved",
        "reasoning": "Should be blocked",
    }, headers={"X-Username": ctx["lawyer"]})
    assert s == 403, f"Expected 403 for lawyer deciding, got {s}"

def test_judge_decision_approved():
    s, b = post("/decisions", {
        "case_id": ctx["case_id"],
        "verdict": "approved",
        "reasoning": "All documents verified. No conflicts detected. Approving transfer.",
    }, headers={"X-Username": ctx["judge"]})
    assert s == 201, f"Expected 201, got {s}: {b}"
    assert b["verdict"] == "approved"
    ctx["decision_id"] = b["id"]
    print(f"      Decision #{b['id']}: {b['verdict'].upper()}")
    print(f"      AI advisory risk: {b.get('ai_risk_score')}")

def test_case_status_updated():
    s, b = get(f"/cases/{ctx['case_id']}")
    assert s == 200
    assert b["status"] == "approved", f"Case status should be approved, got: {b['status']}"

def test_list_decisions():
    s, b = get("/decisions")
    assert s == 200
    assert b["total"] >= 1

def test_get_decision():
    s, b = get(f"/decisions/{ctx['decision_id']}")
    assert s == 200
    assert b["verdict"] == "approved"

def test_case_decision_summary():
    s, b = get(f"/decisions/case/{ctx['case_id']}/summary")
    assert s == 200
    assert "verdict_counts" in b
    assert b["verdict_counts"].get("approved", 0) >= 1

check("Lawyer cannot issue decision (403)", test_non_judge_cannot_decide)
check("POST /decisions (judge approves)", test_judge_decision_approved)
check("Case status auto-updated to 'approved'", test_case_status_updated)
check("GET /decisions (list)", test_list_decisions)
check("GET /decisions/{id}", test_get_decision)
check("GET /decisions/case/{id}/summary", test_case_decision_summary)


# ── RL ENGINE ─────────────────────────────────────────────────
print()
print(SEP)
print("  [14] RL ENGINE (Phase 14)")
print(SEP)

def test_rl_stats():
    s, b = get("/rl/stats")
    assert s == 200, f"Expected 200, got {s}: {b}"
    assert "total_feedback" in b
    assert "current_adjustment_factor" in b
    assert "interpretation" in b
    print(f"      Feedback total: {b['total_feedback']}, Adj factor: {b['current_adjustment_factor']}")
    print(f"      Interpretation: {b['interpretation']}")

def test_rl_adjusted_score():
    s, b = get("/rl/adjusted-score?base_score=0.7")
    assert s == 200, f"Expected 200, got {s}: {b}"
    assert "adjusted_score" in b
    assert 0.0 <= b["adjusted_score"] <= 1.0
    print(f"      Base: 0.7 -> Adjusted: {b['adjusted_score']} (factor: {b['adjustment_factor']})")

check("GET /rl/stats", test_rl_stats)
check("GET /rl/adjusted-score", test_rl_adjusted_score)


# ── TRANSFER SIMULATION ───────────────────────────────────────
print()
print(SEP)
print("  [12] TRANSACTION SIMULATION (Phase 12)")
print(SEP)

def test_create_transfer():
    s, b = post("/transfers", {
        "property_id": ctx["property_id"],
        "from_owner": ctx["owner"],
        "to_owner": ctx["buyer"],
        "case_id": ctx["case_id"],
    }, headers={"X-Username": ctx["owner"]})
    assert s == 201, f"Expected 201, got {s}: {b}"
    assert b["status"] == "pending"
    ctx["transfer_id"] = b["id"]
    print(f"      Transfer #{b['id']}: {b['from_owner']} -> {b['to_owner']}")

def test_list_transfers():
    s, b = get("/transfers")
    assert s == 200
    assert b["total"] >= 1

def test_get_transfer():
    s, b = get(f"/transfers/{ctx['transfer_id']}")
    assert s == 200
    assert b["id"] == ctx["transfer_id"]

check("POST /transfers (create pending transfer)", test_create_transfer)
check("GET /transfers (list)", test_list_transfers)
check("GET /transfers/{id}", test_get_transfer)

if ctx.get("ganache_up"):
    def test_execute_transfer():
        s, b = post(f"/transfers/{ctx['transfer_id']}/execute",
                    headers={"X-Username": ctx["owner"]})
        assert s == 200, f"Expected 200, got {s}: {b}"
        assert b["status"] in ("recorded", "blockchain_recorded")
        print(f"      TX: {b['tx_hash'][:20]}... Block: {b['block_number']}")
    check("POST /transfers/{id}/execute (blockchain)", test_execute_transfer)
else:
    print(f"  [SKIP] Transfer blockchain execution (Ganache not running)")


# ── AUDIT LOG ─────────────────────────────────────────────────
print()
print(SEP)
print("  [AUDIT] AUDIT LOG")
print(SEP)

def test_audit_log():
    s, b = get("/audit")
    assert s == 200, f"Expected 200, got {s}: {b}"
    assert "total" in b
    assert b["total"] > 0
    actions = [e["action"] for e in b.get("logs", [])]
    print(f"      Total audit entries: {b['total']}")
    # Should have entries from our tests
    expected_actions = ["REGISTER_USER", "CREATE_CASE", "UPLOAD_DOCUMENT"]
    found = [a for a in expected_actions if any(a in x for x in actions)]
    print(f"      Actions found: {found}")
    assert len(found) >= 2, f"Expected audit actions missing: {actions[:5]}"

check("GET /audit (audit trail)", test_audit_log)


# ── FINAL SUMMARY ─────────────────────────────────────────────
print()
print(SEP)
passed = sum(1 for _, ok, _ in results if ok)
failed = sum(1 for _, ok, _ in results if not ok)
skipped = sum(1 for l, _, _ in results if "SKIP" in l)
total  = len(results)

print("  LIVE API TEST SUMMARY")
print(SEP)
print(f"  Server  : {BASE}")
print(f"  Ganache : {'CONNECTED' if ctx.get('ganache_up') else 'OFFLINE (expected)'}")
print(f"  Total   : {total}")
print(f"  Passed  : {passed}")
print(f"  Failed  : {failed}")

if failed:
    print()
    print("  FAILED:")
    for label, ok, err in results:
        if not ok:
            print(f"    - {label}")
            print(f"      {err}")

print(SEP)
if failed == 0:
    print("  ALL LIVE API TESTS PASSED!")
else:
    print(f"  {failed} test(s) failed -- see above")
print(SEP)

sys.exit(0 if failed == 0 else 1)
