"""Shared offline AI Quality Engineering library for PyTest + SQLite3 labs."""

from .collector import EvalCollector, EvalRecord
from .datasets import GoldenCase, RubricScore, evaluate_dataset, load_csv_dataset, load_jsonl_dataset, score_response
from .hybrid import ReadabilityReport, assess_readability, run_hybrid_dispute_check
from .mock_ai_server import AIServiceClient, MockAIServer
from .probabilistic import (
    DefectEvidencePacket,
    StabilityVerdict,
    build_defect_evidence,
    classify_stability,
    compute_pass_at_k,
)
from .sql_store import EvalDatabase

__all__ = [
    "AIServiceClient",
    "DefectEvidencePacket",
    "EvalCollector",
    "EvalDatabase",
    "EvalRecord",
    "GoldenCase",
    "MockAIServer",
    "ReadabilityReport",
    "RubricScore",
    "StabilityVerdict",
    "assess_readability",
    "build_defect_evidence",
    "classify_stability",
    "compute_pass_at_k",
    "evaluate_dataset",
    "load_csv_dataset",
    "load_jsonl_dataset",
    "run_hybrid_dispute_check",
    "score_response",
]
