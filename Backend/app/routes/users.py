"""
User management routes (Phase 3).

Endpoints:
    POST   /users           — Register a new user
    GET    /users           — List all users (optional role filter)
    GET    /users/{username} — Get a single user
    PUT    /users/{username} — Update a user
    DELETE /users/{username} — Deactivate a user (soft delete)
"""

from fastapi import APIRouter, HTTPException, status, Query
from typing import Optional

from app.database import get_connection, log_audit
from app.models.user import (
    UserCreate, UserUpdate, UserResponse, UserListResponse, UserRole,
)

router = APIRouter(prefix="/users", tags=["Users"])


# ── POST /users — Register ───────────────────────────────────
@router.post(
    "",
    response_model=UserResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Register a new user",
)
def create_user(payload: UserCreate):
    """
    Register a new user with a unique username and role (owner/lawyer/judge).
    """
    conn = get_connection()
    cursor = conn.cursor()

    # Check for duplicate username
    cursor.execute("SELECT id FROM users WHERE username = ?", (payload.username,))
    if cursor.fetchone():
        conn.close()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Username '{payload.username}' already exists.",
        )

    # Insert the new user
    cursor.execute(
        "INSERT INTO users (username, full_name, role) VALUES (?, ?, ?)",
        (payload.username, payload.full_name, payload.role.value),
    )
    conn.commit()
    user_id = cursor.lastrowid

    # Fetch the created user
    cursor.execute("SELECT * FROM users WHERE id = ?", (user_id,))
    user = dict(cursor.fetchone())
    conn.close()

    # Audit log
    log_audit(
        action="REGISTER_USER",
        performed_by=payload.username,
        role=payload.role.value,
        details=f"Registered user '{payload.full_name}' as {payload.role.value}",
    )

    # SQLite stores is_active as int; convert to bool for response
    user["is_active"] = bool(user["is_active"])
    return user


# ── GET /users — List ────────────────────────────────────────
@router.get("", response_model=UserListResponse, summary="List all users")
def list_users(
    role: Optional[UserRole] = Query(None, description="Filter by role"),
):
    """
    Returns all registered users. Optionally filter by role.
    """
    conn = get_connection()
    cursor = conn.cursor()

    if role:
        cursor.execute("SELECT * FROM users WHERE role = ? ORDER BY created_at DESC", (role.value,))
    else:
        cursor.execute("SELECT * FROM users ORDER BY created_at DESC")

    rows = cursor.fetchall()
    conn.close()

    users = []
    for row in rows:
        u = dict(row)
        u["is_active"] = bool(u["is_active"])
        users.append(u)

    return {"total": len(users), "users": users}


# ── GET /users/{username} — Detail ───────────────────────────
@router.get("/{username}", response_model=UserResponse, summary="Get a user")
def get_user(username: str):
    """
    Returns a single user by username.
    """
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM users WHERE username = ?", (username,))
    row = cursor.fetchone()
    conn.close()

    if row is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"User '{username}' not found.",
        )

    user = dict(row)
    user["is_active"] = bool(user["is_active"])
    return user


# ── PUT /users/{username} — Update ───────────────────────────
@router.put("/{username}", response_model=UserResponse, summary="Update a user")
def update_user(username: str, payload: UserUpdate):
    """
    Update a user's full_name or role.
    """
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM users WHERE username = ?", (username,))
    existing = cursor.fetchone()

    if existing is None:
        conn.close()
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"User '{username}' not found.",
        )

    # Build dynamic update
    updates = {}
    if payload.full_name is not None:
        updates["full_name"] = payload.full_name
    if payload.role is not None:
        updates["role"] = payload.role.value

    if not updates:
        conn.close()
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No fields to update.",
        )

    set_clause = ", ".join(f"{k} = ?" for k in updates)
    values = list(updates.values()) + [username]
    cursor.execute(f"UPDATE users SET {set_clause} WHERE username = ?", values)
    conn.commit()

    # Fetch updated record
    cursor.execute("SELECT * FROM users WHERE username = ?", (username,))
    user = dict(cursor.fetchone())
    conn.close()

    log_audit(
        action="UPDATE_USER",
        performed_by=username,
        role=user["role"],
        details=f"Updated fields: {', '.join(updates.keys())}",
    )

    user["is_active"] = bool(user["is_active"])
    return user


# ── DELETE /users/{username} — Soft delete ───────────────────
@router.delete("/{username}", summary="Deactivate a user")
def deactivate_user(username: str):
    """
    Soft-delete a user by setting is_active = 0.
    The user record is preserved for audit purposes.
    """
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM users WHERE username = ?", (username,))
    existing = cursor.fetchone()

    if existing is None:
        conn.close()
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"User '{username}' not found.",
        )

    cursor.execute("UPDATE users SET is_active = 0 WHERE username = ?", (username,))
    conn.commit()
    conn.close()

    log_audit(
        action="DEACTIVATE_USER",
        performed_by=username,
        role=existing["role"],
        details=f"User '{username}' deactivated",
    )

    return {"message": f"User '{username}' has been deactivated."}
