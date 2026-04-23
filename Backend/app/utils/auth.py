"""
Role-based access control utilities.

Provides a FastAPI dependency that extracts and validates the current user
from request headers. This keeps routes clean and security centralized.

Usage in routes:
    from app.utils.auth import require_role

    @router.post("/cases")
    def create_case(user=Depends(require_role("owner"))):
        ...
"""

from fastapi import Header, HTTPException, status
from app.database import get_connection


def get_current_user(x_username: str = Header(..., description="Username of the requester")):
    """
    FastAPI dependency: extracts the user from the X-Username header.

    In a production system this would be a JWT/OAuth token.
    For this simulation, we use a simple header-based identity.

    Raises 401 if the user is not found or inactive.
    """
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM users WHERE username = ?", (x_username,))
    user = cursor.fetchone()
    conn.close()

    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=f"User '{x_username}' not found. Register first.",
        )

    if not user["is_active"]:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"User '{x_username}' is deactivated.",
        )

    # Return as dict for easy access in route handlers
    return dict(user)


def require_role(*allowed_roles: str):
    """
    Returns a FastAPI dependency that checks if the current user
    has one of the allowed roles.

    Example:
        @router.post("/cases")
        def create_case(user=Depends(require_role("owner"))):
            ...

    Raises 403 if the user's role is not in allowed_roles.
    """
    def _dependency(x_username: str = Header(..., description="Username of the requester")):
        user = get_current_user(x_username)
        if user["role"] not in allowed_roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=(
                    f"Role '{user['role']}' is not authorized. "
                    f"Required: {', '.join(allowed_roles)}"
                ),
            )
        return user

    return _dependency
