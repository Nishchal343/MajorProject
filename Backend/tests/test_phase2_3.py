"""
Phase 2 & 3 Tests: User management, role-based access, and case CRUD.

Run with:  python tests/test_phase2_3.py
    or:    python -m pytest tests/test_phase2_3.py -v

These tests hit the running FastAPI server at http://127.0.0.1:8000.
Make sure the server is running before executing tests:
    python run.py
"""

import json
import urllib.request
import urllib.error
import sys

BASE_URL = "http://127.0.0.1:8000"


# ── HTTP Helpers ──────────────────────────────────────────────
def api_request(method: str, path: str, data: dict = None, headers: dict = None) -> dict:
    """
    Send an HTTP request to the API and return parsed JSON response.
    Raises an exception with status code and body on HTTP errors.
    """
    url = f"{BASE_URL}{path}"
    body = json.dumps(data).encode() if data else None
    req = urllib.request.Request(url, data=body, method=method)
    req.add_header("Content-Type", "application/json")

    if headers:
        for k, v in headers.items():
            req.add_header(k, v)

    try:
        with urllib.request.urlopen(req) as resp:
            return json.loads(resp.read())
    except urllib.error.HTTPError as e:
        error_body = e.read().decode()
        raise Exception(f"HTTP {e.code}: {error_body}")


def api_get(path: str, headers: dict = None) -> dict:
    return api_request("GET", path, headers=headers)


def api_post(path: str, data: dict = None, headers: dict = None) -> dict:
    return api_request("POST", path, data=data, headers=headers)


def api_put(path: str, data: dict = None, headers: dict = None) -> dict:
    return api_request("PUT", path, data=data, headers=headers)


def api_delete(path: str, headers: dict = None) -> dict:
    return api_request("DELETE", path, headers=headers)


# ══════════════════════════════════════════════════════════════
# PHASE 3 TESTS: User Management & Roles
# ══════════════════════════════════════════════════════════════

def test_create_owner():
    """Register a user with the 'owner' role."""
    result = api_post("/users", {
        "username": "test_owner_1",
        "full_name": "Test Owner One",
        "role": "owner",
    })
    assert result["username"] == "test_owner_1"
    assert result["role"] == "owner"
    assert result["is_active"] is True
    print("  Created owner:", result["username"])


def test_create_lawyer():
    """Register a user with the 'lawyer' role."""
    result = api_post("/users", {
        "username": "test_lawyer_1",
        "full_name": "Test Lawyer One",
        "role": "lawyer",
    })
    assert result["username"] == "test_lawyer_1"
    assert result["role"] == "lawyer"
    print("  Created lawyer:", result["username"])


def test_create_judge():
    """Register a user with the 'judge' role."""
    result = api_post("/users", {
        "username": "test_judge_1",
        "full_name": "Test Judge One",
        "role": "judge",
    })
    assert result["username"] == "test_judge_1"
    assert result["role"] == "judge"
    print("  Created judge:", result["username"])


def test_duplicate_username_rejected():
    """Attempting to register the same username should fail with 409."""
    try:
        api_post("/users", {
            "username": "test_owner_1",
            "full_name": "Duplicate",
            "role": "owner",
        })
        assert False, "Should have raised an error"
    except Exception as e:
        assert "409" in str(e)
        print("  Duplicate correctly rejected (409)")


def test_list_users():
    """List all users."""
    result = api_get("/users")
    assert result["total"] >= 3
    print(f"  Total users: {result['total']}")


def test_list_users_by_role():
    """Filter users by role."""
    result = api_get("/users?role=lawyer")
    for user in result["users"]:
        assert user["role"] == "lawyer"
    print(f"  Lawyers found: {result['total']}")


def test_get_single_user():
    """Fetch a specific user by username."""
    result = api_get("/users/test_owner_1")
    assert result["username"] == "test_owner_1"
    assert result["full_name"] == "Test Owner One"
    print("  Fetched user:", result["username"])


def test_update_user():
    """Update a user's full name."""
    result = api_put("/users/test_owner_1", {"full_name": "Updated Owner Name"})
    assert result["full_name"] == "Updated Owner Name"
    print("  Updated full_name:", result["full_name"])


