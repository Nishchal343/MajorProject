"""
Pydantic models for Document management (Phase 4).

Documents are uploaded by lawyers and linked to cases.
Each document goes through: upload -> OCR -> NLP -> AI analysis.
"""

from enum import Enum
from typing import Optional
from pydantic import BaseModel, Field


# ── Document Status Enum ──────────────────────────────────────
class DocumentStatus(str, Enum):
    """Processing lifecycle for a document."""
    UPLOADED = "uploaded"           # file saved, awaiting OCR
    OCR_DONE = "ocr_done"         # text extracted via Tesseract
    NLP_DONE = "nlp_done"         # entities extracted via NLP
    ANALYZED = "analyzed"          # AI engine has scored it
    ERROR = "error"               # processing failed


# ── Response Schemas ──────────────────────────────────────────
class DocumentResponse(BaseModel):
    """Single document returned by the API."""
    id: int
    case_id: int
    filename: str
    original_name: str
    file_path: str
    file_size: int
    mime_type: str
    sha256_hash: Optional[str]
    ocr_text: Optional[str]
    nlp_entities: Optional[str]       # JSON string of extracted entities
    ai_risk_score: Optional[float]
    ai_recommendation: Optional[str]
    status: DocumentStatus
    uploaded_by: str
    uploaded_at: str

    model_config = {"from_attributes": True}


class DocumentListResponse(BaseModel):
    """List of documents for a case."""
    total: int
    documents: list[DocumentResponse]


class OCRResponse(BaseModel):
    """Response after OCR processing."""
    document_id: int
    status: str
    extracted_text_length: int
    message: str


class NLPResponse(BaseModel):
    """Response after NLP processing."""
    document_id: int
    status: str
    entities: dict
    message: str


class AIAnalysisResponse(BaseModel):
    """Response after AI analysis."""
    document_id: int
    case_id: int
    risk_score: float
    recommendation: str
    conflicts: list[dict]
    is_tampered: bool = False
    message: str
