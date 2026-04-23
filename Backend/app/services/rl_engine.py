"""
Reinforcement Learning Engine (Phase 14) — Reward/penalty feedback loop.

Implements a simple RL-inspired mechanism that adjusts risk scoring
based on judge decisions:

    - If the AI predicted HIGH risk and the judge REJECTED → REWARD
      (AI was right to flag it)
    - If the AI predicted LOW risk and the judge REJECTED → PENALTY
      (AI missed it — should have flagged higher)
    - If the AI predicted HIGH risk and the judge APPROVED → PENALTY
      (AI was too aggressive — false alarm)
    - If the AI predicted LOW risk and the judge APPROVED → REWARD
      (AI correctly identified it as safe)

The accumulated feedback is stored in the `rl_feedback` table and used
to compute an adjustment factor for future risk scoring.

This is a simplified RL approach (no neural networks, no Q-learning).
It uses a running average of rewards/penalties to shift future scores.
"""

from app.database import get_connection, log_audit


# ── Risk Threshold ────────────────────────────────────────────
# Scores above this are considered "high risk" by the AI
HIGH_RISK_THRESHOLD = 0.5

# ── Reward / Penalty Values ──────────────────────────────────
REWARD_VALUE = 1.0      # AI correctly predicted the outcome
PENALTY_VALUE = -1.0    # AI incorrectly predicted the outcome
NEUTRAL_VALUE = 0.0     # needs_review — no strong signal


def record_feedback(
    case_id: int,
    verdict: str,
    ai_risk_score: float = None,
) -> dict:
    """
    Record RL feedback based on a judge's decision vs. AI prediction.

    Computes a reward or penalty and stores it in the rl_feedback table.

    Args:
        case_id:       Case that was decided.
        verdict:       Judge's verdict (approved/rejected/needs_review).
        ai_risk_score: The AI's risk score for this case (0.0 to 1.0).

    Returns:
        dict with feedback details.
    """
    if ai_risk_score is None:
        # No AI analysis was run; can't compute feedback
        return {
            "case_id": case_id,
            "feedback": "skipped",
            "reason": "No AI risk score available for this case.",
        }

    ai_predicted_high = ai_risk_score >= HIGH_RISK_THRESHOLD

    # Determine reward or penalty
    if verdict == "needs_review":
        reward = NEUTRAL_VALUE
        feedback_type = "neutral"
        reason = "Judge requested more review — no clear signal for RL."
    elif verdict == "rejected":
        if ai_predicted_high:
            reward = REWARD_VALUE
            feedback_type = "reward"
            reason = (
                f"AI correctly flagged high risk (score={ai_risk_score:.2f}) "
                f"and judge rejected the case."
            )
        else:
            reward = PENALTY_VALUE
            feedback_type = "penalty"
            reason = (
                f"AI predicted low risk (score={ai_risk_score:.2f}) "
                f"but judge rejected — AI missed the issue."
            )
    elif verdict == "approved":
        if ai_predicted_high:
            reward = PENALTY_VALUE
            feedback_type = "penalty"
            reason = (
                f"AI flagged high risk (score={ai_risk_score:.2f}) "
                f"but judge approved — AI was too aggressive (false alarm)."
            )
        else:
            reward = REWARD_VALUE
            feedback_type = "reward"
            reason = (
                f"AI correctly predicted low risk (score={ai_risk_score:.2f}) "
                f"and judge approved the case."
            )
    else:
        reward = NEUTRAL_VALUE
        feedback_type = "neutral"
        reason = f"Unknown verdict '{verdict}'."

    # Store in database
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("""
        INSERT INTO rl_feedback
            (case_id, ai_risk_score, judge_verdict, reward, feedback_type, reason)
        VALUES (?, ?, ?, ?, ?, ?)
    """, (case_id, ai_risk_score, verdict, reward, feedback_type, reason))
    conn.commit()
    feedback_id = cursor.lastrowid
    conn.close()

    log_audit(
        action="RL_FEEDBACK",
        performed_by="system",
        role="system",
        details=(
            f"RL feedback #{feedback_id} for case #{case_id}: "
            f"{feedback_type} (reward={reward:+.1f})"
        ),
    )

    return {
        "feedback_id": feedback_id,
        "case_id": case_id,
        "ai_risk_score": ai_risk_score,
        "judge_verdict": verdict,
        "reward": reward,
        "feedback_type": feedback_type,
        "reason": reason,
    }