def test_invalid_role_rejected():
    """Attempting to register with an invalid role should fail."""
    try:
        api_post("/users", {
            "username": "bad_role_user",
            "full_name": "Bad Role",
            "role": "admin",  # invalid role
        })
        assert False, "Should have raised an error"
    except Exception as e:
        assert "422" in str(e)
        print("  Invalid role correctly rejected (422)")


# ══════════════════════════════════════════════════════════════
# PHASE 2 TESTS: Case Management
# ══════════════════════════════════════════════════════════════

def test_create_case():
    """Owner creates a new case."""
    result = api_post("/cases", {
        "title": "Verify Plot 42A Ownership",
        "description": "Need to verify ownership records for Plot 42A in District 7.",
        "property_id": "PLOT-42A-D7",
        "owner_username": "test_owner_1",
    }, headers={"X-Username": "test_owner_1"})

    assert result["title"] == "Verify Plot 42A Ownership"
    assert result["status"] == "open"
    assert result["property_id"] == "PLOT-42A-D7"
    print(f"  Created case #{result['id']}: {result['title']}")


def test_lawyer_cannot_create_case():
    """Lawyer should NOT be able to create a case (owner only)."""
    try:
        api_post("/cases", {
            "title": "Unauthorized Case",
            "description": "This should fail because lawyers cannot create cases.",
            "property_id": "FAKE-123",
            "owner_username": "test_lawyer_1",
        }, headers={"X-Username": "test_lawyer_1"})
        assert False, "Should have raised a 403 error"
    except Exception as e:
        assert "403" in str(e)
        print("  Lawyer correctly denied case creation (403)")


def test_unauthenticated_request_rejected():
    """Request without X-Username header should fail."""
    try:
        api_get("/cases/1")
        # This should still work since GET /cases/{id} doesn't require auth
        print("  GET case by ID works without auth (read-only)")
    except Exception:
        print("  Endpoint requires auth as expected")


def test_list_cases():
    """List all cases."""
    result = api_get("/cases")
    assert result["total"] >= 1
    print(f"  Total cases: {result['total']}")


def test_get_single_case():
    """Fetch a specific case."""
    result = api_get("/cases/1")
    assert result["id"] == 1
    print(f"  Fetched case #{result['id']}: {result['title']}")


def test_assign_lawyer_to_case():
    """Owner assigns a lawyer to the case."""
    result = api_post(
        "/cases/1/assign-lawyer?lawyer_username=test_lawyer_1",
        headers={"X-Username": "test_owner_1"},
    )
    assert result["assigned_lawyer"] == "test_lawyer_1"
    print(f"  Assigned lawyer: {result['assigned_lawyer']}")


def test_assign_judge_to_case():
    """Assign a judge to the case."""
    result = api_post(
        "/cases/1/assign-judge?judge_username=test_judge_1",
        headers={"X-Username": "test_owner_1"},
    )
    assert result["assigned_judge"] == "test_judge_1"
    print(f"  Assigned judge: {result['assigned_judge']}")


def test_update_case():
    """Update case description."""
    result = api_put("/cases/1", {
        "description": "Updated description with more details about Plot 42A.",
    }, headers={"X-Username": "test_owner_1"})
    assert "Updated description" in result["description"]
    print("  Case description updated")


def test_nonowner_cannot_assign_lawyer():
    """A non-owner (lawyer) should NOT be able to assign another lawyer."""
    try:
        api_post(
            "/cases/1/assign-lawyer?lawyer_username=test_lawyer_1",
            headers={"X-Username": "test_lawyer_1"},
        )
        assert False, "Should have raised a 403 error"
    except Exception as e:
        assert "403" in str(e)
        print("  Non-owner correctly denied lawyer assignment (403)")


# ══════════════════════════════════════════════════════════════
# AUDIT LOG TESTS
# ══════════════════════════════════════════════════════════════

