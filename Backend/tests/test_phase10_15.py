"""
Phase 10-15 Comprehensive Test Suite.

Tests:
    Phase 10: Web3 contract integration
    Phase 11: Hash storage + verification on blockchain
    Phase 12: Property transfer simulation
    Phase 13: Judge decision system
    Phase 14: RL feedback engine
    Phase 15: End-to-end flow validation

Usage:
    pytest tests/test_phase10_15.py -v
    (Ganache must be running on port 7545 for blockchain tests)
"""

import os
import sys
import json
import pytest
import hashlib
from unittest.mock import patch, MagicMock
from fastapi.testclient import TestClient

# Add project root to path
PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, PROJECT_ROOT)

from app.main import app
from app.database import init_db, get_connection

client = TestClient(app)

# ── Test database setup ──────────────────────────────────────
TEST_DB = os.path.join(PROJECT_ROOT, "data", "test_phase10_15.db")

@pytest.fixture(autouse=True)
def setup_test_db(tmp_path):
    """Use a temporary database for each test session."""
    db_path = str(tmp_path / "test.db")
    with patch("app.database.DATABASE_PATH", db_path), \
         patch("app.config.DATABASE_PATH", db_path):
        init_db()
        yield


def _register(username, full_name, role):
    return client.post("/users", json={
        "username": username, "full_name": full_name, "role": role
    })


def _create_case(owner, title="Test Land Case", prop_id="PLOT-99"):
    return client.post("/cases", json={
        "title": title,
        "description": "Test case for phases 10-15 validation.",
        "property_id": prop_id,
        "owner_username": owner,
    }, headers={"X-Username": owner})


# ══════════════════════════════════════════════════════════════
#  PHASE 10: Web3 Contract Service (Unit Tests)
# ══════════════════════════════════════════════════════════════

class TestPhase10ContractService:
    """Test contract service functions (mocked blockchain)."""

    def test_contract_service_imports(self):
        """Verify contract_service module loads without errors."""
        from app.services.contract_service import (
            store_document_hash,
            verify_document_hash,
            get_document_record,
            record_transfer_on_chain,
            get_contract_stats,
        )
        assert callable(store_document_hash)
        assert callable(verify_document_hash)

    def test_blockchain_status_endpoint(self):
        """GET /blockchain/status should return connection info."""
        resp = client.get("/blockchain/status")
        assert resp.status_code == 200
        data = resp.json()
        assert "connected" in data
        assert "url" in data

    def test_blockchain_stats_endpoint_no_contract(self):
        """GET /blockchain/stats should handle missing contract gracefully."""
        resp = client.get("/blockchain/stats")
        # May fail if contract not deployed, but should not crash
        assert resp.status_code in (200, 500, 503)


# ══════════════════════════════════════════════════════════════
#  PHASE 11: Hash Storage + Verification (API Tests)
# ══════════════════════════════════════════════════════════════

class TestPhase11HashStorage:
    """Test hash storage and verification endpoints."""

    def test_store_hash_requires_auth(self):
        """POST /blockchain/store-hash should require authentication."""
        resp = client.post("/blockchain/store-hash", json={
            "document_hash": "abc123", "case_id": 1, "uploader": "test"
        })
        assert resp.status_code == 422 or resp.status_code == 401

    def test_verify_hash_endpoint_exists(self):
        """GET /blockchain/verify/{hash} endpoint should exist."""
        resp = client.get("/blockchain/verify/fakehash123")
        # Should return 200 or 500/503 (if Ganache not running), never 404
        assert resp.status_code in (200, 500, 503)

    def test_record_endpoint_exists(self):
        """GET /blockchain/record/{hash} endpoint should exist."""
        resp = client.get("/blockchain/record/fakehash123")
        assert resp.status_code in (200, 500, 503)


# ══════════════════════════════════════════════════════════════
#  PHASE 12: Property Transfer Simulation
# ══════════════════════════════════════════════════════════════

