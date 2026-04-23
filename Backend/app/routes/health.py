"""
Health-check and system-info routes.
Used to verify the server is running and the database is reachable.
"""

import sqlite3
from datetime import datetime, timezone
from fastapi import APIRouter
from app.config import APP_VERSION, DATABASE_PATH
from app.database import get_connection

router = APIRouter(tags=["Health"])


@router.get("/", summary="Root endpoint")
def root():
    """Welcome message and basic system info."""
    return {
        "message": "Land Document Verification API is running.",
        "version": APP_VERSION,
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }


@router.get("/health", summary="Health check")
def health_check():
    """
    Returns the health status of the API and its database connection.
    """
    db_status = "healthy"
    db_error = None

    try:
        conn = get_connection()
        conn.execute("SELECT 1")
        conn.close()
    except sqlite3.Error as e:
        db_status = "unhealthy"
        db_error = str(e)

    return {
        "status": "ok" if db_status == "healthy" else "degraded",
        "database": db_status,
        "database_path": DATABASE_PATH,
        "error": db_error,
        "version": APP_VERSION,
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }
