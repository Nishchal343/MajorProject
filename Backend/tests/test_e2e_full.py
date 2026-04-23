"""
End-to-End Full System Validation Test (All Phases 1–15).

Tests every endpoint WITHOUT requiring Ganache/blockchain.
Blockchain endpoints are tested for graceful degradation when Ganache is off.

Usage:
    python tests/test_e2e_full.py
"""

import os
import sys
import json
import requests
import time

# Add project root
PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, PROJECT_ROOT)

BASE_URL = "http://127.0.0.1:8000"

# Track results
results = []
errors = []


def test(name, method, path, expected_status, headers=None, json_data=None, files=None):
    """Run a single API test and record the result."""
    url = f"{BASE_URL}{path}"
    try:
        if method == "GET":
            resp = requests.get(url, headers=headers, timeout=10)
        elif method == "POST":
            if files:
                resp = requests.post(url, headers=headers, files=files, timeout=10)
            else:
                resp = requests.post(url, headers=headers, json=json_data, timeout=10)
        elif method == "PUT":
            resp = requests.put(url, headers=headers, json=json_data, timeout=10)
        elif method == "DELETE":
            resp = requests.delete(url, headers=headers, timeout=10)
        else:
            results.append(f"  [SKIP] {name} — unknown method {method}")
            return None

        status_ok = resp.status_code == expected_status
        symbol = "PASS" if status_ok else "FAIL"
        results.append(f"  [{symbol}] {name} — {method} {path} → {resp.status_code} (expected {expected_status})")

        if not status_ok:
            errors.append(f"  {name}: got {resp.status_code}, expected {expected_status}. Body: {resp.text[:300]}")

        try:
            return resp.json()
        except Exception:
            return resp.text

    except requests.exceptions.ConnectionError:
        results.append(f"  [FAIL] {name} — Connection refused")
        errors.append(f"  {name}: Connection refused. Is the server running?")
        return None
    except Exception as e:
        results.append(f"  [FAIL] {name} — {str(e)}")
        errors.append(f"  {name}: {str(e)}")
        return None