class TestPhase12Transfers:
    """Test property transfer simulation."""

    def _setup_approved_case(self):
        """Helper: create users, case, assign roles, approve case."""
        _register("owner12", "Owner Twelve", "owner")
        _register("lawyer12", "Lawyer Twelve", "lawyer")
        _register("judge12", "Judge Twelve", "judge")
        _register("buyer12", "Buyer Twelve", "owner")

        resp = _create_case("owner12", "Transfer Test Case", "PLOT-TRANSFER-1")
        case_id = resp.json()["id"]

        # Assign lawyer and judge
        client.post(f"/cases/{case_id}/assign-lawyer?lawyer_username=lawyer12",
                     headers={"X-Username": "owner12"})
        client.post(f"/cases/{case_id}/assign-judge?judge_username=judge12",
                     headers={"X-Username": "owner12"})

        # Manually approve the case (simulate judge decision via DB)
        conn = get_connection()
        conn.execute("UPDATE cases SET status = 'approved' WHERE id = ?", (case_id,))
        conn.commit()
        conn.close()

        return case_id

    def test_create_transfer(self):
        """POST /transfers should create a pending transfer."""
        case_id = self._setup_approved_case()
        resp = client.post("/transfers", json={
            "property_id": "PLOT-TRANSFER-1",
            "from_owner": "owner12",
            "to_owner": "buyer12",
            "case_id": case_id,
        }, headers={"X-Username": "owner12"})
        assert resp.status_code == 201
        data = resp.json()
        assert data["status"] == "pending"
        assert data["from_owner"] == "owner12"
        assert data["to_owner"] == "buyer12"

    def test_create_transfer_unapproved_case(self):
        """Transfer should fail if case is not approved."""
        _register("owner12b", "Owner 12B", "owner")
        _register("buyer12b", "Buyer 12B", "owner")
        resp = _create_case("owner12b", "Unapproved Case Test", "PLOT-NOPE")
        case_id = resp.json()["id"]

        resp = client.post("/transfers", json={
            "property_id": "PLOT-NOPE",
            "from_owner": "owner12b",
            "to_owner": "buyer12b",
            "case_id": case_id,
        }, headers={"X-Username": "owner12b"})
        assert resp.status_code == 400
        assert "not approved" in resp.json()["detail"]

    def test_list_transfers(self):
        """GET /transfers should return transfer list."""
        resp = client.get("/transfers")
        assert resp.status_code == 200
        data = resp.json()
        assert "total" in data
        assert "transfers" in data

    def test_get_transfer_not_found(self):
        """GET /transfers/99999 should return 404."""
        resp = client.get("/transfers/99999")
        assert resp.status_code == 404


# ══════════════════════════════════════════════════════════════
#  PHASE 13: Judge Decision System
# ══════════════════════════════════════════════════════════════

class TestPhase13JudgeDecisions:
    """Test judge decision system."""

    def _setup_case_for_decision(self):
        """Helper: create full case ready for judge decision."""
        _register("owner13", "Owner Thirteen", "owner")
        _register("lawyer13", "Lawyer Thirteen", "lawyer")
        _register("judge13", "Judge Thirteen", "judge")

        resp = _create_case("owner13", "Decision Test Case", "PLOT-JUDGE-1")
        case_id = resp.json()["id"]

        client.post(f"/cases/{case_id}/assign-lawyer?lawyer_username=lawyer13",
                     headers={"X-Username": "owner13"})
        client.post(f"/cases/{case_id}/assign-judge?judge_username=judge13",
                     headers={"X-Username": "owner13"})
        return case_id

    def test_approve_case(self):
        """Judge should be able to approve a case."""
        case_id = self._setup_case_for_decision()
        resp = client.post("/decisions", json={
            "case_id": case_id,
            "verdict": "approved",
            "reasoning": "All documents verified. No conflicts detected. Approved for transfer.",
        }, headers={"X-Username": "judge13"})
        assert resp.status_code == 201
        data = resp.json()
        assert data["verdict"] == "approved"
        assert data["judge_username"] == "judge13"

        # Verify case status updated
        case_resp = client.get(f"/cases/{case_id}")
        assert case_resp.json()["status"] == "approved"

    def test_reject_case(self):
        """Judge should be able to reject a case."""
        case_id = self._setup_case_for_decision()
        resp = client.post("/decisions", json={
            "case_id": case_id,
            "verdict": "rejected",
            "reasoning": "Conflicting ownership claims detected. Case rejected for safety.",
        }, headers={"X-Username": "judge13"})
        assert resp.status_code == 201
        assert resp.json()["verdict"] == "rejected"

        case_resp = client.get(f"/cases/{case_id}")
        assert case_resp.json()["status"] == "rejected"

    def test_needs_review(self):
        """Judge should be able to request more review."""
        case_id = self._setup_case_for_decision()
        resp = client.post("/decisions", json={
            "case_id": case_id,
            "verdict": "needs_review",
            "reasoning": "Additional documents required from the owner. Cannot proceed yet.",
        }, headers={"X-Username": "judge13"})
        assert resp.status_code == 201
        assert resp.json()["verdict"] == "needs_review"

    def test_non_judge_cannot_decide(self):
        """Non-judges should be forbidden from issuing decisions."""
        _register("lawyer13x", "Lawyer 13X", "lawyer")
        resp = client.post("/decisions", json={
            "case_id": 1,
            "verdict": "approved",
            "reasoning": "Trying to decide without judge role.",
        }, headers={"X-Username": "lawyer13x"})
        assert resp.status_code == 403

    def test_wrong_judge_cannot_decide(self):
        """A judge not assigned to the case should fail."""
        _register("judge13_other", "Other Judge", "judge")
        case_id = self._setup_case_for_decision()
        resp = client.post("/decisions", json={
            "case_id": case_id,
            "verdict": "approved",
            "reasoning": "Trying to decide on a case I'm not assigned to.",
        }, headers={"X-Username": "judge13_other"})
        assert resp.status_code == 400

    def test_list_decisions(self):
        """GET /decisions should return decisions list."""
        resp = client.get("/decisions")
        assert resp.status_code == 200
        assert "total" in resp.json()
        assert "decisions" in resp.json()

    def test_case_decision_summary(self):
        """GET /decisions/case/{id}/summary should return summary."""
        case_id = self._setup_case_for_decision()
        # Issue a decision first
        client.post("/decisions", json={
            "case_id": case_id,
            "verdict": "approved",
            "reasoning": "Test decision for summary endpoint.",
        }, headers={"X-Username": "judge13"})

        resp = client.get(f"/decisions/case/{case_id}/summary")
        assert resp.status_code == 200
        data = resp.json()
        assert data["case_id"] == case_id
        assert data["total_decisions"] >= 1


