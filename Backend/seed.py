"""
Database seed script.
Creates demo users and a sample case so the frontend can work immediately.

Usage:  python seed.py
"""

import os
import sys

# Add the Backend directory to the path so we can import app modules
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from app.database import init_db, get_connection


def seed():
    """Populate the database with demo users and a sample case."""
    # Ensure tables exist
    init_db()

    conn = get_connection()
    cursor = conn.cursor()

    # ── Seed Users ────────────────────────────────────────────
    users = [
        ("e2e_owner",  "Demo Owner",  "owner"),
        ("e2e_lawyer", "Demo Lawyer", "lawyer"),
        ("e2e_judge",  "Demo Judge",  "judge"),
    ]

    for username, full_name, role in users:
        cursor.execute("SELECT id FROM users WHERE username = ?", (username,))
        if cursor.fetchone() is None:
            cursor.execute(
                "INSERT INTO users (username, full_name, role) VALUES (?, ?, ?)",
                (username, full_name, role),
            )
            print(f"  [+] Created user: {username} ({role})")
        else:
            print(f"  [=] User already exists: {username}")

    conn.commit()

    # ── Seed a Demo Case ─────────────────────────────────────
    cursor.execute("SELECT id FROM cases WHERE id = 1")
    if cursor.fetchone() is None:
        cursor.execute("""
            INSERT INTO cases (title, description, property_id, owner_username, assigned_lawyer, assigned_judge, status)
            VALUES (?, ?, ?, ?, ?, ?, ?)
        """, (
            "Demo Land Verification Case",
            "Sample case for testing the document upload, OCR, NLP, and AI pipeline.",
            "PROP-001",
            "e2e_owner",
            "e2e_lawyer",
            "e2e_judge",
            "open",
        ))
        print("  [+] Created demo case #1")
    else:
        print("  [=] Case #1 already exists")

    conn.commit()
    conn.close()

    print("\n[OK] Database seeded successfully!")
    print("   Users: e2e_owner, e2e_lawyer, e2e_judge")
    print("   Case:  #1 (Demo Land Verification Case)")


if __name__ == "__main__":
    seed()