def main():
    print("=" * 70)
    print("  FULL SYSTEM VALIDATION — All Phases 1-15")
    print("=" * 70)

    # ──────────────────────────────────────────────────────────
    # PHASE 1: Health + Root
    # ──────────────────────────────────────────────────────────
    print("\n--- Phase 1: Server Health ---")
    test("Root endpoint", "GET", "/", 200)
    test("Health check", "GET", "/health", 200)

    # ──────────────────────────────────────────────────────────
    # PHASE 3: User Registration (before Phase 2 since cases need users)
    # ──────────────────────────────────────────────────────────
    print("\n--- Phase 3: User Registration ---")

    test("Register owner", "POST", "/users", 201, json_data={
        "username": "test_owner",
        "full_name": "Test Owner",
        "role": "owner"
    })

    test("Register lawyer", "POST", "/users", 201, json_data={
        "username": "test_lawyer",
        "full_name": "Test Lawyer",
        "role": "lawyer"
    })

    test("Register judge", "POST", "/users", 201, json_data={
        "username": "test_judge",
        "full_name": "Test Judge",
        "role": "judge"
    })

    test("Register buyer (owner)", "POST", "/users", 201, json_data={
        "username": "test_buyer",
        "full_name": "Test Buyer",
        "role": "owner"
    })

    test("Duplicate user (should 409)", "POST", "/users", 409, json_data={
        "username": "test_owner",
        "full_name": "Test Owner Dup",
        "role": "owner"
    })

    test("List all users", "GET", "/users", 200)

    test("Get single user", "GET", "/users/test_owner", 200)

    test("Get nonexistent user (404)", "GET", "/users/nobody_xyz", 404)

    test("Update user", "PUT", "/users/test_owner", 200, json_data={
        "full_name": "Updated Owner Name"
    })

    test("Filter users by role", "GET", "/users?role=lawyer", 200)

    # ──────────────────────────────────────────────────────────
    # PHASE 2: Case Management
    # ──────────────────────────────────────────────────────────
    print("\n--- Phase 2: Case Management ---")

    case_data = test("Create case (owner)", "POST", "/cases", 201,
        headers={"X-Username": "test_owner"},
        json_data={
            "title": "Land Ownership Verification - Plot 42A",
            "description": "Requesting verification of ownership for Plot 42A in District 7.",
            "property_id": "PLOT-42A-D7",
            "owner_username": "test_owner"
        })

    case_id = case_data.get("id", 1) if case_data else 1

    test("Create case by non-owner (403)", "POST", "/cases", 403,
        headers={"X-Username": "test_lawyer"},
        json_data={
            "title": "Test Case By Lawyer",
            "description": "This should fail because lawyers cant create cases.",
            "property_id": "PLOT-99",
            "owner_username": "test_lawyer"
        })

    test("List all cases", "GET", "/cases", 200)

    test("Get single case", "GET", f"/cases/{case_id}", 200)

    test("Assign lawyer", "POST", f"/cases/{case_id}/assign-lawyer?lawyer_username=test_lawyer", 200,
        headers={"X-Username": "test_owner"})

    test("Assign judge", "POST", f"/cases/{case_id}/assign-judge?judge_username=test_judge", 200,
        headers={"X-Username": "test_owner"})

    test("Update case", "PUT", f"/cases/{case_id}", 200,
        headers={"X-Username": "test_owner"},
        json_data={"title": "Updated Land Verification Case"})

    # ──────────────────────────────────────────────────────────
    # PHASE 4: Document Upload
    # ──────────────────────────────────────────────────────────
    print("\n--- Phase 4: Document Upload ---")

    # Check for test image
    test_image_path = os.path.join(PROJECT_ROOT, "tests", "test_land_doc.png")
    if os.path.exists(test_image_path):
        with open(test_image_path, "rb") as f:
            doc_data = test("Upload document (lawyer)", "POST",
                f"/cases/{case_id}/documents", 201,
                headers={"X-Username": "test_lawyer"},
                files={"file": ("test_land_doc.png", f, "image/png")})

        doc_id = doc_data.get("id", 1) if doc_data else 1
    else:
        # Create a minimal test PNG if no test image available
        import struct, zlib
        def create_png():
            width, height = 100, 50
            raw_data = b''
            for y in range(height):
                raw_data += b'\x00'
                for x in range(width):
                    raw_data += bytes([255, 255, 255])
            compressed = zlib.compress(raw_data)
            def chunk(ctype, data):
                c = ctype + data
                crc = struct.pack('>I', zlib.crc32(c) & 0xffffffff)
                return struct.pack('>I', len(data)) + c + crc
            header = b'\x89PNG\r\n\x1a\n'
            ihdr = chunk(b'IHDR', struct.pack('>IIBBBBB', width, height, 8, 2, 0, 0, 0))
            idat = chunk(b'IDAT', compressed)
            iend = chunk(b'IEND', b'')
            return header + ihdr + idat + iend

        png_data = create_png()
        import io
        doc_data = test("Upload document (lawyer)", "POST",
            f"/cases/{case_id}/documents", 201,
            headers={"X-Username": "test_lawyer"},
            files={"file": ("test_doc.png", io.BytesIO(png_data), "image/png")})

        doc_id = doc_data.get("id", 1) if doc_data else 1

    test("Upload by non-assigned (403)", "POST",
        f"/cases/{case_id}/documents", 403,
        headers={"X-Username": "test_judge"},
        files={"file": ("test.png", b"dummy", "image/png")})

    test("List case documents", "GET", f"/cases/{case_id}/documents", 200)

    test("Get single document", "GET", f"/documents/{doc_id}", 200)

    # ──────────────────────────────────────────────────────────
    # PHASE 5: OCR Processing
    # ──────────────────────────────────────────────────────────
    print("\n--- Phase 5: OCR Processing ---")

    ocr_result = test("Run OCR on document", "POST", f"/documents/{doc_id}/ocr", 200,
        headers={"X-Username": "test_lawyer"})

    # ──────────────────────────────────────────────────────────
    # PHASE 6: NLP Processing
    # ──────────────────────────────────────────────────────────
    print("\n--- Phase 6: NLP Processing ---")

    # NLP requires OCR text. If OCR gave empty text, we manually set some text.
    doc_check = test("Verify doc has OCR text", "GET", f"/documents/{doc_id}", 200)
    if doc_check and not doc_check.get("ocr_text"):
        # Manually insert OCR text for NLP testing
        print("  [INFO] OCR produced empty text, inserting sample text for NLP testing...")
        from app.database import get_connection
        sample_text = (
            "SALE DEED\n"
            "This Sale Deed is executed on 15/03/2024\n"
            "Seller: Mr. Ramesh Kumar, S/O Suresh Kumar\n"
            "Buyer: Mrs. Sunita Devi\n"
            "Property: Plot No. 42A, Survey No. 123/4\n"
            "Area: 2400 sq ft\n"
            "District: Bangalore\n"
            "Amount: Rs. 50,00,000\n"
            "Registration No. REG-2024-00456\n"
        )
        conn = get_connection()
        conn.execute("UPDATE documents SET ocr_text = ?, status = 'ocr_done' WHERE id = ?",
                     (sample_text, doc_id))
        conn.commit()
        conn.close()
        print("  [INFO] Sample OCR text inserted.")

    nlp_result = test("Run NLP on document", "POST", f"/documents/{doc_id}/nlp", 200,
        headers={"X-Username": "test_lawyer"})

    if nlp_result:
        entities = nlp_result.get("entities", {})
        print(f"  [INFO] NLP entities found: {json.dumps({k: len(v) for k, v in entities.items()})}")

    # ──────────────────────────────────────────────────────────
    # PHASE 7: AI Decision Engine
    # ──────────────────────────────────────────────────────────
    print("\n--- Phase 7: AI Decision Engine ---")

    ai_result = test("Run AI analysis", "POST", f"/documents/{doc_id}/analyze", 200,
        headers={"X-Username": "test_lawyer"})

    if ai_result:
        print(f"  [INFO] Risk score: {ai_result.get('risk_score')}")
        print(f"  [INFO] Recommendation: {ai_result.get('recommendation', '')[:80]}...")
        print(f"  [INFO] Conflicts: {len(ai_result.get('conflicts', []))}")

    # ──────────────────────────────────────────────────────────
    # PHASE 8: Blockchain Status (Ganache may not be running)
    # ──────────────────────────────────────────────────────────
    print("\n--- Phase 8: Blockchain Status ---")

    bc_status = test("Blockchain status", "GET", "/blockchain/status", 200)
    ganache_connected = bc_status.get("connected", False) if bc_status else False
    print(f"  [INFO] Ganache connected: {ganache_connected}")

    if ganache_connected:
        test("List Ganache accounts", "GET", "/blockchain/accounts", 200)
    else:
        print("  [INFO] Ganache not running — blockchain tests will be skipped or test graceful errors.")
        test("Ganache accounts (no ganache)", "GET", "/blockchain/accounts", 503)

    # ──────────────────────────────────────────────────────────
    # PHASE 13: Judge Decision
    # ──────────────────────────────────────────────────────────
    print("\n--- Phase 13: Judge Decision System ---")

    # First update case status to under_review
    test("Set case under_review", "PUT", f"/cases/{case_id}", 200,
        headers={"X-Username": "test_judge"},
        json_data={"status": "under_review"})

    decision_data = test("Judge approves case", "POST", "/decisions", 201,
        headers={"X-Username": "test_judge"},
        json_data={
            "case_id": case_id,
            "verdict": "approved",
            "reasoning": "All documents verified. No conflicts detected. Transfer approved."
        })

    test("List decisions", "GET", "/decisions", 200)

    if decision_data:
        decision_id = decision_data.get("id", 1)
        test("Get single decision", "GET", f"/decisions/{decision_id}", 200)

    test("Case decision summary", "GET", f"/decisions/case/{case_id}/summary", 200)

    # Test non-assigned judge (should fail)
    # Register another judge
    test("Register another judge", "POST", "/users", 201, json_data={
        "username": "other_judge",
        "full_name": "Other Judge",
        "role": "judge"
    })

    test("Decision by non-assigned judge (400)", "POST", "/decisions", 400,
        headers={"X-Username": "other_judge"},
        json_data={
            "case_id": case_id,
            "verdict": "rejected",
            "reasoning": "This should fail because this judge is not assigned."
        })

    # ──────────────────────────────────────────────────────────
    # PHASE 12: Property Transfer Simulation
    # ──────────────────────────────────────────────────────────
    print("\n--- Phase 12: Property Transfer Simulation ---")

    transfer_data = test("Create transfer", "POST", "/transfers", 201,
        headers={"X-Username": "test_owner"},
        json_data={
            "property_id": "PLOT-42A-D7",
            "from_owner": "test_owner",
            "to_owner": "test_buyer",
            "case_id": case_id
        })

    transfer_id = transfer_data.get("id", 1) if transfer_data else 1

    test("List transfers", "GET", "/transfers", 200)

    test("Get single transfer", "GET", f"/transfers/{transfer_id}", 200)

    # Execute on blockchain (only if Ganache running)
    if ganache_connected:
        test("Execute transfer on blockchain", "POST",
            f"/transfers/{transfer_id}/execute", 200,
            headers={"X-Username": "test_owner"})

        test("Complete transfer", "POST",
            f"/transfers/{transfer_id}/complete", 200,
            headers={"X-Username": "test_owner"})
    else:
        print("  [SKIP] Blockchain transfer tests — Ganache not running")

    # ──────────────────────────────────────────────────────────
    # PHASE 14: RL Feedback
    # ──────────────────────────────────────────────────────────
    print("\n--- Phase 14: RL Feedback ---")

    test("RL stats", "GET", "/rl/stats", 200)

    test("RL adjusted score", "GET", "/rl/adjusted-score?base_score=0.5", 200)

    # ──────────────────────────────────────────────────────────
    # AUDIT LOGS
    # ──────────────────────────────────────────────────────────
    print("\n--- Audit Logs ---")

    audit_data = test("List audit logs", "GET", "/audit-logs", 200)
    if audit_data:
        print(f"  [INFO] Total audit logs: {audit_data.get('total', 0)}")

    test("Filter audit by action", "GET", "/audit-logs?action=CREATE_CASE", 200)

    test("Filter audit by user", "GET", "/audit-logs?performed_by=test_owner", 200)

    # ──────────────────────────────────────────────────────────
    # Phase 3: Soft Delete
    # ──────────────────────────────────────────────────────────
    print("\n--- Phase 3: Soft Delete ---")
    test("Deactivate user", "DELETE", "/users/other_judge", 200)

    test("Deactivated user access (403)", "POST", "/decisions", 403,
        headers={"X-Username": "other_judge"},
        json_data={
            "case_id": case_id,
            "verdict": "rejected",
            "reasoning": "This should fail because user is deactivated."
        })

    # ──────────────────────────────────────────────────────────
    # SUMMARY
    # ──────────────────────────────────────────────────────────
    print("\n" + "=" * 70)
    print("  TEST RESULTS SUMMARY")
    print("=" * 70)

    passed = sum(1 for r in results if "[PASS]" in r)
    failed = sum(1 for r in results if "[FAIL]" in r)
    skipped = sum(1 for r in results if "[SKIP]" in r)

    for r in results:
        print(r)

    print(f"\n  Total: {len(results)}  |  Passed: {passed}  |  Failed: {failed}  |  Skipped: {skipped}")

    if errors:
        print(f"\n--- ERRORS ({len(errors)}) ---")
        for e in errors:
            print(e)

    if failed == 0:
        print("\n  ✅ ALL TESTS PASSED!")
    else:
        print(f"\n  ❌ {failed} TEST(S) FAILED — see errors above")

    return failed


if __name__ == "__main__":
    # Delete old DB for clean test
    db_path = os.path.join(PROJECT_ROOT, "data", "land_records.db")
    if os.path.exists(db_path):
        os.remove(db_path)
        print("[SETUP] Removed old database.")

    # Re-init
    from app.database import init_db
    init_db()

    # Wait for server
    print("[SETUP] Waiting for server...")
    for i in range(5):
        try:
            requests.get(f"{BASE_URL}/health", timeout=2)
            break
        except Exception:
            time.sleep(1)

    exit_code = main()
    sys.exit(exit_code)
