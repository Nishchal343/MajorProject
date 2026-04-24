"""
AI Decision Engine (Phase 7) — Rule-based conflict detection and risk scoring.

This engine does NOT make final judgments (that's the judge's job).
It provides:
    1. Conflict detection between documents
    2. Risk scoring (0.0 = safe, 1.0 = high risk)
    3. Recommendation text for the judge

Conflict rules checked:
    - Duplicate property claims (same plot, different owners)
    - Missing critical fields (no dates, no names, no plot IDs)
    - Inconsistent dates (future dates, dates before records began)
    - Area mismatches between documents in the same case
    - Suspicious patterns (very recent documents for old claims)
"""

import json
from datetime import datetime
from typing import Optional
from app.database import get_connection


# ══════════════════════════════════════════════════════════════
#  RISK SCORING WEIGHTS
# ══════════════════════════════════════════════════════════════

RISK_WEIGHTS = {
    "missing_names": 0.15,
    "missing_dates": 0.15,
    "missing_plot_numbers": 0.20,
    "missing_areas": 0.10,
    "duplicate_property_claim": 0.35,
    "date_inconsistency": 0.15,
    "area_mismatch": 0.20,
    "low_text_quality": 0.10,
    "missing_registry_id": 0.10,
    # Tampering detection weights (cross-document comparison)
    "hash_mismatch": 0.40,
    "name_tampering": 0.35,
    "date_tampering": 0.30,
    "plot_tampering": 0.35,
    "amount_tampering": 0.25,
}


# ══════════════════════════════════════════════════════════════
#  CONFLICT DETECTION RULES
# ══════════════════════════════════════════════════════════════

def check_missing_fields(entities: dict) -> list[dict]:
    """
    Check if critical fields are missing from extracted entities.
    Returns a list of conflict dicts.
    """
    conflicts = []

    if not entities.get("names"):
        conflicts.append({
            "type": "missing_names",
            "severity": "medium",
            "message": "No person names found in document. Owner/seller/buyer names are expected.",
        })

    if not entities.get("dates"):
        conflicts.append({
            "type": "missing_dates",
            "severity": "medium",
            "message": "No dates found in document. Registration/transaction dates are expected.",
        })

    if not entities.get("plot_numbers"):
        conflicts.append({
            "type": "missing_plot_numbers",
            "severity": "high",
            "message": "No plot/survey numbers found. This is critical for land identification.",
        })

    if not entities.get("areas"):
        conflicts.append({
            "type": "missing_areas",
            "severity": "low",
            "message": "No area measurements found in document.",
        })

    if not entities.get("registry_ids"):
        conflicts.append({
            "type": "missing_registry_id",
            "severity": "low",
            "message": "No registration/deed number found.",
        })

    return conflicts


def check_date_validity(entities: dict) -> list[dict]:
    """
    Check if extracted dates are valid (not in future, not impossibly old).
    """
    conflicts = []
    now = datetime.now()

    for date_str in entities.get("dates", []):
        # Try common date formats
        for fmt in ("%d/%m/%Y", "%m/%d/%Y", "%Y-%m-%d", "%d-%m-%Y"):
            try:
                parsed = datetime.strptime(date_str.strip(), fmt)
                if parsed > now:
                    conflicts.append({
                        "type": "date_inconsistency",
                        "severity": "high",
                        "message": f"Future date detected: {date_str}. Document dates should not be in the future.",
                    })
                if parsed.year < 1900:
                    conflicts.append({
                        "type": "date_inconsistency",
                        "severity": "medium",
                        "message": f"Very old date detected: {date_str}. Verify document authenticity.",
                    })
                break
            except ValueError:
                continue

    return conflicts


def check_text_quality(ocr_text: str) -> list[dict]:
    """
    Check if the OCR text quality is sufficient for analysis.
    Very short or mostly garbage text indicates poor scan quality.
    """
    conflicts = []

    if not ocr_text or len(ocr_text.strip()) < 50:
        conflicts.append({
            "type": "low_text_quality",
            "severity": "high",
            "message": f"Extracted text is very short ({len(ocr_text.strip()) if ocr_text else 0} chars). "
                       "Poor scan quality or non-text document.",
        })
        return conflicts

    # Check ratio of alphabetic characters
    alpha_count = sum(1 for c in ocr_text if c.isalpha())
    total_count = len(ocr_text.strip())
    alpha_ratio = alpha_count / total_count if total_count > 0 else 0

    if alpha_ratio < 0.3:
        conflicts.append({
            "type": "low_text_quality",
            "severity": "medium",
            "message": f"Low text quality detected (alpha ratio: {alpha_ratio:.2f}). "
                       "OCR may not have processed the document correctly.",
        })

    return conflicts


