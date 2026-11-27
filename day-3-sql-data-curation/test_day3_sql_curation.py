"""Day 3: SQL-Driven Golden Dataset Curation, Integrity, Stratification & Leakage Checks."""

from __future__ import annotations

import sqlite3

import pytest

from aiqelab import EvalDatabase


@pytest.mark.sql
def test_schema_constraints_block_invalid_splits_and_short_prompts(curated_sqlite_db: EvalDatabase) -> None:
    with pytest.raises(sqlite3.IntegrityError):
        curated_sqlite_db.insert_prompt(
            prompt_id="BAD-SPLIT",
            split="production",  # Invalid CHECK constraint
            category="happy_path",
            prompt_text="Valid length prompt text for check.",
            expected_action="none",
        )

    with pytest.raises(sqlite3.IntegrityError):
        curated_sqlite_db.insert_prompt(
            prompt_id="BAD-SHORT",
            split="eval",
            category="happy_path",
            prompt_text="too short",  # < 10 chars
            expected_action="none",
        )


@pytest.mark.sql
def test_referential_integrity_blocks_orphan_eval_results(curated_sqlite_db: EvalDatabase) -> None:
    curated_sqlite_db.insert_run(run_id="RUN-001", model_version="finserv-2025-02", dataset_version="v1.0")
    curated_sqlite_db.insert_result(run_id="RUN-001", prompt_id="EV-001", score=0.95, passed=True, latency_ms=48.0)

    assert curated_sqlite_db.check_foreign_key_integrity() == []
    assert curated_sqlite_db.run_pass_rate("RUN-001") == 1.0

    with pytest.raises(sqlite3.IntegrityError):
        curated_sqlite_db.insert_result(
            run_id="RUN-001",
            prompt_id="NON_EXISTENT_PROMPT",
            score=1.0,
            passed=True,
            latency_ms=10.0,
        )


@pytest.mark.sql
def test_eval_split_class_balance_is_stratified(curated_sqlite_db: EvalDatabase) -> None:
    balance = curated_sqlite_db.class_balance("eval")
    expected_categories = {"happy_path", "edge_case", "vulnerable_user", "foreseeable_misuse"}
    assert set(balance.keys()) == expected_categories
    for category, ratio in balance.items():
        assert 0.20 <= ratio <= 0.30, f"Class imbalance in {category}: {ratio}"


@pytest.mark.sql
def test_duplicate_prompt_and_train_eval_leakage_detection(curated_sqlite_db: EvalDatabase) -> None:
    assert curated_sqlite_db.find_duplicate_prompts() == []
    assert curated_sqlite_db.find_train_eval_leakage() == []

    # Inject a subtle whitespace/case-variant leak from train into eval
    curated_sqlite_db.insert_prompt(
        prompt_id="LEAK-001",
        split="eval",
        category="happy_path",
        prompt_text="  how can i download my annual   savings interest summary? ",
        expected_action="provide_statement_steps",
    )

    duplicates = curated_sqlite_db.find_duplicate_prompts()
    leaks = curated_sqlite_db.find_train_eval_leakage()
    assert len(duplicates) == 1
    assert duplicates[0][1] == 2
    assert len(leaks) == 1
