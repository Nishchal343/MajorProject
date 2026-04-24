"""
OCR Service using Tesseract (Phase 5).

Extracts text from uploaded document images (PNG, JPG, TIFF, BMP)
and PDFs. Uses pytesseract as the Python wrapper for Tesseract OCR.

Prerequisites:
    1. Install Tesseract OCR engine:
       - Windows: Download from https://github.com/UB-Mannheim/tesseract/wiki
       - Add to PATH or set TESSERACT_CMD in config.py
    2. pip install pytesseract Pillow
"""

import os
from typing import Optional
from PIL import Image

try:
    import pytesseract
except ImportError:
    pytesseract = None


# ── Tesseract path override (Windows) ─────────────────────────
# If Tesseract is not in PATH, set the path explicitly.
# Common Windows install path:
TESSERACT_PATHS = [
    r"C:\Program Files\Tesseract-OCR\tesseract.exe",
    r"C:\Program Files (x86)\Tesseract-OCR\tesseract.exe",
    r"C:\Users\nishc\AppData\Local\Programs\Tesseract-OCR\tesseract.exe",
    r"C:\Users\SRIJAN S RAO\AppData\Local\Programs\Tesseract-OCR\tesseract.exe",
]

def _configure_tesseract():
    """Find and configure the Tesseract executable path."""
    if pytesseract is None:
        return

    for path in TESSERACT_PATHS:
        if os.path.exists(path):
            pytesseract.pytesseract.tesseract_cmd = path
            print(f"[OCR] Tesseract found at: {path}")
            return

    # If not found in common paths, assume it's in PATH
    print("[OCR] Tesseract not found in common paths; assuming it's in system PATH.")


# Configure on module load
_configure_tesseract()


# ── Supported file types ──────────────────────────────────────
SUPPORTED_IMAGE_TYPES = {".png", ".jpg", ".jpeg", ".tiff", ".tif", ".bmp"}
SUPPORTED_TYPES = SUPPORTED_IMAGE_TYPES | {".pdf"}


def is_supported(filename: str) -> bool:
    """Check if the file type is supported for OCR."""
    ext = os.path.splitext(filename)[1].lower()
    return ext in SUPPORTED_TYPES


def extract_text_from_image(file_path: str) -> str:
    """
    Extract text from an image file using Tesseract OCR.

    Args:
        file_path: Absolute path to the image file.

    Returns:
        Extracted text as a string.

    Raises:
        RuntimeError: If pytesseract is not installed or Tesseract is not found.
        FileNotFoundError: If the file doesn't exist.
    """
    if pytesseract is None:
        raise RuntimeError(
            "pytesseract is not installed. Run: pip install pytesseract"
        )

    if not os.path.exists(file_path):
        raise FileNotFoundError(f"File not found: {file_path}")

    ext = os.path.splitext(file_path)[1].lower()

    if ext in SUPPORTED_IMAGE_TYPES:
        # Open image and run OCR
        image = Image.open(file_path)
        text = pytesseract.image_to_string(image)
        return text.strip()

    elif ext == ".pdf":
        # For PDFs, try to extract text from each page as image
        # This requires pdf2image (poppler). If not available, return a notice.
        try:
            from pdf2image import convert_from_path
            images = convert_from_path(file_path)
            texts = []
            for i, img in enumerate(images):
                page_text = pytesseract.image_to_string(img)
                texts.append(f"--- Page {i + 1} ---\n{page_text.strip()}")
            return "\n\n".join(texts)
        except ImportError:
            raise RuntimeError(
                "pdf2image is not installed. Run: pip install pdf2image\n"
                "Also install Poppler: https://github.com/oschwartz10612/poppler-windows/releases"
            )
    else:
        raise ValueError(f"Unsupported file type: {ext}")


def perform_ocr(file_path: str) -> dict:
    """
    High-level OCR function. Returns a result dict with status and text.

    Args:
        file_path: Path to the document file.

    Returns:
        dict with keys: success (bool), text (str), error (str|None)
    """
    try:
        text = extract_text_from_image(file_path)
        return {
            "success": True,
            "text": text,
            "char_count": len(text),
            "error": None,
        }
    except Exception as e:
        return {
            "success": False,
            "text": "",
            "char_count": 0,
            "error": str(e),
        }
