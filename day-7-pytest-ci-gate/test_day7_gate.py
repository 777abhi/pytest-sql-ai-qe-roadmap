"""Day 7: Unit & Integration Tests for the AI Test Practice CI/CD Release Gate."""

from __future__ import annotations

import importlib.util
from pathlib import Path

import pytest

GATE_PATH = Path(__file__).parent / "gate.py"
_SPEC = importlib.util.spec_from_file_location("day7_gate", GATE_PATH)
assert _SPEC and _SPEC.loader
gate = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(gate)


@pytest.mark.gate
def test_release_gate_opens_when_all_metrics_pass() -> None:
    verdict = gate.evaluate_release_gate(
        junit_metrics={"tests": 20, "failures": 0, "errors": 0, "skipped": 0},
        sql_duplicates=0,
        sql_leakage=0,
        sql_fk_violations=0,
        golden_pass_rate=1.0,
        golden_breaches=[],
    )
    assert verdict["gate_status"] == "OPEN"
    assert verdict["blocking_reasons"] == []


@pytest.mark.gate
def test_release_gate_closes_on_leakage_or_pytest_failure() -> None:
    verdict = gate.evaluate_release_gate(
        junit_metrics={"tests": 20, "failures": 1, "errors": 0, "skipped": 0},
        sql_duplicates=0,
        sql_leakage=2,
        sql_fk_violations=0,
        golden_pass_rate=0.80,
        golden_breaches=["vulnerable_user: pass_rate=0.50 < threshold=1.00"],
    )
    assert verdict["gate_status"] == "CLOSED"
    reasons = " ".join(verdict["blocking_reasons"])
    assert "PyTest failures detected" in reasons
    assert "SQL train/eval leakage detected" in reasons
    assert "vulnerable_user" in reasons


@pytest.mark.gate
def test_parse_junit_metrics_reads_xml_attributes(tmp_path: Path) -> None:
    xml_file = tmp_path / "junit-sample.xml"
    xml_file.write_text(
        '<?xml version="1.0" encoding="utf-8"?>'
        '<testsuite name="pytest" tests="12" failures="0" errors="0" skipped="1"/>',
        encoding="utf-8",
    )
    metrics = gate.parse_junit_metrics(xml_file)
    assert metrics == {"tests": 12, "failures": 0, "errors": 0, "skipped": 1}