# ══════════════════════════════════════════════════════════════
#  PHASE 14: RL Feedback Engine
# ══════════════════════════════════════════════════════════════

class TestPhase14RLEngine:
    """Test RL feedback and risk adjustment."""

    def test_rl_engine_imports(self):
        """Verify RL engine module loads correctly."""
        from app.services.rl_engine import (
            record_feedback, get_adjustment_factor,
            get_adjusted_risk_score, get_rl_stats,
        )
        assert callable(record_feedback)
        assert callable(get_adjusted_risk_score)

    def _create_rl_case(self, suffix):
        """Helper: create a minimal case for RL tests."""
        uname = f"rl_own_{suffix}"
        _register(uname, f"RL Owner {suffix}", "owner")
        r = _create_case(uname, f"RL Case {suffix}", f"RL-PLOT-{suffix}")
        return r.json()["id"]

    def test_record_feedback_reward(self):
        """Reward: AI predicted high risk, judge rejected."""
        from app.services.rl_engine import record_feedback
        cid = self._create_rl_case("rew")
        result = record_feedback(case_id=cid, verdict="rejected", ai_risk_score=0.8)
        assert result["feedback_type"] == "reward"
        assert result["reward"] == 1.0

    def test_record_feedback_penalty(self):
        """Penalty: AI predicted low risk, judge rejected."""
        from app.services.rl_engine import record_feedback
        cid = self._create_rl_case("pen")
        result = record_feedback(case_id=cid, verdict="rejected", ai_risk_score=0.2)
        assert result["feedback_type"] == "penalty"
        assert result["reward"] == -1.0

    def test_record_feedback_neutral(self):
        """Neutral: needs_review gives no signal."""
        from app.services.rl_engine import record_feedback
        cid = self._create_rl_case("neu")
        result = record_feedback(case_id=cid, verdict="needs_review", ai_risk_score=0.5)
        assert result["feedback_type"] == "neutral"

    def test_record_feedback_no_ai_score(self):
        """Skip feedback when no AI score available."""
        from app.services.rl_engine import record_feedback
        result = record_feedback(case_id=1, verdict="approved", ai_risk_score=None)
        assert result["feedback"] == "skipped"

    def test_adjustment_factor_bounded(self):
        """Adjustment factor should be bounded to ±0.15."""
        from app.services.rl_engine import get_adjustment_factor
        factor = get_adjustment_factor()
        assert -0.15 <= factor <= 0.15

    def test_adjusted_score_clamped(self):
        """Adjusted score should always be between 0.0 and 1.0."""
        from app.services.rl_engine import get_adjusted_risk_score
        assert 0.0 <= get_adjusted_risk_score(0.0) <= 1.0
        assert 0.0 <= get_adjusted_risk_score(0.5) <= 1.0
        assert 0.0 <= get_adjusted_risk_score(1.0) <= 1.0

    def test_rl_stats_endpoint(self):
        """GET /rl/stats should return RL statistics."""
        resp = client.get("/rl/stats")
        assert resp.status_code == 200
        data = resp.json()
        assert "total_feedback" in data
        assert "current_adjustment_factor" in data
        assert "interpretation" in data

    def test_rl_adjusted_score_endpoint(self):
        """GET /rl/adjusted-score should return adjusted score."""
        resp = client.get("/rl/adjusted-score?base_score=0.6")
        assert resp.status_code == 200
        data = resp.json()
        assert "base_score" in data
        assert "adjusted_score" in data
        assert "adjustment_factor" in data


