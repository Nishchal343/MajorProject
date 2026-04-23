"""
Database initialization and connection utilities.
Uses SQLite via Python's built-in sqlite3 module.

Tables managed:
    - audit_logs          (Phase 1)
    - users               (Phase 3)
    - cases               (Phase 2)
    - documents           (Phase 4)
    - property_transfers  (Phase 12)
    - judge_decisions     (Phase 13)
    - rl_feedback         (Phase 14)
"""

import os
import sqlite3
from app.config import DATABASE_PATH


def get_connection() -> sqlite3.Connection:
    """
    Returns a new SQLite connection.
    Row factory is set so rows behave like dictionaries.
    """
    # Ensure the data directory exists
    os.makedirs(os.path.dirname(DATABASE_PATH), exist_ok=True)

    conn = sqlite3.connect(DATABASE_PATH)
    conn.row_factory = sqlite3.Row          # access columns by name
    conn.execute("PRAGMA journal_mode=WAL")  # better concurrent reads
    conn.execute("PRAGMA foreign_keys=ON")   # enforce FK constraints
    return conn


def log_audit(action: str, performed_by: str, role: str = None, details: str = None) -> None:
    """
    Insert a row into audit_logs.
    Call this from any service/route to record accountability.

    Args:
        action:       Short action label (e.g. "CREATE_CASE", "REGISTER_USER")
        performed_by: Username of the actor
        role:         Role of the actor (owner/lawyer/judge)
        details:      Free-text extra info
    """
    conn = get_connection()
    conn.execute(
        "INSERT INTO audit_logs (action, performed_by, role, details) VALUES (?, ?, ?, ?)",
        (action, performed_by, role, details),
    )
    conn.commit()
    conn.close()


def init_db() -> None:
    """
    Creates all tables if they don't already exist.
    Called once at application startup.
    """
    conn = get_connection()
    cursor = conn.cursor()

    # ── Audit Log Table (Phase 1) ─────────────────────────────
    # Centralized audit trail: who did what, and when.
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS audit_logs (
            id           INTEGER PRIMARY KEY AUTOINCREMENT,
            action       TEXT NOT NULL,
            performed_by TEXT NOT NULL,
            role         TEXT,
            details      TEXT,
            timestamp    DATETIME DEFAULT CURRENT_TIMESTAMP
        )
    """)

    # ── Users Table (Phase 3) ─────────────────────────────────
    # Stores registered users with their roles.
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            username    TEXT NOT NULL UNIQUE,
            full_name   TEXT NOT NULL,
            role        TEXT NOT NULL CHECK(role IN ('owner', 'lawyer', 'judge')),
            is_active   INTEGER DEFAULT 1,
            created_at  DATETIME DEFAULT CURRENT_TIMESTAMP
        )
    """)

    # ── Cases Table (Phase 2) ─────────────────────────────────
    # Each case represents a land verification / dispute.
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS cases (
            id              INTEGER PRIMARY KEY AUTOINCREMENT,
            title           TEXT NOT NULL,
            description     TEXT NOT NULL,
            property_id     TEXT NOT NULL,
            owner_username  TEXT NOT NULL,
            assigned_lawyer TEXT,
            assigned_judge  TEXT,
            status          TEXT NOT NULL DEFAULT 'open'
                            CHECK(status IN (
                                'open', 'documents_uploaded', 'under_review',
                                'approved', 'rejected', 'needs_review'
                            )),
            created_at      DATETIME DEFAULT CURRENT_TIMESTAMP,
            updated_at      DATETIME DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (owner_username)  REFERENCES users(username),
            FOREIGN KEY (assigned_lawyer) REFERENCES users(username),
            FOREIGN KEY (assigned_judge)  REFERENCES users(username)
        )
    """)

    # ── Documents Table (Phase 4) ──────────────────────────────
    # Stores uploaded documents and their processing results.
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS documents (
            id              INTEGER PRIMARY KEY AUTOINCREMENT,
            case_id         INTEGER NOT NULL,
            filename        TEXT NOT NULL,
            original_name   TEXT NOT NULL,
            file_path       TEXT NOT NULL,
            file_size       INTEGER NOT NULL,
            mime_type       TEXT NOT NULL,
            sha256_hash     TEXT,
            ocr_text        TEXT,
            nlp_entities    TEXT,
            ai_risk_score   REAL,
            ai_recommendation TEXT,
            status          TEXT NOT NULL DEFAULT 'uploaded'
                            CHECK(status IN (
                                'uploaded', 'ocr_done', 'nlp_done',
                                'analyzed', 'error'
                            )),
            uploaded_by     TEXT NOT NULL,
            uploaded_at     DATETIME DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (case_id)     REFERENCES cases(id),
            FOREIGN KEY (uploaded_by) REFERENCES users(username)
        )
    """)

    # ── Property Transfers Table (Phase 12) ────────────────────
    # Records simulated property ownership transfers.
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS property_transfers (
            id              INTEGER PRIMARY KEY AUTOINCREMENT,
            property_id     TEXT NOT NULL,
            from_owner      TEXT NOT NULL,
            to_owner        TEXT NOT NULL,
            case_id         INTEGER NOT NULL,
            document_hash   TEXT,
            tx_hash         TEXT,
            block_number    INTEGER,
            status          TEXT NOT NULL DEFAULT 'pending'
                            CHECK(status IN (
                                'pending', 'blockchain_recorded',
                                'completed', 'failed'
                            )),
            created_at      DATETIME DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (case_id)    REFERENCES cases(id),
            FOREIGN KEY (from_owner) REFERENCES users(username),
            FOREIGN KEY (to_owner)   REFERENCES users(username)
        )
    """)

    # ── Judge Decisions Table (Phase 13) ──────────────────────
    # Stores judge verdicts on cases with reasoning.
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS judge_decisions (
            id                INTEGER PRIMARY KEY AUTOINCREMENT,
            case_id           INTEGER NOT NULL,
            judge_username    TEXT NOT NULL,
            verdict           TEXT NOT NULL
                              CHECK(verdict IN ('approved', 'rejected', 'needs_review')),
            reasoning         TEXT NOT NULL,
            ai_risk_score     REAL,
            ai_recommendation TEXT,
            created_at        DATETIME DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (case_id)        REFERENCES cases(id),
            FOREIGN KEY (judge_username) REFERENCES users(username)
        )
    """)

    # ── RL Feedback Table (Phase 14) ─────────────────────────
    # Tracks reward/penalty signals for RL-based risk adjustment.
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS rl_feedback (
            id              INTEGER PRIMARY KEY AUTOINCREMENT,
            case_id         INTEGER NOT NULL,
            ai_risk_score   REAL,
            judge_verdict   TEXT NOT NULL,
            reward          REAL NOT NULL,
            feedback_type   TEXT NOT NULL
                            CHECK(feedback_type IN ('reward', 'penalty', 'neutral')),
            reason          TEXT,
            created_at      DATETIME DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (case_id) REFERENCES cases(id)
        )
    """)

    conn.commit()
    conn.close()
    print("[OK] Database initialized successfully (all tables created).")
