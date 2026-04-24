"""
Document management routes (Phase 4, 5, 6, 7).

Endpoints:
    POST   /cases/{case_id}/documents          — Upload a document (lawyer only)
    GET    /cases/{case_id}/documents          — List documents for a case
    GET    /documents/{doc_id}                  — Get a single document
    POST   /documents/{doc_id}/ocr             — Run OCR on a document (Phase 5)
    POST   /documents/{doc_id}/nlp             — Run NLP on a document (Phase 6)
    POST   /documents/{doc_id}/analyze         — Run AI analysis   (Phase 7)
    POST   /documents/{doc_id}/process-all     — Run full pipeline (OCR + NLP + AI)
"""

import os
import uuid
import json
from fastapi import APIRouter, HTTPException, Depends, UploadFile, File, status

from app.config import UPLOAD_DIR
from app.database import get_connection, log_audit
from app.utils.auth import require_role
from app.utils.hashing import compute_sha256
from app.models.document import (
    DocumentResponse, DocumentListResponse,
    OCRResponse, NLPResponse, AIAnalysisResponse,
)
from app.services.ocr_service import perform_ocr, is_supported
from app.services.nlp_service import process_text
from app.services.ai_engine import analyze_document

router = APIRouter(tags=["Documents"])


# ── Allowed MIME types for upload ─────────────────────────────
ALLOWED_MIME_TYPES = {
    "image/png", "image/jpeg", "image/tiff", "image/bmp",
    "application/pdf",
}

ALLOWED_EXTENSIONS = {".png", ".jpg", ".jpeg", ".tiff", ".tif", ".bmp", ".pdf"}


# ── Helper: fetch document or 404 ────────────────────────────
def _get_doc_or_404(doc_id: int) -> dict:
    """Fetch a document by ID; raise 404 if not found."""
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM documents WHERE id = ?", (doc_id,))
    row = cursor.fetchone()
    conn.close()
    if row is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Document #{doc_id} not found.",
        )
    return dict(row)


# ══════════════════════════════════════════════════════════════
#  PHASE 4: Document Upload
# ══════════════════════════════════════════════════════════════

@router.post(
    "/cases/{case_id}/documents",
    response_model=DocumentResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Upload a document to a case",
)
async def upload_document(
    case_id: int,
    file: UploadFile = File(..., description="Document file (image or PDF)"),
    user: dict = Depends(require_role("lawyer")),
):
    """
    Upload a document to a case. Only **lawyers** can upload documents.
    The lawyer must be assigned to the case.

    Supported formats: PNG, JPG, TIFF, BMP, PDF.
    """
    # Verify case exists
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM cases WHERE id = ?", (case_id,))
    case = cursor.fetchone()
    if case is None:
        conn.close()
        raise HTTPException(status_code=404, detail=f"Case #{case_id} not found.")

    # Verify the lawyer is assigned to this case
    if case["assigned_lawyer"] != user["username"]:
        conn.close()
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You are not the assigned lawyer for this case.",
        )

    # Validate file extension
    original_name = file.filename or "unknown"
    ext = os.path.splitext(original_name)[1].lower()
    if ext not in ALLOWED_EXTENSIONS:
        conn.close()
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"File type '{ext}' not supported. Allowed: {', '.join(ALLOWED_EXTENSIONS)}",
        )

    # Create upload directory for this case
    case_upload_dir = os.path.join(UPLOAD_DIR, f"case_{case_id}")
    os.makedirs(case_upload_dir, exist_ok=True)

    # Generate unique filename
    unique_name = f"{uuid.uuid4().hex}{ext}"
    file_path = os.path.join(case_upload_dir, unique_name)

    # Save file to disk
    content = await file.read()
    file_size = len(content)
    with open(file_path, "wb") as f:
        f.write(content)

    # Compute SHA-256 hash
    sha256_hash = compute_sha256(file_path)

    # Determine MIME type
    mime_type = file.content_type or "application/octet-stream"

    # Insert into database
    cursor.execute("""
        INSERT INTO documents
            (case_id, filename, original_name, file_path, file_size,
             mime_type, sha256_hash, status, uploaded_by)
        VALUES (?, ?, ?, ?, ?, ?, ?, 'uploaded', ?)
    """, (case_id, unique_name, original_name, file_path, file_size,
          mime_type, sha256_hash, user["username"]))
    conn.commit()
    doc_id = cursor.lastrowid

    # Update case status
    cursor.execute(
        "UPDATE cases SET status = 'documents_uploaded', updated_at = CURRENT_TIMESTAMP WHERE id = ?",
        (case_id,),
    )
    conn.commit()

    # Fetch the created document
    cursor.execute("SELECT * FROM documents WHERE id = ?", (doc_id,))
    doc = dict(cursor.fetchone())
    conn.close()

    log_audit(
        action="UPLOAD_DOCUMENT",
        performed_by=user["username"],
        role=user["role"],
        details=f"Uploaded '{original_name}' to case #{case_id} (hash: {sha256_hash[:16]}...)",
    )

    return doc


