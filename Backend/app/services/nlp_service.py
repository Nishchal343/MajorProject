"""
NLP Processing Service (Phase 6) — Rule-based text cleaning and entity extraction.

No heavy ML. Uses regex patterns and heuristics to extract
land-document-relevant entities from OCR text.

Extracted entities:
    - names        : Person names (owner, buyer, seller, witness)
    - dates        : All date patterns found
    - plot_numbers : Land plot/survey identifiers
    - areas        : Area measurements (sq ft, acres, hectares, etc.)
    - amounts      : Monetary amounts
    - locations    : District, village, taluk, city references
    - registry_ids : Registration/deed numbers
"""

import re
import json
from typing import Optional


# ══════════════════════════════════════════════════════════════
#  TEXT CLEANING
# ══════════════════════════════════════════════════════════════

def clean_text(raw_text: str) -> str:
    """
    Clean OCR-extracted text by removing noise and normalizing whitespace.

    Steps:
        1. Replace common OCR artifacts
        2. Normalize unicode characters
        3. Collapse multiple spaces/newlines
        4. Strip leading/trailing whitespace
    """
    if not raw_text:
        return ""

    text = raw_text

    # Replace common OCR misreads
    ocr_corrections = {
        "|": "I",       # pipe often misread as I or l
        "~": "-",       # tilde -> dash
        "\u2018": "'",  # smart quotes
        "\u2019": "'",
        "\u201c": '"',
        "\u201d": '"',
        "\u2013": "-",  # en-dash
        "\u2014": "-",  # em-dash
    }
    for bad, good in ocr_corrections.items():
        text = text.replace(bad, good)

    # Remove non-printable characters (keep newlines and tabs)
    text = re.sub(r'[^\x20-\x7E\n\t]', ' ', text)

    # Collapse multiple spaces into one
    text = re.sub(r'[ \t]+', ' ', text)

    # Collapse multiple newlines into max two
    text = re.sub(r'\n{3,}', '\n\n', text)

    # Strip each line
    lines = [line.strip() for line in text.split('\n')]
    text = '\n'.join(lines)

    return text.strip()


# ══════════════════════════════════════════════════════════════
#  ENTITY EXTRACTION (Rule-based)
# ══════════════════════════════════════════════════════════════

def extract_dates(text: str) -> list[str]:
    """Extract date patterns from text."""
    patterns = [
        r'\d{1,2}[/-]\d{1,2}[/-]\d{2,4}',              # DD/MM/YYYY, MM-DD-YYYY
        r'\d{1,2}\s+(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*\s+\d{2,4}',  # 15 January 2024
        r'(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*\s+\d{1,2},?\s+\d{2,4}', # January 15, 2024
        r'\d{4}[/-]\d{1,2}[/-]\d{1,2}',                 # YYYY-MM-DD
    ]
    dates = []
    for pattern in patterns:
        matches = re.findall(pattern, text, re.IGNORECASE)
        dates.extend(matches)
    return list(set(dates))


def extract_plot_numbers(text: str) -> list[str]:
    """Extract land plot/survey identifiers."""
    patterns = [
        r'(?:plot|survey|khasra|khata|dag)\s*(?:no\.?|number|#)?\s*[:.]?\s*([A-Z0-9][\w/-]{1,20})',
        r'(?:plot|survey)\s+([A-Z0-9][\w/-]{1,20})',
        r'(?:S\.?\s*No\.?|Sy\.?\s*No\.?)\s*[:.]?\s*(\d+[A-Za-z/\-]*)',
    ]
    plots = []
    for pattern in patterns:
        matches = re.findall(pattern, text, re.IGNORECASE)
        plots.extend(matches)
    return list(set(plots))


def extract_areas(text: str) -> list[str]:
    """Extract area measurements."""
    patterns = [
        r'(\d+[\d,.]*\s*(?:sq\.?\s*(?:ft|feet|meters?|m|yards?)|square\s+(?:feet|meters?|yards?)))',
        r'(\d+[\d,.]*\s*(?:acres?|hectares?|ha|guntha|cents?|bigha|biswa))',
        r'(\d+[\d,.]*\s*(?:sq\.?\s*(?:ft|m|yd)))',
    ]
    areas = []
    for pattern in patterns:
        matches = re.findall(pattern, text, re.IGNORECASE)
        areas.extend(matches)
    return list(set(areas))


