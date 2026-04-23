"""
Phase 1 Tests: Verify server setup, health endpoints, and database initialization.
Run with:  python -m pytest tests/test_phase1.py -v
"""

import urllib.request
import json
import subprocess
import time
import sys
import os

# Add project root to path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def test_config_values():
    """Test that configuration values are set correctly."""
    from app.config import APP_TITLE, APP_VERSION, HOST, PORT, DATABASE_PATH

    assert APP_TITLE == "Land Document Verification & Transaction Simulation"
    assert APP_VERSION == "0.1.0"
    assert HOST == "127.0.0.1"
    assert PORT == 8000
    assert "land_records.db" in DATABASE_PATH


def test_database_initialization():
    """Test that the database can be initialized and tables are created."""
    from app.database import init_db, get_connection

    init_db()
    conn = get_connection()
    cursor = conn.cursor()

    # Check that audit_logs table exists
    cursor.execute("""
        SELECT name FROM sqlite_master
        WHERE type='table' AND name='audit_logs'
    """)
    result = cursor.fetchone()
    conn.close()

    assert result is not None, "audit_logs table should exist after init_db()"


def test_database_connection():
    """Test that we can connect to the database and execute queries."""
    from app.database import get_connection

    conn = get_connection()

    # Verify row_factory is set (dict-like access)
    cursor = conn.cursor()
    cursor.execute("SELECT 1 AS test_val")
    row = cursor.fetchone()
    conn.close()

    assert row["test_val"] == 1, "Row factory should enable dict-like access"


def test_audit_log_insert():
    """Test inserting and reading an audit log entry."""
    from app.database import get_connection, init_db

    init_db()
    conn = get_connection()
    cursor = conn.cursor()

    # Insert a test log
    cursor.execute("""
        INSERT INTO audit_logs (action, performed_by, role, details)
        VALUES (?, ?, ?, ?)
    """, ("TEST_ACTION", "test_user", "tester", "Phase 1 test entry"))
    conn.commit()

    # Read it back
    cursor.execute("""
        SELECT * FROM audit_logs WHERE action = 'TEST_ACTION'
        ORDER BY id DESC LIMIT 1
    """)
    row = cursor.fetchone()
    conn.close()

    assert row is not None
    assert row["performed_by"] == "test_user"
    assert row["role"] == "tester"
    assert row["details"] == "Phase 1 test entry"


if __name__ == "__main__":
    """Run tests manually without pytest."""
    tests = [
        test_config_values,
        test_database_initialization,
        test_database_connection,
        test_audit_log_insert,
    ]

    passed = 0
    failed = 0

    for test in tests:
        try:
            test()
            print(f"  [PASS] {test.__name__}")
            passed += 1
        except Exception as e:
            print(f"  [FAIL] {test.__name__}: {e}")
            failed += 1

    print(f"\nResults: {passed} passed, {failed} failed")