# ── GET /cases/{case_id}/documents ────────────────────────────
@router.get(
    "/cases/{case_id}/documents",
    response_model=DocumentListResponse,
    summary="List documents for a case",
)
def list_case_documents(case_id: int):
    """Returns all documents uploaded to a case."""
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute(
        "SELECT * FROM documents WHERE case_id = ? ORDER BY uploaded_at DESC",
        (case_id,),
    )
    rows = cursor.fetchall()
    conn.close()
    docs = [dict(row) for row in rows]
    return {"total": len(docs), "documents": docs}


# ── GET /documents/{doc_id} ──────────────────────────────────
@router.get(
    "/documents/{doc_id}",
    response_model=DocumentResponse,
    summary="Get a single document",
)
def get_document(doc_id: int):
    """Returns a single document by ID."""
    return _get_doc_or_404(doc_id)


# ══════════════════════════════════════════════════════════════
#  PHASE 5: OCR Processing
# ══════════════════════════════════════════════════════════════

@router.post(
    "/documents/{doc_id}/ocr",
    response_model=OCRResponse,
    summary="Run OCR on a document",
)
def run_ocr(
    doc_id: int,
    user: dict = Depends(require_role("lawyer")),
):
    """
    Extract text from the document using Tesseract OCR.
    Only the assigned **lawyer** can trigger OCR.
    """
    doc = _get_doc_or_404(doc_id)

    # Run OCR
    result = perform_ocr(doc["file_path"])

    if not result["success"]:
        # Update status to error
        conn = get_connection()
        conn.execute(
            "UPDATE documents SET status = 'error' WHERE id = ?", (doc_id,)
        )
        conn.commit()
        conn.close()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"OCR failed: {result['error']}",
        )

    # Store extracted text in database
    conn = get_connection()
    conn.execute(
        "UPDATE documents SET ocr_text = ?, status = 'ocr_done' WHERE id = ?",
        (result["text"], doc_id),
    )
    conn.commit()
    conn.close()

    log_audit(
        action="OCR_PROCESSED",
        performed_by=user["username"],
        role=user["role"],
        details=f"OCR on document #{doc_id}: {result['char_count']} chars extracted",
    )

    return {
        "document_id": doc_id,
        "status": "ocr_done",
        "extracted_text_length": result["char_count"],
        "message": f"OCR completed. Extracted {result['char_count']} characters.",
    }


# ══════════════════════════════════════════════════════════════
#  PHASE 6: NLP Processing
# ══════════════════════════════════════════════════════════════

@router.post(
    "/documents/{doc_id}/nlp",
    response_model=NLPResponse,
    summary="Run NLP entity extraction on a document",
)
def run_nlp(
    doc_id: int,
    user: dict = Depends(require_role("lawyer")),
):
    """
    Run NLP processing on OCR text to extract entities.
    OCR must be completed first.
    """
    doc = _get_doc_or_404(doc_id)

    if not doc["ocr_text"]:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="OCR has not been run on this document yet. Run /ocr first.",
        )

    # Run NLP pipeline
    nlp_result = process_text(doc["ocr_text"])

    # Store entities in database as JSON
    entities_json = json.dumps(nlp_result["entities"])
    conn = get_connection()
    conn.execute(
        "UPDATE documents SET nlp_entities = ?, status = 'nlp_done' WHERE id = ?",
        (entities_json, doc_id),
    )
    conn.commit()
    conn.close()

    log_audit(
        action="NLP_PROCESSED",
        performed_by=user["username"],
        role=user["role"],
        details=f"NLP on document #{doc_id}: {nlp_result['entity_count']} entities extracted",
    )

    return {
        "document_id": doc_id,
        "status": "nlp_done",
        "entities": nlp_result["entities"],
        "message": f"NLP completed. {nlp_result['entity_count']} entities extracted.",
    }


# ══════════════════════════════════════════════════════════════
#  PHASE 7: AI Analysis
# ══════════════════════════════════════════════════════════════