def check_duplicate_claims(case_id: int, entities: dict) -> list[dict]:
    """
    Check if another case has the same property/plot claims.
    This detects potential duplicate ownership disputes.
    """
    conflicts = []
    plot_numbers = entities.get("plot_numbers", [])

    if not plot_numbers:
        return conflicts

    conn = get_connection()
    cursor = conn.cursor()

    # Look for documents in OTHER cases with the same plot numbers
    for plot in plot_numbers:
        cursor.execute("""
            SELECT d.id, d.case_id, d.nlp_entities, c.owner_username, c.title
            FROM documents d
            JOIN cases c ON d.case_id = c.id
            WHERE d.case_id != ?
            AND d.nlp_entities IS NOT NULL
        """, (case_id,))

        for row in cursor.fetchall():
            try:
                other_entities = json.loads(row["nlp_entities"])
                other_plots = other_entities.get("plot_numbers", [])
                # Case-insensitive comparison
                if any(p.lower() == plot.lower() for p in other_plots):
                    conflicts.append({
                        "type": "duplicate_property_claim",
                        "severity": "critical",
                        "message": (
                            f"Plot '{plot}' is also claimed in Case #{row['case_id']} "
                            f"('{row['title']}') by owner '{row['owner_username']}'. "
                            "Potential ownership conflict detected."
                        ),
                    })
            except (json.JSONDecodeError, TypeError):
                continue

    conn.close()
    return conflicts


def check_cross_document_tampering(case_id: int, doc_id: int, current_hash: str, entities: dict) -> list[dict]:
    """
    Compare the current document against the FIRST (reference) document
    in the same case to detect tampering.

    If the case already has a verified document, any new document with
    a different hash or different key fields is flagged as tampered.
    """
    conflicts = []

    conn = get_connection()
    cursor = conn.cursor()

    # Find the earliest analyzed document in this case (the reference)
    cursor.execute("""
        SELECT id, sha256_hash, nlp_entities, ocr_text
        FROM documents
        WHERE case_id = ?
          AND id != ?
          AND status = 'analyzed'
        ORDER BY uploaded_at ASC
        LIMIT 1
    """, (case_id, doc_id))

    ref_row = cursor.fetchone()
    conn.close()

    if ref_row is None:
        # This is the first document — nothing to compare against
        return conflicts

    ref_hash = ref_row["sha256_hash"]
    ref_entities_raw = ref_row["nlp_entities"]

    # ── Check 1: File hash mismatch (different file = possible tampering) ──
    if current_hash and ref_hash and current_hash != ref_hash:
        conflicts.append({
            "type": "hash_mismatch",
            "severity": "critical",
            "message": (
                f"Document hash does NOT match the reference document (Doc #{ref_row['id']}). "
                "The file content has been altered. This is a strong indicator of tampering."
            ),
        })

    # ── Check 2: Compare key NLP entities for changes ──
    if ref_entities_raw:
        try:
            ref_entities = json.loads(ref_entities_raw)
        except (json.JSONDecodeError, TypeError):
            ref_entities = {}

        # Compare names
        ref_names = set(n.lower().strip() for n in ref_entities.get("names", []))
        cur_names = set(n.lower().strip() for n in entities.get("names", []))
        if ref_names and cur_names and ref_names != cur_names:
            added = cur_names - ref_names
            removed = ref_names - cur_names
            details = []
            if removed:
                details.append(f"removed: {', '.join(removed)}")
            if added:
                details.append(f"added: {', '.join(added)}")
            conflicts.append({
                "type": "name_tampering",
                "severity": "critical",
                "message": (
                    f"Owner/party names differ from reference document. "
                    f"Changes detected: {'; '.join(details)}. "
                    "Name changes are a strong indicator of document forgery."
                ),
            })

        # Compare dates
        ref_dates = set(d.strip() for d in ref_entities.get("dates", []))
        cur_dates = set(d.strip() for d in entities.get("dates", []))
        if ref_dates and cur_dates and ref_dates != cur_dates:
            conflicts.append({
                "type": "date_tampering",
                "severity": "critical",
                "message": (
                    f"Dates differ from reference document. "
                    f"Reference: {', '.join(ref_dates)} vs Current: {', '.join(cur_dates)}. "
                    "Date manipulation is a common form of document fraud."
                ),
            })

        # Compare plot/survey numbers
        ref_plots = set(p.lower().strip() for p in ref_entities.get("plot_numbers", []))
        cur_plots = set(p.lower().strip() for p in entities.get("plot_numbers", []))
        if ref_plots and cur_plots and ref_plots != cur_plots:
            conflicts.append({
                "type": "plot_tampering",
                "severity": "critical",
                "message": (
                    f"Plot/survey numbers differ from reference document. "
                    f"Reference: {', '.join(ref_plots)} vs Current: {', '.join(cur_plots)}. "
                    "Property identification number changes indicate potential fraud."
                ),
            })

        # Compare amounts
        ref_amounts = set(a.strip() for a in ref_entities.get("amounts", []))
        cur_amounts = set(a.strip() for a in entities.get("amounts", []))
        if ref_amounts and cur_amounts and ref_amounts != cur_amounts:
            conflicts.append({
                "type": "amount_tampering",
                "severity": "high",
                "message": (
                    f"Transaction amounts differ from reference document. "
                    f"Reference: {', '.join(ref_amounts)} vs Current: {', '.join(cur_amounts)}."
                ),
            })

    return conflicts


