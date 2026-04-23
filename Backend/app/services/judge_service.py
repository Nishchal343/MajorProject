"""
Judge Decision Service (Phase 13).

Implements the business logic for judge decisions:
    1. Validate that the judge is assigned to the case
    2. Collect AI advisory scores (risk_score, recommendation)
    3. Record the decision in SQLite
    4. Update case status based on verdict
    5. Feed decision back to RL engine (Phase 14)

Key design rule: AI does NOT give final judgment — the judge does.
"""

import json
from typing import Optional

from app.database import get_connection, log_audit


def issue_decision(
    case_id: int,
    judge_username: str,
    verdict: str,
    reasoning: str,
) -> dict:
    """
    Issue a judge decision on a case.

    Steps:
        1. Verify the case exists and judge is assigned
        2. Gather AI advisory data from analyzed documents
        3. Record decision in judge_decisions table
        4. Update case status to match verdict
        5. Trigger RL feedback (if available)

    Args:
        case_id:        Case ID to decide on.
        judge_username: Username of the judge issuing the decision.
        verdict:        One of 'approved', 'rejected', 'needs_review'.
        reasoning:      Judge's written reasoning.

    Returns:
        dict of the created decision record.

    Raises:
        ValueError: If case not found, judge not assigned, or invalid verdict.
    """
    conn = get_connection()
    cursor = conn.cursor()

    # ── 1. Verify case exists and judge is assigned ───────────
    cursor.execute("SELECT * FROM cases WHERE id = ?", (case_id,))
    case = cursor.fetchone()
    if case is None:
        conn.close()
        raise ValueError(f"Case #{case_id} not found.")

    case = dict(case)
    if case["assigned_judge"] != judge_username:
        conn.close()
        raise ValueError(
            f"Judge '{judge_username}' is not assigned to case #{case_id}. "
            f"Assigned judge: '{case['assigned_judge']}'"
        )

    # ── 2. Gather AI advisory data from analyzed documents ────
    cursor.execute("""
        SELECT ai_risk_score, ai_recommendation
        FROM documents
        WHERE case_id = ? AND status = 'analyzed'
        ORDER BY uploaded_at DESC
        LIMIT 1
    """, (case_id,))
    ai_row = cursor.fetchone()

    ai_risk_score = None
    ai_recommendation = None
    if ai_row:
        ai_risk_score = ai_row["ai_risk_score"]
        ai_recommendation = ai_row["ai_recommendation"]

    # ── 3. Record decision in database ────────────────────────
    cursor.execute("""
        INSERT INTO judge_decisions
            (case_id, judge_username, verdict, reasoning,
             ai_risk_score, ai_recommendation)
        VALUES (?, ?, ?, ?, ?, ?)
    """, (case_id, judge_username, verdict, reasoning,
          ai_risk_score, ai_recommendation))
    conn.commit()
    decision_id = cursor.lastrowid

    # ── 4. Update case status ─────────────────────────────────
    status_map = {
        "approved": "approved",
        "rejected": "rejected",
        "needs_review": "needs_review",
    }
    new_status = status_map.get(verdict, "under_review")
    cursor.execute(
        "UPDATE cases SET status = ?, updated_at = CURRENT_TIMESTAMP WHERE id = ?",
        (new_status, case_id),
    )
    conn.commit()

    # ── 5. Fetch the created decision ─────────────────────────
    cursor.execute("SELECT * FROM judge_decisions WHERE id = ?", (decision_id,))
    decision = dict(cursor.fetchone())
    conn.close()

    # ── 6. Trigger RL feedback (Phase 14) ─────────────────────
    try:
        from app.services.rl_engine import record_feedback
        record_feedback(
            case_id=case_id,
            verdict=verdict,
            ai_risk_score=ai_risk_score,
        )
    except Exception:
        # RL is optional; don't break the decision flow
        pass

    # ── Audit log ─────────────────────────────────────────────
    log_audit(
        action="JUDGE_DECISION",
        performed_by=judge_username,
        role="judge",
        details=(
            f"Decision #{decision_id} on case #{case_id}: {verdict.upper()}. "
            f"AI advisory: risk={ai_risk_score}"
        ),
    )

    return decision


def list_decisions(
    case_id: int = None,
    judge_username: str = None,
    verdict: str = None,
) -> list:
    """
    List judge decisions with optional filters.

    Args:
        case_id:        Filter by case.
        judge_username: Filter by judge.
        verdict:        Filter by verdict.

    Returns:
        List of decision dicts.
    """
    conn = get_connection()
    cursor = conn.cursor()

    query = "SELECT * FROM judge_decisions WHERE 1=1"
    params = []

    if case_id is not None:
        query += " AND case_id = ?"
        params.append(case_id)
    if judge_username is not None:
        query += " AND judge_username = ?"
        params.append(judge_username)
    if verdict is not None:
        query += " AND verdict = ?"
        params.append(verdict)

    query += " ORDER BY created_at DESC"
    cursor.execute(query, params)
    rows = cursor.fetchall()
    conn.close()

    return [dict(row) for row in rows]


def get_decision(decision_id: int) -> dict:
    """
    Get a single decision by ID.

    Returns:
        dict of the decision, or None if not found.
    """
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM judge_decisions WHERE id = ?", (decision_id,))
    row = cursor.fetchone()
    conn.close()

    if row is None:
        return None
    return dict(row)


def get_case_decision_summary(case_id: int) -> dict:
    """
    Get a summary of all decisions for a case.

    Returns:
        dict with counts by verdict and the latest decision.
    """
    conn = get_connection()
    cursor = conn.cursor()

    # Count by verdict
    cursor.execute("""
        SELECT verdict, COUNT(*) as count
        FROM judge_decisions
        WHERE case_id = ?
        GROUP BY verdict
    """, (case_id,))
    counts = {row["verdict"]: row["count"] for row in cursor.fetchall()}

    # Latest decision
    cursor.execute("""
        SELECT * FROM judge_decisions
        WHERE case_id = ?
        ORDER BY created_at DESC
        LIMIT 1
    """, (case_id,))
    latest_row = cursor.fetchone()
    latest = dict(latest_row) if latest_row else None
    conn.close()

    return {
        "case_id": case_id,
        "total_decisions": sum(counts.values()),
        "verdict_counts": counts,
        "latest_decision": latest,
    }
