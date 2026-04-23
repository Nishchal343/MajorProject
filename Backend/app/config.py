"""
Configuration settings for the application.
All environment-level constants and paths are defined here.
"""

import os

# ── Project Paths ──────────────────────────────────────────────
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATABASE_PATH = os.path.join(BASE_DIR, "data", "land_records.db")
UPLOAD_DIR = os.path.join(BASE_DIR, "uploads")

# ── Application Settings ──────────────────────────────────────
APP_TITLE = "Land Document Verification & Transaction Simulation"
APP_VERSION = "0.1.0"
APP_DESCRIPTION = (
    "A blockchain-based system for land document verification, "
    "conflict detection, and transaction simulation."
)

# ── Server Settings ───────────────────────────────────────────
HOST = "127.0.0.1"
PORT = 8000
DEBUG = True