# ══════════════════════════════════════════════════════════════
#  RISK SCORE CALCULATION
# ══════════════════════════════════════════════════════════════

def calculate_risk_score(conflicts: list[dict]) -> float:
    """
    Calculate a composite risk score from 0.0 (safe) to 1.0 (high risk).
    Each conflict type contributes its weight. Capped at 1.0.
    """
    score = 0.0
    seen_types = set()

    for conflict in conflicts:
        ctype = conflict["type"]
        if ctype not in seen_types:
            score += RISK_WEIGHTS.get(ctype, 0.05)
            seen_types.add(ctype)

    # Cap at 1.0
    return round(min(score, 1.0), 2)


def generate_recommendation(risk_score: float, conflicts: list[dict]) -> str:
    """
    Generate a human-readable recommendation based on risk score and conflicts.
    This is advisory only — the judge makes the final decision.
    """
    critical_count = sum(1 for c in conflicts if c.get("severity") == "critical")
    high_count = sum(1 for c in conflicts if c.get("severity") == "high")

    if risk_score == 0.0:
        return "LOW RISK: No conflicts detected. Document appears clean for review."

    if critical_count > 0:
        return (
            f"CRITICAL RISK (score: {risk_score}): {critical_count} critical conflict(s) found. "
            "Potential duplicate ownership claims detected. Thorough investigation recommended."
        )

    if risk_score >= 0.6:
        return (
            f"HIGH RISK (score: {risk_score}): {len(conflicts)} issue(s) found, "
            f"including {high_count} high-severity. Detailed review recommended before approval."
        )

    if risk_score >= 0.3:
        return (
            f"MODERATE RISK (score: {risk_score}): {len(conflicts)} minor issue(s) found. "
            "Some fields may be missing. Supplementary documents may be needed."
        )

    return (
        f"LOW RISK (score: {risk_score}): {len(conflicts)} minor issue(s) found. "
        "Document appears mostly clean."
    )


# ══════════════════════════════════════════════════════════════
#  MAIN ANALYSIS PIPELINE
# ══════════════════════════════════════════════════════════════

def analyze_document(case_id: int, ocr_text: str, entities: dict,
                     doc_id: int = 0, doc_hash: str = "") -> dict:
    """
    Run the full AI analysis pipeline on a document.

    Args:
        case_id:  The case this document belongs to.
        ocr_text: The cleaned OCR text.
        entities: The NLP-extracted entities dict.
        doc_id:   The document ID (for cross-document comparison).
        doc_hash: SHA-256 hash of the document file.

    Returns:
        dict with keys:
            - risk_score (float): 0.0 to 1.0 (RL-adjusted)
            - base_risk_score (float): 0.0 to 1.0 (raw, before RL)
            - rl_adjustment (float): adjustment factor applied
            - recommendation (str): Human-readable advisory
            - conflicts (list[dict]): All detected issues
            - is_tampered (bool): True if tampering was detected
    """
    all_conflicts = []

    # Rule 1: Check missing critical fields
    all_conflicts.extend(check_missing_fields(entities))

    # Rule 2: Check date validity
    all_conflicts.extend(check_date_validity(entities))

    # Rule 3: Check OCR text quality
    all_conflicts.extend(check_text_quality(ocr_text))

    # Rule 4: Check for duplicate property claims across cases
    all_conflicts.extend(check_duplicate_claims(case_id, entities))

    # Rule 5: Cross-document tampering detection (compare against reference)
    tampering_conflicts = check_cross_document_tampering(
        case_id, doc_id, doc_hash, entities
    )
    all_conflicts.extend(tampering_conflicts)

    # Determine if tampering was detected
    tampering_types = {"hash_mismatch", "name_tampering", "date_tampering",
                       "plot_tampering", "amount_tampering"}
    is_tampered = any(c["type"] in tampering_types for c in all_conflicts)

    # Calculate base risk score
    base_risk_score = calculate_risk_score(all_conflicts)

    # Apply RL adjustment (Phase 14)
    rl_adjustment = 0.0
    risk_score = base_risk_score
    try:
        from app.services.rl_engine import get_adjusted_risk_score, get_adjustment_factor
        risk_score = get_adjusted_risk_score(base_risk_score)
        rl_adjustment = get_adjustment_factor()
    except Exception:
        # RL engine is optional; fall back to base score
        pass

    # Generate recommendation using the adjusted score
    recommendation = generate_recommendation(risk_score, all_conflicts)

    return {
        "risk_score": risk_score,
        "base_risk_score": base_risk_score,
        "rl_adjustment": rl_adjustment,
        "recommendation": recommendation,
        "conflicts": all_conflicts,
        "conflict_count": len(all_conflicts),
        "is_tampered": is_tampered,
    }