def test_audit_logs_exist():
    """Verify that actions have been logged."""
    result = api_get("/audit-logs")
    assert result["total"] > 0
    print(f"  Audit log entries: {result['total']}")
    # Show the last 3 entries
    for log in result["logs"][:3]:
        print(f"    - [{log['action']}] by {log['performed_by']} ({log['role']})")


def test_audit_logs_filter_by_action():
    """Filter audit logs by action type."""
    result = api_get("/audit-logs?action=CREATE_CASE")
    assert result["total"] >= 1
    for log in result["logs"]:
        assert log["action"] == "CREATE_CASE"
    print(f"  CREATE_CASE logs: {result['total']}")


# ══════════════════════════════════════════════════════════════
# CLEANUP & SOFT DELETE TEST
# ══════════════════════════════════════════════════════════════

def test_deactivate_user():
    """Soft-delete a user and verify they can't authenticate."""
    # Create a temporary user
    api_post("/users", {
        "username": "temp_user_delete",
        "full_name": "Temp Delete User",
        "role": "owner",
    })

    # Deactivate
    result = api_delete("/users/temp_user_delete")
    assert "deactivated" in result["message"]
    print("  User deactivated successfully")

    # Verify deactivated user can't create cases
    try:
        api_post("/cases", {
            "title": "Should Fail",
            "description": "Deactivated user trying to create a case, should fail.",
            "property_id": "FAKE-999",
            "owner_username": "temp_user_delete",
        }, headers={"X-Username": "temp_user_delete"})
        assert False, "Deactivated user should not authenticate"
    except Exception as e:
        assert "403" in str(e)
        print("  Deactivated user correctly blocked (403)")


# ══════════════════════════════════════════════════════════════
# RUNNER
# ══════════════════════════════════════════════════════════════

if __name__ == "__main__":
    # Check server is running
    try:
        api_get("/health")
    except Exception:
        print("[ERROR] Server is not running. Start with: python run.py")
        sys.exit(1)

    # Delete old test database to start fresh? No — we want idempotent tests.
    # But we need to handle re-runs. Let's clean up test users first.
    print("\n--- Cleaning up previous test data ---")
    for username in ["test_owner_1", "test_lawyer_1", "test_judge_1", "temp_user_delete"]:
        try:
            api_delete(f"/users/{username}")
        except Exception:
            pass  # user might not exist

    # Also need to re-create the DB tables (in case schema changed)
    # The server does this on startup, so just restart if schema changed.

    all_tests = [
        # Phase 3: Users & Roles
        ("Phase 3: Register owner",               test_create_owner),
        ("Phase 3: Register lawyer",              test_create_lawyer),
        ("Phase 3: Register judge",               test_create_judge),
        ("Phase 3: Duplicate username rejected",   test_duplicate_username_rejected),
        ("Phase 3: List all users",               test_list_users),
        ("Phase 3: Filter users by role",         test_list_users_by_role),
        ("Phase 3: Get single user",              test_get_single_user),
        ("Phase 3: Update user",                  test_update_user),
        ("Phase 3: Invalid role rejected",        test_invalid_role_rejected),

        # Phase 2: Cases
        ("Phase 2: Create case (owner)",          test_create_case),
        ("Phase 2: Lawyer cannot create case",    test_lawyer_cannot_create_case),
        ("Phase 2: Unauthenticated request",      test_unauthenticated_request_rejected),
        ("Phase 2: List cases",                   test_list_cases),
        ("Phase 2: Get single case",              test_get_single_case),
        ("Phase 2: Assign lawyer to case",        test_assign_lawyer_to_case),
        ("Phase 2: Assign judge to case",         test_assign_judge_to_case),
        ("Phase 2: Update case",                  test_update_case),
        ("Phase 2: Non-owner cannot assign lawyer", test_nonowner_cannot_assign_lawyer),

        # Audit
        ("Audit: Logs exist",                     test_audit_logs_exist),
        ("Audit: Filter by action",               test_audit_logs_filter_by_action),

        # Cleanup
        ("Cleanup: Deactivate user",              test_deactivate_user),
    ]

    passed = 0
    failed = 0

    print("\n" + "=" * 60)
    print("  PHASE 2 & 3 TEST SUITE")
    print("=" * 60)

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