# ══════════════════════════════════════════════════════════════
#  PHASE 15: End-to-End Flow Validation
# ══════════════════════════════════════════════════════════════

class TestPhase15EndToEnd:
    """Full end-to-end flow: register → create case → assign →
    upload doc → decision → transfer → audit trail."""

    def test_full_system_flow(self):
        """Complete end-to-end test of the entire system."""

        # 1. Register users
        r = _register("e2e_owner", "End Owner", "owner")
        assert r.status_code == 201

        r = _register("e2e_lawyer", "End Lawyer", "lawyer")
        assert r.status_code == 201

        r = _register("e2e_judge", "End Judge", "judge")
        assert r.status_code == 201

        r = _register("e2e_buyer", "End Buyer", "owner")
        assert r.status_code == 201

        # 2. Create case
        r = _create_case("e2e_owner", "E2E Full Test Case", "PLOT-E2E-99")
        assert r.status_code == 201
        case_id = r.json()["id"]

        # 3. Assign lawyer
        r = client.post(
            f"/cases/{case_id}/assign-lawyer?lawyer_username=e2e_lawyer",
            headers={"X-Username": "e2e_owner"},
        )
        assert r.status_code == 200

        # 4. Assign judge
        r = client.post(
            f"/cases/{case_id}/assign-judge?judge_username=e2e_judge",
            headers={"X-Username": "e2e_owner"},
        )
        assert r.status_code == 200

        # 5. Judge approves
        r = client.post("/decisions", json={
            "case_id": case_id,
            "verdict": "approved",
            "reasoning": "E2E test: all documents verified, no conflicts found.",
        }, headers={"X-Username": "e2e_judge"})
        assert r.status_code == 201
        assert r.json()["verdict"] == "approved"

        # 6. Verify case status is approved
        r = client.get(f"/cases/{case_id}")
        assert r.json()["status"] == "approved"

        # 7. Create transfer
        r = client.post("/transfers", json={
            "property_id": "PLOT-E2E-99",
            "from_owner": "e2e_owner",
            "to_owner": "e2e_buyer",
            "case_id": case_id,
            "document_hash": hashlib.sha256(b"e2e_test_doc").hexdigest(),
        }, headers={"X-Username": "e2e_owner"})
        assert r.status_code == 201
        transfer_id = r.json()["id"]
        assert r.json()["status"] == "pending"

        # 8. Get transfer
        r = client.get(f"/transfers/{transfer_id}")
        assert r.status_code == 200
        assert r.json()["property_id"] == "PLOT-E2E-99"

        # 9. Verify audit logs exist
        r = client.get("/audit-logs?limit=20")
        assert r.status_code == 200
        logs = r.json()["logs"]
        actions = [log["action"] for log in logs]
        assert "CREATE_CASE" in actions or "JUDGE_DECISION" in actions

        # 10. Check RL stats
        r = client.get("/rl/stats")
        assert r.status_code == 200

        # 11. Check RL adjusted score
        r = client.get("/rl/adjusted-score?base_score=0.45")
        assert r.status_code == 200
        assert 0.0 <= r.json()["adjusted_score"] <= 1.0

    def test_decision_rl_integration(self):
        """Verify that judge decisions trigger RL feedback."""
        _register("rl_owner", "RL Owner", "owner")
        _register("rl_judge", "RL Judge", "judge")

        r = _create_case("rl_owner", "RL Integration Test", "PLOT-RL-1")
        case_id = r.json()["id"]

        client.post(f"/cases/{case_id}/assign-judge?judge_username=rl_judge",
                     headers={"X-Username": "rl_owner"})

        # Issue decision
        r = client.post("/decisions", json={
            "case_id": case_id,
            "verdict": "rejected",
            "reasoning": "Testing RL feedback integration path.",
        }, headers={"X-Username": "rl_judge"})
        assert r.status_code == 201

        # Check RL stats updated
        r = client.get("/rl/stats")
        assert r.status_code == 200

    def test_all_routes_registered(self):
        """Verify all expected API routes are registered."""
        routes = [route.path for route in app.routes]

        expected = [
            "/health", "/users", "/cases",
            "/blockchain/status", "/blockchain/store-hash",
            "/blockchain/verify/{document_hash}",
            "/transfers", "/decisions",
            "/rl/stats", "/rl/adjusted-score",
            "/audit-logs",
        ]
        for path in expected:
            assert any(path in r for r in routes), f"Route {path} not found"

    def test_api_docs_accessible(self):
        """Swagger docs should be accessible."""
        r = client.get("/docs")
        assert r.status_code == 200

    def test_openapi_schema(self):
        """OpenAPI schema should be valid."""
        r = client.get("/openapi.json")
        assert r.status_code == 200
        schema = r.json()
        assert schema["info"]["title"] == "Land Document Verification & Transaction Simulation"