def extract_amounts(text: str) -> list[str]:
    """Extract monetary amounts."""
    patterns = [
        r'(?:Rs\.?|INR|USD|\$)\s*(\d[\d,]*(?:\.\d{1,2})?)',
        r'(\d[\d,]*(?:\.\d{1,2})?)\s*(?:rupees|lakhs?|crores?|lacs?)',
    ]
    amounts = []
    for pattern in patterns:
        matches = re.findall(pattern, text, re.IGNORECASE)
        amounts.extend(matches)
    return list(set(amounts))


def extract_names(text: str) -> list[str]:
    """
    Extract potential person names using title-based heuristics.
    Looks for patterns like 'Mr. John Doe', 'Smt. Rani Devi', etc.
    Also extracts names after keywords like 'owner', 'seller', 'buyer'.
    Requires at least first + last name (2 words minimum) to avoid
    single-word false positives like 'Mrs' or 'Mr'.
    """
    patterns = [
        # Titles followed by at least two name words
        r'(?:Mr\.?|Mrs\.?|Ms\.?|Shri\.?|Smt\.?|Dr\.?)\s+([A-Z][a-z]+(?:\s+[A-Z][a-z]+){1,3})',
        # Ownership keywords followed by at least two name words
        r'(?:owner|seller|buyer|vendor|purchaser|witness)\s*[:.]?\s*([A-Z][a-z]+(?:\s+[A-Z][a-z]+){1,3})',
        # Relationship patterns: S/O, D/O, W/O
        r'(?:son of|daughter of|wife of|S/O|D/O|W/O)\s*[:.]?\s*([A-Z][a-z]+(?:\s+[A-Z][a-z]+){0,3})',
    ]
    names = []
    for pattern in patterns:
        matches = re.findall(pattern, text, re.IGNORECASE)
        # Capitalize properly and ensure minimum length
        for m in matches:
            name = m.strip().title()
            # Must have at least 2 words and >4 chars total
            if len(name.split()) >= 2 and len(name) > 4:
                names.append(name)
    return list(set(names))


def extract_locations(text: str) -> list[str]:
    """Extract location references (districts, villages, cities)."""
    patterns = [
        r'(?:district|dist\.?|taluk|tehsil|village|city|town|ward|mandal)\s*[:.]?\s*([A-Za-z][A-Za-z\s]{2,30})',
    ]
    locations = []
    for pattern in patterns:
        matches = re.findall(pattern, text, re.IGNORECASE)
        locations.extend([m.strip().title() for m in matches if len(m.strip()) > 2])
    return list(set(locations))


def extract_registry_ids(text: str) -> list[str]:
    """Extract registration/deed/registry numbers."""
    patterns = [
        # e.g. "registration no. REG-001", "deed number D-42"
        r'(?:registration|deed|document|reg\.?)\s*(?:no\.?|number|#)\s*[:.]?\s*([A-Z0-9][\w/-]{2,20})',
        # e.g. "Registry ID: REG-2022-001"
        r'(?:registry|reg)\s*(?:id|ID|no\.?|number)\s*[:.]?\s*([A-Z0-9][\w/-]{2,20})',
        # e.g. "book no. 5", "volume 12"
        r'(?:book|volume)\s*(?:no\.?)?\s*[:.]?\s*(\d+)',
    ]
    ids = []
    for pattern in patterns:
        matches = re.findall(pattern, text, re.IGNORECASE)
        ids.extend(matches)
    return list(set(ids))


# ══════════════════════════════════════════════════════════════
#  MAIN NLP PIPELINE
# ══════════════════════════════════════════════════════════════

def process_text(raw_text: str) -> dict:
    """
    Full NLP pipeline: clean text, then extract all entities.

    Args:
        raw_text: Raw OCR text.

    Returns:
        dict with keys:
            - cleaned_text (str)
            - entities (dict of entity lists)
            - entity_count (int) — total entities found
    """
    cleaned = clean_text(raw_text)

    entities = {
        "names": extract_names(cleaned),
        "dates": extract_dates(cleaned),
        "plot_numbers": extract_plot_numbers(cleaned),
        "areas": extract_areas(cleaned),
        "amounts": extract_amounts(cleaned),
        "locations": extract_locations(cleaned),
        "registry_ids": extract_registry_ids(cleaned),
    }

    total = sum(len(v) for v in entities.values())

    return {
        "cleaned_text": cleaned,
        "entities": entities,
        "entity_count": total,
    }