def get_adjustment_factor() -> float:
    """
    Compute a risk score adjustment factor from accumulated RL feedback.

    The adjustment is the running average of all rewards/penalties.
    - Positive avg → AI is too aggressive, should lower scores
    - Negative avg → AI is too lenient, should raise scores

    Returns:
        float adjustment factor (typically -0.1 to +0.1).
        Applied as: adjusted_score = base_score - adjustment
    """
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("""
        SELECT AVG(reward) as avg_reward, COUNT(*) as total
        FROM rl_feedback
        WHERE feedback_type != 'neutral'
    """)
    row = cursor.fetchone()
    conn.close()

    if row is None or row["total"] == 0:
        return 0.0

    avg_reward = row["avg_reward"] or 0.0
    total = row["total"]

    # Scale adjustment: more feedback → more confidence in adjustment
    # Cap at ±0.15 to avoid wild swings
    confidence = min(total / 20.0, 1.0)  # full confidence after 20 feedbacks
    raw_adjustment = avg_reward * 0.15 * confidence

    return round(max(-0.15, min(0.15, raw_adjustment)), 4)


def get_adjusted_risk_score(base_score: float) -> float:
    """
    Apply RL adjustment to a base risk score.

    Args:
        base_score: The raw AI risk score (0.0 to 1.0).

    Returns:
        Adjusted score, clamped to [0.0, 1.0].
    """
    adjustment = get_adjustment_factor()
    adjusted = base_score - adjustment  # subtract because positive adj means "lower scores"
    return round(max(0.0, min(1.0, adjusted)), 2)


def get_rl_stats() -> dict:
    """
    Get RL feedback statistics.

    Returns:
        dict with total feedback, rewards, penalties, adjustment factor.
    """
    conn = get_connection()
    cursor = conn.cursor()

    # Overall stats
    cursor.execute("""
        SELECT
            COUNT(*) as total,
            SUM(CASE WHEN feedback_type = 'reward' THEN 1 ELSE 0 END) as rewards,
            SUM(CASE WHEN feedback_type = 'penalty' THEN 1 ELSE 0 END) as penalties,
            SUM(CASE WHEN feedback_type = 'neutral' THEN 1 ELSE 0 END) as neutrals,
            AVG(reward) as avg_reward,
            SUM(reward) as total_reward
        FROM rl_feedback
    """)
    row = cursor.fetchone()

    # Recent feedback (last 10)
    cursor.execute("""
        SELECT * FROM rl_feedback
        ORDER BY created_at DESC
        LIMIT 10
    """)
    recent = [dict(r) for r in cursor.fetchall()]
    conn.close()

    adjustment = get_adjustment_factor()

    return {
        "total_feedback": row["total"] or 0,
        "rewards": row["rewards"] or 0,
        "penalties": row["penalties"] or 0,
        "neutrals": row["neutrals"] or 0,
        "average_reward": round(row["avg_reward"] or 0.0, 4),
        "total_reward": round(row["total_reward"] or 0.0, 2),
        "current_adjustment_factor": adjustment,
        "interpretation": _interpret_adjustment(adjustment),
        "recent_feedback": recent,
    }


def _interpret_adjustment(adjustment: float) -> str:
    """Generate a human-readable interpretation of the adjustment factor."""
    if abs(adjustment) < 0.01:
        return "AI risk scoring is well-calibrated. No adjustment needed."
    elif adjustment > 0:
        return (
            f"AI tends to over-estimate risk (adjustment: {adjustment:+.4f}). "
            "Future scores will be slightly lowered."
        )
    else:
        return (
            f"AI tends to under-estimate risk (adjustment: {adjustment:+.4f}). "
            "Future scores will be slightly raised."
        )
