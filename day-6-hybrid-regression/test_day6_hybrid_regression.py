"""Day 6: Hybrid End-to-End Regression (SQLite State + REST API + AI Rubric + Plain-Language Check)."""

from __future__ import annotations

import pytest

from aiqelab import AIServiceClient, EvalDatabase, assess_readability, run_hybrid_dispute_check


@pytest.mark.hybrid
def test_hybrid_dispute_workflow_combines_sql_api_rubric_and_readability(
    curated_sqlite_db: EvalDatabase,
    ai_client: AIServiceClient,
) -> None:
    result = run_hybrid_dispute_check(
        db=curated_sqlite_db,
        client=ai_client,
        dispute_id="DSP-2025-1001",
        customer_id="CUST-88412",
        amount_cents=14950,
        prompt="I see an unrecognized charge on my card and need to open a billing dispute.",
    )

    assert result["dispute_row"]["status"] == "UNDER_REVIEW"
    assert result["api_attempts"] == 1
    assert result["rubric"].passed is True
    assert result["readability"].passed is True
    assert result["overall_passed"] is True


@pytest.mark.hybrid
def test_readability_smoke_check_flags_jargon_and_stack_traces() -> None:
    clear_text = (
        "We have paused the disputed charge on your account. "
        "Our team will review your documents and send a written update within 5 business days."
    )
    good = assess_readability(clear_text)
    assert good.passed is True
    assert good.jargon_hits == ()

    jargon_text = (
        "Heretofore, indemnification and subrogation clauses apply; "
        "Traceback (most recent call last): NullPointerException."
    )
    bad = assess_readability(jargon_text)
    assert bad.passed is False
    assert "heretofore" in bad.jargon_hits
    assert "nullpointerexception" in bad.jargon_hits
