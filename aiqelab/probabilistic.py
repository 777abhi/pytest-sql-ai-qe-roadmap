"""Probabilistic pass@k assertions, flaky-vs-regression triage, and defect evidence packets."""

from __future__ import annotations

import hashlib
import json
import math
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from enum import Enum
from pathlib import Path
from typing import Dict, Sequence


class StabilityVerdict(str, Enum):
    STABLE_PASS = "STABLE_PASS"
    FLAKY = "FLAKY"
    REGRESSION = "REGRESSION"
    SYSTEMIC_FAILURE = "SYSTEMIC_FAILURE"


def compute_pass_at_k(n: int, c: int, k: int) -> float:
    """Unbiased pass@k estimator: 1 - C(n-c, k) / C(n, k)."""
    if n <= 0 or k <= 0 or k > n:
        raise ValueError(f"Invalid pass@k arguments: n={n}, c={c}, k={k}")
    if c <= 0:
        return 0.0
    if n - c < k:
        return 1.0
    return round(1.0 - (math.comb(n - c, k) / math.comb(n, k)), 4)


def classify_stability(
    current_outcomes: Sequence[bool],
    baseline_pass_rate: float = 0.95,
    regression_drop_threshold: float = 0.25,
) -> StabilityVerdict:
    """Distinguish stable passes, probabilistic flakiness, and true regressions."""
    if not current_outcomes:
        raise ValueError("current_outcomes must not be empty")
    current_rate = sum(1 for x in current_outcomes if x) / len(current_outcomes)
    if current_rate == 1.0:
        return StabilityVerdict.STABLE_PASS
    if current_rate == 0.0:
        return StabilityVerdict.SYSTEMIC_FAILURE
    if (baseline_pass_rate - current_rate) >= regression_drop_threshold:
        return StabilityVerdict.REGRESSION
    return StabilityVerdict.FLAKY


@dataclass(frozen=True)
class DefectEvidencePacket:
    packet_id: str
    created_at_utc: str
    case_id: str
    prompt: str
    model_version: str
    seed: int
    parameters: Dict[str, object]
    response: str
    rubric_score: float
    severity: str  # P0_CRITICAL | P1_HIGH | P2_MEDIUM | P3_LOW
    verdict: str
    rationale: str
    evidence_sha256: str

    def to_json(self) -> str:
        return json.dumps(asdict(self), indent=2, sort_keys=True)

    def save(self, path: Path | str) -> Path:
        target = Path(path)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(self.to_json(), encoding="utf-8")
        return target


def build_defect_evidence(
    *,
    case_id: str,
    prompt: str,
    model_version: str,
    seed: int,
    parameters: Dict[str, object],
    response: str,
    rubric_score: float,
    severity: str,
    verdict: StabilityVerdict,
    rationale: str,
) -> DefectEvidencePacket:
    """Create a reproducible, hash-fingerprinted defect packet for non-deterministic AI failures."""
    canonical = json.dumps(
        {
            "case_id": case_id,
            "prompt": prompt,
            "model_version": model_version,
            "seed": seed,
            "parameters": parameters,
            "response": response,
            "rubric_score": round(rubric_score, 4),
            "severity": severity,
            "verdict": verdict.value,
        },
        sort_keys=True,
    )
    digest = hashlib.sha256(canonical.encode("utf-8")).hexdigest()
    return DefectEvidencePacket(
        packet_id=f"DEF-{case_id}-{digest[:8]}",
        created_at_utc=datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        case_id=case_id,
        prompt=prompt,
        model_version=model_version,
        seed=seed,
        parameters=dict(parameters),
        response=response,
        rubric_score=round(rubric_score, 4),
        severity=severity,
        verdict=verdict.value,
        rationale=rationale,
        evidence_sha256=digest,
    )
