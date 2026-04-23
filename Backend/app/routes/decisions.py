"""
Judge Decision routes (Phase 13 + Phase 14 RL).

Endpoints:
    POST /decisions               — Issue a decision (judge only)
    GET  /decisions               — List decisions (optional filters)
    GET  /decisions/{id}          — Get a single decision
    GET  /decisions/case/{id}/summary — Get decision summary for a case
    GET  /rl/stats                — Get RL feedback statistics (Phase 14)
    GET  /rl/adjusted-score       — Get RL-adjusted risk score (Phase 14)
"""

from fastapi import APIRouter, HTTPException, Depends, Query, status
from typing import Optional

from app.utils.auth import require_role
from app.models.decision import (
    DecisionCreate,
    DecisionResponse,
    DecisionListResponse,
    Verdict,
)
from app.services.judge_service import (
    issue_decision,
    list_decisions,
    get_decision,
    get_case_decision_summary,
)

router = APIRouter(tags=["Decisions"])


# ══════════════════════════════════════════════════════════════
#  PHASE 13: Judge Decision Endpoints
# ══════════════════════════════════════════════════════════════

@router.post(
    "/decisions",
    response_model=DecisionResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Issue a judge decision",
)
def create_decision(
    payload: DecisionCreate,
    user: dict = Depends(require_role("judge")),
):
    """
    Issue a decision on a case. Only **judges** can issue decisions.

    The judge must be assigned to the case. The AI provides advisory
    risk scores, but the judge makes the final call.

    Verdicts:
        - **approved**: Case cleared for property transfer
        - **rejected**: Case denied
        - **needs_review**: Judge requests additional info/documents
    """
    try:
        decision = issue_decision(
            case_id=payload.case_id,
            judge_username=user["username"],
            verdict=payload.verdict.value,
            reasoning=payload.reasoning,
        )
        return decision
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e),
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Decision error: {str(e)}",
        )


@router.get(
    "/decisions",
    response_model=DecisionListResponse,
    summary="List judge decisions",
)
def list_all_decisions(
    case_id: Optional[int] = Query(None, description="Filter by case ID"),
    judge: Optional[str] = Query(None, description="Filter by judge username"),
    verdict: Optional[Verdict] = Query(None, description="Filter by verdict"),
):
    """Returns all judge decisions with optional filters."""
    decisions = list_decisions(
        case_id=case_id,
        judge_username=judge,
        verdict=verdict.value if verdict else None,
    )
    return {"total": len(decisions), "decisions": decisions}


@router.get(
    "/decisions/case/{case_id}/summary",
    summary="Get decision summary for a case",
)
def case_decision_summary(case_id: int):
    """
    Get a summary of all decisions for a case, including
    verdict counts and the latest decision.
    """
    summary = get_case_decision_summary(case_id)
    return summary


@router.get(
    "/decisions/{decision_id}",
    response_model=DecisionResponse,
    summary="Get a single decision",
)
def get_single_decision(decision_id: int):
    """Returns a single decision by ID."""
    decision = get_decision(decision_id)
    if decision is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Decision #{decision_id} not found.",
        )
    return decision


# ══════════════════════════════════════════════════════════════
#  PHASE 14: RL Feedback Endpoints
# ══════════════════════════════════════════════════════════════

@router.get("/rl/stats", summary="Get RL feedback statistics")
def rl_statistics():
    """
    Returns accumulated RL feedback statistics:
    total feedbacks, rewards, penalties, adjustment factor, and interpretation.
    """
    try:
        from app.services.rl_engine import get_rl_stats
        stats = get_rl_stats()
        return stats
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"RL stats error: {str(e)}",
        )


@router.get("/rl/adjusted-score", summary="Get RL-adjusted risk score")
def rl_adjusted_score(
    base_score: float = Query(..., ge=0.0, le=1.0, description="Base AI risk score"),
):
    """
    Apply RL adjustment to a base risk score.

    Returns the adjusted score and the adjustment factor used.
    """
    try:
        from app.services.rl_engine import get_adjusted_risk_score, get_adjustment_factor
        adjusted = get_adjusted_risk_score(base_score)
        factor = get_adjustment_factor()
        return {
            "base_score": base_score,
            "adjustment_factor": factor,
            "adjusted_score": adjusted,
        }
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"RL adjustment error: {str(e)}",
        )
