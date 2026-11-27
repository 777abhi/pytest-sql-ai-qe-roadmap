#!/usr/bin/env python3
"""Day 7: Reusable AI Test Practice CI/CD Release Gate (PyTest + SQL + JUnit Aggregator)."""

from __future__ import annotations

import json
import subprocess
import sys
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Dict, List

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from aiqelab import EvalDatabase  # noqa: E402
from aiqelab.datasets import evaluate_dataset, load_csv_dataset, load_jsonl_dataset  # noqa: E402


def parse_junit_metrics(xml_path: Path) -> Dict[str, int]:
    if not xml_path.exists():
        return {"tests": 0, "failures": 1, "errors": 0, "skipped": 0}
    root = ET.parse(xml_path).getroot()
    suite = root.find("testsuite") if root.tag == "testsuites" else root
    if suite is None:
        return {"tests": 0, "failures": 1, "errors": 0, "skipped": 0}
    return {
        "tests": int(suite.attrib.get("tests", "0")),
        "failures": int(suite.attrib.get("failures", "0")),
        "errors": int(suite.attrib.get("errors", "0")),
        "skipped": int(suite.attrib.get("skipped", "0")),
    }


def evaluate_release_gate(
    *,
    junit_metrics: Dict[str, int],
    sql_duplicates: int,
    sql_leakage: int,
    sql_fk_violations: int,
    golden_pass_rate: float,
    golden_breaches: List[str],
    min_golden_pass_rate: float = 0.95,
) -> Dict[str, object]:
    """Pure release gate evaluator returning OPEN or CLOSED with explicit blocking_reasons."""
    blocking_reasons: List[str] = []

    if junit_metrics.get("tests", 0) <= 0:
        blocking_reasons.append("No PyTest test cases executed")
    if junit_metrics.get("failures", 0) > 0:
        blocking_reasons.append(f"PyTest failures detected: {junit_metrics['failures']}")
    if junit_metrics.get("errors", 0) > 0:
        blocking_reasons.append(f"PyTest errors detected: {junit_metrics['errors']}")
    if sql_duplicates > 0:
        blocking_reasons.append(f"SQL duplicate prompts detected: {sql_duplicates}")
    if sql_leakage > 0:
        blocking_reasons.append(f"SQL train/eval leakage detected: {sql_leakage}")
    if sql_fk_violations > 0:
        blocking_reasons.append(f"SQL foreign-key violations detected: {sql_fk_violations}")
    if golden_pass_rate < min_golden_pass_rate:
        blocking_reasons.append(
            f"Golden dataset pass rate {golden_pass_rate:.2f} < threshold {min_golden_pass_rate:.2f}"
        )
    blocking_reasons.extend(golden_breaches)

    status = "OPEN" if not blocking_reasons else "CLOSED"
    return {
        "gate_status": status,
        "blocking_reasons": blocking_reasons,
        "metrics": {
            "junit": junit_metrics,
            "sql": {
                "duplicates": sql_duplicates,
                "train_eval_leakage": sql_leakage,
                "foreign_key_violations": sql_fk_violations,
            },
            "golden_dataset": {
                "overall_pass_rate": golden_pass_rate,
                "min_threshold": min_golden_pass_rate,
            },
        },
    }


def run_cli_gate(output_report: Path | None = None) -> int:
    artifacts_dir = REPO_ROOT / "artifacts"
    artifacts_dir.mkdir(parents=True, exist_ok=True)
    junit_path = artifacts_dir / "junit-all.xml"
    report_path = output_report or (REPO_ROOT / "gate-report.json")

    # 1. Execute Days 1-6 PyTest suites with JUnit XML export
    cmd = [
        sys.executable,
        "-m",
        "pytest",
        "day-1-pytest-architecture",
        "day-2-golden-datasets",
        "day-3-sql-data-curation",
        "day-4-ai-rest-streaming-api",
        "day-5-probabilistic-defect-evidence",
        "day-6-hybrid-regression",
        f"--junitxml={junit_path}",
    ]
    proc = subprocess.run(cmd, cwd=REPO_ROOT, capture_output=True, text=True)
    junit_metrics = parse_junit_metrics(junit_path)

    # 2. Verify SQLite golden dataset integrity & leakage
    db = EvalDatabase(":memory:")
    db.seed_curated_dataset()
    sql_dups = len(db.find_duplicate_prompts())
    sql_leaks = len(db.find_train_eval_leakage())
    sql_fks = len(db.check_foreign_key_integrity())
    db.close()

    # 3. Aggregate Day 2 golden dataset rubric metrics
    d2_dir = REPO_ROOT / "day-2-golden-datasets"
    cases = load_jsonl_dataset(d2_dir / "golden_cases.jsonl") + load_csv_dataset(d2_dir / "golden_cases.csv")
    eval_summary = evaluate_dataset(cases)

    verdict = evaluate_release_gate(
        junit_metrics=junit_metrics,
        sql_duplicates=sql_dups,
        sql_leakage=sql_leaks,
        sql_fk_violations=sql_fks,
        golden_pass_rate=float(eval_summary["overall_pass_rate"]),
        golden_breaches=list(eval_summary["breaches"]),
    )
    verdict["pytest_returncode"] = proc.returncode

    report_path.write_text(json.dumps(verdict, indent=2), encoding="utf-8")
    print(json.dumps(verdict, indent=2))
    return 0 if verdict["gate_status"] == "OPEN" and proc.returncode == 0 else 1


if __name__ == "__main__":
    raise SystemExit(run_cli_gate())
