"""
Main FastAPI application entry point.
Registers routers, initializes the database, and configures middleware.
"""

from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import APP_TITLE, APP_VERSION, APP_DESCRIPTION
from app.database import init_db
from app.routes.health import router as health_router
from app.routes.users import router as users_router
from app.routes.cases import router as cases_router
from app.routes.audit import router as audit_router
from app.routes.documents import router as documents_router
from app.routes.blockchain import router as blockchain_router
from app.routes.transfers import router as transfers_router       # Phase 12
from app.routes.decisions import router as decisions_router       # Phase 13 + 14


# ── Lifespan: runs on startup / shutdown ──────────────────────
@asynccontextmanager
async def lifespan(app: FastAPI):
    """Startup and shutdown logic."""
    print("=" * 50)
    print(f"  {APP_TITLE}")
    print(f"  Version {APP_VERSION}")
    print("=" * 50)
    init_db()           # create tables if they don't exist
    yield               # application runs here
    print("[->] Shutting down gracefully.")


# ── FastAPI App ───────────────────────────────────────────────
app = FastAPI(
    title=APP_TITLE,
    version=APP_VERSION,
    description=APP_DESCRIPTION,
    lifespan=lifespan,
)

# ── CORS ──────────────────────────────────────────────────────
# Allows any frontend (React, plain HTML, etc.) to call the API.
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],        # tighten in production
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ── Register routers ─────────────────────────────────────────
app.include_router(health_router)
app.include_router(users_router)          # Phase 3
app.include_router(cases_router)          # Phase 2
app.include_router(audit_router)          # Audit logs
app.include_router(documents_router)      # Phase 4-7: Documents, OCR, NLP, AI
app.include_router(blockchain_router)     # Phase 8, 10, 11: Ganache + hash storage
app.include_router(transfers_router)      # Phase 12: Transaction simulation
app.include_router(decisions_router)      # Phase 13 + 14: Judge decisions + RL
