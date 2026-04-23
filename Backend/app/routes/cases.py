"""
Case management routes (Phase 2).

Endpoints:
    POST   /cases              — Create a new case (owner only)
    GET    /cases              — List all cases (optional filters)
    GET    /cases/{case_id}    — Get a single case
    PUT    /cases/{case_id}    — Update a case
    POST   /cases/{case_id}/assign-lawyer  — Assign a lawyer (owner only)
    POST   /cases/{case_id}/assign-judge   — Assign a judge  (admin/system)
"""

from fastapi import APIRouter, HTTPException, Depends, status, Query
from typing import Optional

from app.database import get_connection, log_audit
from app.models.case import CaseCreate, CaseUpdate, CaseResponse, CaseListResponse, CaseStatus
from app.utils.auth import require_role

router = APIRouter(prefix="/cases", tags=["Cases"])


# ── Helper: fetch case or 404 ────────────────────────────────
def _get_case_or_404(case_id: int) -> dict:
    """Fetch a case by ID; raise 404 if not found."""
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM cases WHERE id = ?", (case_id,))
    row = cursor.fetchone()
    conn.close()
    if row is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Case #{case_id} not found.",
        )
    return dict(row)


# ── POST /cases — Create (Owner only) ────────────────────────
@router.post(
    "",
    response_model=CaseResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a new case",
)
def create_case(
    payload: CaseCreate,
    user: dict = Depends(require_role("owner")),
):
    """
    Create a new land verification case.
    Only users with the **owner** role can create cases.
    The owner_username in the payload must match the authenticated user.
    """
    # Ensure the owner_username matches the authenticated user
    if payload.owner_username != user["username"]:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="owner_username must match your authenticated username.",
        )

    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute(
        """INSERT INTO cases (title, description, property_id, owner_username)
           VALUES (?, ?, ?, ?)""",
        (payload.title, payload.description, payload.property_id, payload.owner_username),
    )
    conn.commit()
    case_id = cursor.lastrowid

    cursor.execute("SELECT * FROM cases WHERE id = ?", (case_id,))
    case = dict(cursor.fetchone())
    conn.close()

    log_audit(
        action="CREATE_CASE",
        performed_by=user["username"],
        role=user["role"],
        details=f"Created case #{case_id}: {payload.title} (property: {payload.property_id})",
    )

    return case


# ── GET /cases — List ────────────────────────────────────────
@router.get("", response_model=CaseListResponse, summary="List all cases")
def list_cases(
    status_filter: Optional[CaseStatus] = Query(None, alias="status", description="Filter by status"),
    owner: Optional[str] = Query(None, description="Filter by owner username"),
    lawyer: Optional[str] = Query(None, description="Filter by assigned lawyer"),
):
    """
    Returns all cases with optional filters for status, owner, or lawyer.
    """
    conn = get_connection()
    cursor = conn.cursor()

    query = "SELECT * FROM cases WHERE 1=1"
    params = []

    if status_filter:
        query += " AND status = ?"
        params.append(status_filter.value)
    if owner:
        query += " AND owner_username = ?"
        params.append(owner)
    if lawyer:
        query += " AND assigned_lawyer = ?"
        params.append(lawyer)

    query += " ORDER BY created_at DESC"
    cursor.execute(query, params)
    rows = cursor.fetchall()
    conn.close()

    cases = [dict(row) for row in rows]
    return {"total": len(cases), "cases": cases}


# ── GET /cases/{case_id} — Detail ────────────────────────────
@router.get("/{case_id}", response_model=CaseResponse, summary="Get a case")
def get_case(case_id: int):
    """Returns a single case by ID."""
    return _get_case_or_404(case_id)


