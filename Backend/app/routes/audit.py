"""
Audit log routes.

Provides read-only access to the centralized audit trail.
Useful for accountability — who did what and when.
"""

from fastapi import APIRouter, Query
from typing import Optional

from app.database import get_connection

router = APIRouter(prefix="/audit-logs", tags=["Audit Logs"])


@router.get("", summary="List audit logs")
def list_audit_logs(
    action: Optional[str] = Query(None, description="Filter by action type"),
    performed_by: Optional[str] = Query(None, description="Filter by username"),
    limit: int = Query(50, ge=1, le=500, description="Max records to return"),
):
    """
    Returns recent audit log entries, newest first.
    Optionally filter by action type or username.
    """
    conn = get_connection()
    cursor = conn.cursor()

    query = "SELECT * FROM audit_logs WHERE 1=1"
    params = []

    if action:
        query += " AND action = ?"
        params.append(action)
    if performed_by:
        query += " AND performed_by = ?"
        params.append(performed_by)

    query += " ORDER BY timestamp DESC LIMIT ?"
    params.append(limit)

    cursor.execute(query, params)
    rows = cursor.fetchall()
    conn.close()

    logs = [dict(row) for row in rows]
    return {"total": len(logs), "logs": logs}
