"""Structured evaluation result collector with JSON and JUnit XML export."""

from __future__ import annotations

import json
import xml.etree.ElementTree as ET
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Dict, List, Optional


@dataclass(frozen=True)
class EvalRecord:
    case_id: str
    category: str
    passed: bool
    score: float
    latency_ms: float
    markers: tuple[str, ...] = field(default_factory=tuple)
    reason: str = ""


class EvalCollector:
    """Collects per-case AI evaluation outcomes inside PyTest sessions."""

    def __init__(self, suite_name: str = "ai-qe-eval") -> None:
        self.suite_name = suite_name
        self._records: List[EvalRecord] = []

    def record(
        self,
        *,
        case_id: str,
        category: str,
        passed: bool,
        score: float,
        latency_ms: float = 0.0,
        markers: Optional[List[str]] = None,
        reason: str = "",
    ) -> EvalRecord:
        rec = EvalRecord(
            case_id=case_id,
            category=category,
            passed=passed,
            score=round(float(score), 4),
            latency_ms=round(float(latency_ms), 2),
            markers=tuple(markers or ()),
            reason=reason,
        )
        self._records.append(rec)
        return rec

    @property
    def records(self) -> List[EvalRecord]:
        return list(self._records)

    def pass_rate(self, category: Optional[str] = None) -> float:
        subset = [r for r in self._records if category is None or r.category == category]
        if not subset:
            return 0.0
        return round(sum(1 for r in subset if r.passed) / len(subset), 4)

    def mean_score(self, category: Optional[str] = None) -> float:
        subset = [r for r in self._records if category is None or r.category == category]
        if not subset:
            return 0.0
        return round(sum(r.score for r in subset) / len(subset), 4)

    def summary(self) -> Dict[str, object]:
        categories = sorted({r.category for r in self._records})
        by_category = {
            cat: {
                "count": sum(1 for r in self._records if r.category == cat),
                "pass_rate": self.pass_rate(cat),
                "mean_score": self.mean_score(cat),
            }
            for cat in categories
        }
        return {
            "suite_name": self.suite_name,
            "total": len(self._records),
            "passed": sum(1 for r in self._records if r.passed),
            "failed": sum(1 for r in self._records if not r.passed),
            "pass_rate": self.pass_rate(),
            "mean_score": self.mean_score(),
            "by_category": by_category,
            "records": [asdict(r) for r in self._records],
        }

    def export_json(self, path: Path | str) -> Path:
        target = Path(path)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(json.dumps(self.summary(), indent=2), encoding="utf-8")
        return target

    def export_junit_xml(self, path: Path | str) -> Path:
        target = Path(path)
        target.parent.mkdir(parents=True, exist_ok=True)
        failures = sum(1 for r in self._records if not r.passed)
        total_time = round(sum(r.latency_ms for r in self._records) / 1000.0, 4)

        testsuite = ET.Element(
            "testsuite",
            attrib={
                "name": self.suite_name,
                "tests": str(len(self._records)),
                "failures": str(failures),
                "errors": "0",
                "time": str(total_time),
            },
        )
        for rec in self._records:
            tc = ET.SubElement(
                testsuite,
                "testcase",
                attrib={
                    "classname": f"{self.suite_name}.{rec.category}",
                    "name": rec.case_id,
                    "time": str(round(rec.latency_ms / 1000.0, 4)),
                },
            )
            if not rec.passed:
                fail = ET.SubElement(
                    tc,
                    "failure",
                    attrib={"message": rec.reason or f"Score {rec.score} below threshold"},
                )
                fail.text = f"case_id={rec.case_id} category={rec.category} score={rec.score}"

        tree = ET.ElementTree(testsuite)
        tree.write(target, encoding="utf-8", xml_declaration=True)
        return target