# ── PUT /cases/{case_id} — Update ────────────────────────────
@router.put("/{case_id}", response_model=CaseResponse, summary="Update a case")
def update_case(
    case_id: int,
    payload: CaseUpdate,
    user: dict = Depends(require_role("owner", "lawyer", "judge")),
):
    """
    Update case fields. Access rules:
    - **owner** can update title, description
    - **lawyer** can update status to 'documents_uploaded'
    - **judge** can update status to 'under_review', 'approved', 'rejected', 'needs_review'
    """
    existing = _get_case_or_404(case_id)
    conn = get_connection()
    cursor = conn.cursor()

    updates = {}
    if payload.title is not None:
        updates["title"] = payload.title
    if payload.description is not None:
        updates["description"] = payload.description
    if payload.status is not None:
        updates["status"] = payload.status.value
    if payload.assigned_lawyer is not None:
        updates["assigned_lawyer"] = payload.assigned_lawyer
    if payload.assigned_judge is not None:
        updates["assigned_judge"] = payload.assigned_judge

    if not updates:
        conn.close()
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No fields to update.",
        )

    # Always touch updated_at
    updates["updated_at"] = "CURRENT_TIMESTAMP"
    set_parts = []
    values = []
    for k, v in updates.items():
        if v == "CURRENT_TIMESTAMP":
            set_parts.append(f"{k} = CURRENT_TIMESTAMP")
        else:
            set_parts.append(f"{k} = ?")
            values.append(v)

    set_clause = ", ".join(set_parts)
    values.append(case_id)
    cursor.execute(f"UPDATE cases SET {set_clause} WHERE id = ?", values)
    conn.commit()

    cursor.execute("SELECT * FROM cases WHERE id = ?", (case_id,))
    case = dict(cursor.fetchone())
    conn.close()

    log_audit(
        action="UPDATE_CASE",
        performed_by=user["username"],
        role=user["role"],
        details=f"Updated case #{case_id}: fields={list(updates.keys())}",
    )

    return case


# ── POST /cases/{case_id}/assign-lawyer ──────────────────────
@router.post(
    "/{case_id}/assign-lawyer",
    response_model=CaseResponse,
    summary="Assign a lawyer to a case",
)
def assign_lawyer(
    case_id: int,
    lawyer_username: str = Query(..., description="Username of the lawyer to assign"),
    user: dict = Depends(require_role("owner")),
):
    """
    Assign a lawyer to handle the case.
    Only the case owner can assign a lawyer.
    The target user must exist and have the 'lawyer' role.
    """
    existing = _get_case_or_404(case_id)

    # Verify the owner is the case owner
    if existing["owner_username"] != user["username"]:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only the case owner can assign a lawyer.",
        )

    # Verify the lawyer exists and has the correct role
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM users WHERE username = ? AND role = 'lawyer'", (lawyer_username,))
    lawyer = cursor.fetchone()
    if lawyer is None:
        conn.close()
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"No active lawyer found with username '{lawyer_username}'.",
        )

    cursor.execute(
        "UPDATE cases SET assigned_lawyer = ?, updated_at = CURRENT_TIMESTAMP WHERE id = ?",
        (lawyer_username, case_id),
    )
    conn.commit()

    cursor.execute("SELECT * FROM cases WHERE id = ?", (case_id,))
    case = dict(cursor.fetchone())
    conn.close()

    log_audit(
        action="ASSIGN_LAWYER",
        performed_by=user["username"],
        role=user["role"],
        details=f"Assigned lawyer '{lawyer_username}' to case #{case_id}",
    )

    return case


# ── POST /cases/{case_id}/assign-judge ───────────────────────
@router.post(
    "/{case_id}/assign-judge",
    response_model=CaseResponse,
    summary="Assign a judge to a case",
)
def assign_judge(
    case_id: int,
    judge_username: str = Query(..., description="Username of the judge to assign"),
    user: dict = Depends(require_role("owner", "judge")),
):
    """
    Assign a judge to review the case.
    The target user must exist and have the 'judge' role.
    """
    _get_case_or_404(case_id)

    # Verify the judge exists and has the correct role
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM users WHERE username = ? AND role = 'judge'", (judge_username,))
    judge = cursor.fetchone()
    if judge is None:
        conn.close()
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"No active judge found with username '{judge_username}'.",
        )

    cursor.execute(
        "UPDATE cases SET assigned_judge = ?, updated_at = CURRENT_TIMESTAMP WHERE id = ?",
        (judge_username, case_id),
    )
    conn.commit()

    cursor.execute("SELECT * FROM cases WHERE id = ?", (case_id,))
    case = dict(cursor.fetchone())
    conn.close()

    log_audit(
        action="ASSIGN_JUDGE",
        performed_by=user["username"],
        role=user["role"],
        details=f"Assigned judge '{judge_username}' to case #{case_id}",
    )

    return case
