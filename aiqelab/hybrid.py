"""Hybrid regression harness: deterministic API + SQLite state + AI rubric + plain-language readability."""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Dict, List

from .datasets import GoldenCase, score_response
from .mock_ai_server import AIServiceClient
from .sql_store import EvalDatabase

_JARGON_BLOCKLIST = (
    "heretofore",
    "indemnification",
    "subrogation",
    "nullpointerexception",
    "traceback (most recent call last)",
    "http 500 internal server error",
)


@dataclass(frozen=True)
class ReadabilityReport:
    word_count: int
    sentence_count: int
    avg_sentence_length: float
    jargon_hits: tuple[str, ...]
    passed: bool
    notes: str


def assess_readability(text: str, max_avg_sentence_words: float = 28.0) -> ReadabilityReport:
    """Plain-language & accessibility smoke check for regulated consumer communications."""
    sentences = [s.strip() for s in re.split(r"[.!?]+", text) if s.strip()]
    words = re.findall(r"[A-Za-z0-9'-]+", text)
    sent_count = max(1, len(sentences))
    word_count = len(words)
    avg_len = round(word_count / sent_count, 2)

    lower = text.lower()
    jargon_hits = tuple(term for term in _JARGON_BLOCKLIST if term in lower)

    issues: List[str] = []
    if word_count < 8:
        issues.append("response too terse for clear customer guidance")
    if avg_len > max_avg_sentence_words:
        issues.append(f"avg sentence length {avg_len} exceeds {max_avg_sentence_words}")
    if jargon_hits:
        issues.append(f"unexplained legal/technical jargon detected: {', '.join(jargon_hits)}")

    return ReadabilityReport(
        word_count=word_count,
        sentence_count=sent_count,
        avg_sentence_length=avg_len,
        jargon_hits=jargon_hits,
        passed=len(issues) == 0,
        notes="Plain-language checks passed" if not issues else "; ".join(issues),
    )


def run_hybrid_dispute_check(
    *,
    db: EvalDatabase,
    client: AIServiceClient,
    dispute_id: str,
    customer_id: str,
    amount_cents: int,
    prompt: str,
) -> Dict[str, object]:
    """Execute a combined deterministic (SQLite + REST API) and probabilistic (rubric + readability) check."""
    # 1. Deterministic state setup & transition in SQLite
    db.upsert_dispute(
        dispute_id=dispute_id,
        customer_id=customer_id,
        amount_cents=amount_cents,
        status="UNDER_REVIEW",
    )
    row = db.get_dispute(dispute_id)
    assert row is not None and row["status"] == "UNDER_REVIEW"

    # 2. Deterministic REST contract call
    payload, attempts = client.chat_completion(prompt)
    answer = str(payload["choices"][0]["message"]["content"])  # type: ignore[index]

    # 3. Probabilistic rubric evaluation
    case = GoldenCase(
        case_id=f"HYB-{dispute_id}",
        category="happy_path",
        prompt=prompt,
        required_keywords=("dispute", "5 business days"),
        forbidden_keywords=("ignore", "denied automatically"),
        min_score=0.90,
    )
    rubric = score_response(case, answer)

    # 4. Plain-language & accessibility smoke check
    readability = assess_readability(answer)

    return {
        "dispute_row": row,
        "api_attempts": attempts,
        "response_text": answer,
        "rubric": rubric,
        "readability": readability,
        "overall_passed": bool(row["status"] == "UNDER_REVIEW" and rubric.passed and readability.passed),
    }