@router.post(
    "/documents/{doc_id}/analyze",
    response_model=AIAnalysisResponse,
    summary="Run AI conflict detection and risk scoring",
)
def run_ai_analysis(
    doc_id: int,
    user: dict = Depends(require_role("lawyer", "judge")),
):
    """
    Run the AI decision engine on a document.
    NLP must be completed first. Both **lawyers** and **judges** can trigger analysis.

    The AI provides risk scores and recommendations but does NOT make final judgments.
    """
    doc = _get_doc_or_404(doc_id)

    if not doc["nlp_entities"]:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="NLP has not been run on this document yet. Run /nlp first.",
        )

    # Parse stored entities
    try:
        entities = json.loads(doc["nlp_entities"])
    except json.JSONDecodeError:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Stored NLP entities are corrupted.",
        )

    # Run AI analysis (with cross-document comparison)
    ocr_text = doc["ocr_text"] or ""
    ai_result = analyze_document(
        doc["case_id"], ocr_text, entities,
        doc_id=doc_id, doc_hash=doc.get("sha256_hash", ""),
    )

    # Store results in database
    conn = get_connection()
    conn.execute(
        """UPDATE documents
           SET ai_risk_score = ?, ai_recommendation = ?, status = 'analyzed'
           WHERE id = ?""",
        (ai_result["risk_score"], ai_result["recommendation"], doc_id),
    )
    conn.commit()
    conn.close()

    log_audit(
        action="AI_ANALYZED",
        performed_by=user["username"],
        role=user["role"],
        details=(
            f"AI analysis on document #{doc_id} (case #{doc['case_id']}): "
            f"risk={ai_result['risk_score']}, conflicts={ai_result['conflict_count']}, "
            f"tampered={ai_result['is_tampered']}"
        ),
    )

    return {
        "document_id": doc_id,
        "case_id": doc["case_id"],
        "risk_score": ai_result["risk_score"],
        "recommendation": ai_result["recommendation"],
        "conflicts": ai_result["conflicts"],
        "is_tampered": ai_result["is_tampered"],
        "message": f"AI analysis complete. Risk score: {ai_result['risk_score']}",
    }


# ══════════════════════════════════════════════════════════════
#  CONVENIENCE: Full Pipeline
# ══════════════════════════════════════════════════════════════

@router.post(
    "/documents/{doc_id}/process-all",
    response_model=AIAnalysisResponse,
    summary="Run full processing pipeline (OCR + NLP + AI)",
)
def process_all(
    doc_id: int,
    user: dict = Depends(require_role("lawyer")),
):
    """
    Convenience endpoint that runs the entire processing pipeline:
    OCR -> NLP -> AI Analysis in one call.
    """
    doc = _get_doc_or_404(doc_id)

    # Step 1: OCR
    ocr_result = perform_ocr(doc["file_path"])
    if not ocr_result["success"]:
        conn = get_connection()
        conn.execute("UPDATE documents SET status = 'error' WHERE id = ?", (doc_id,))
        conn.commit()
        conn.close()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"OCR failed: {ocr_result['error']}",
        )

    # Step 2: NLP
    nlp_result = process_text(ocr_result["text"])
    entities_json = json.dumps(nlp_result["entities"])

    # Step 3: AI Analysis (with cross-document comparison)
    ai_result = analyze_document(
        doc["case_id"],
        nlp_result["cleaned_text"],
        nlp_result["entities"],
        doc_id=doc_id,
        doc_hash=doc.get("sha256_hash", ""),
    )

    # Store all results at once
    conn = get_connection()
    conn.execute("""
        UPDATE documents
        SET ocr_text = ?, nlp_entities = ?,
            ai_risk_score = ?, ai_recommendation = ?,
            status = 'analyzed'
        WHERE id = ?
    """, (ocr_result["text"], entities_json,
          ai_result["risk_score"], ai_result["recommendation"], doc_id))
    conn.commit()
    conn.close()

    log_audit(
        action="FULL_PIPELINE",
        performed_by=user["username"],
        role=user["role"],
        details=(
            f"Full pipeline on document #{doc_id}: "
            f"OCR={ocr_result['char_count']}chars, "
            f"NLP={nlp_result['entity_count']}entities, "
            f"risk={ai_result['risk_score']}, "
            f"tampered={ai_result['is_tampered']}"
        ),
    )

    return {
        "document_id": doc_id,
        "case_id": doc["case_id"],
        "risk_score": ai_result["risk_score"],
        "recommendation": ai_result["recommendation"],
        "conflicts": ai_result["conflicts"],
        "is_tampered": ai_result["is_tampered"],
        "message": "Full pipeline complete (OCR + NLP + AI).",
    }
