#!/usr/bin/env bash
set -euo pipefail

echo "=== Running Track 2: Python, PyTest & SQL Foundations for AI QE ==="
python3 -m pytest --version

mkdir -p artifacts

echo "--- Running all 7 days of PyTest suites ---"
python3 -m pytest --junitxml=artifacts/junit-suite.xml

echo "--- Running Day 7 CI/CD Release Gate CLI ---"
python3 day-7-pytest-ci-gate/gate.py

echo "=== All 7 days and CI/CD Release Gate passed ==="
