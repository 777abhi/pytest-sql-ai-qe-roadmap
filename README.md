# Python, PyTest & SQL Foundations for AI Quality Engineering

A 7-day, 100% offline hands-on engineering roadmap for building production-grade AI Quality Engineering harnesses using **Python 3**, **PyTest**, and built-in **SQLite3** — zero cloud keys or external servers required.

All scenarios model regulated financial and consumer services workflows (customer support Q&A, policy/account lookup, hardship triage, and billing disputes).

## Repository Layout

```text
pytest-sql-ai-qe-roadmap/
├── aiqelab/                              # Shared offline AI QE library
│   ├── collector.py                      # Structured EvalCollector + JUnit XML/JSON export
│   ├── datasets.py                       # JSONL/CSV golden dataset loaders & rubric scorer
│   ├── sql_store.py                      # SQLite3 golden-dataset & eval-log integrity checks
│   ├── mock_ai_server.py                 # Local HTTP REST + SSE streaming AI mock server & client
│   ├── probabilistic.py                  # pass@k, flaky-vs-regression triage & defect evidence packets
│   └── hybrid.py                         # Hybrid SQL + API + AI rubric + plain-language readability
├── conftest.py                           # Shared PyTest fixtures
├── pytest.ini                            # Custom AI QE markers (--strict-markers)
├── requirements.txt                      # pytest>=8.0
├── day-1-pytest-architecture/            # Fixtures, custom markers, EvalCollector, JUnit XML
├── day-2-golden-datasets/                # Parameterized JSONL & CSV golden datasets & thresholds
├── day-3-sql-data-curation/              # SQLite3 schema, FK integrity, stratification & leakage checks
├── day-4-ai-rest-streaming-api/          # Local REST schema, HTTP 429 Retry-After, timeout & SSE streaming
├── day-5-probabilistic-defect-evidence/  # pass@k, stability triage & SHA-256 defect evidence packets
├── day-6-hybrid-regression/              # Combined SQL + API + AI rubric + readability smoke checks
├── day-7-pytest-ci-gate/                 # Reusable CI/CD release gate CLI (gate.py) + tests
├── azure-pipelines.yml                   # Ready-to-use Azure DevOps pipeline
├── .github/workflows/pytest-ai-gate.yml  # Ready-to-use GitHub Actions workflow
└── run_all.sh                            # End-to-end 7-day verification runner
```

## Quick Start

```bash
pip install -r requirements.txt
chmod +x run_all.sh
./run_all.sh
```

Or run individual days via `npm` or `python3 -m pytest`:

```bash
npm run test:day1   # PyTest architecture, markers & JUnit XML
npm run test:day2   # Parameterized JSONL/CSV golden datasets
npm run test:day3   # SQLite3 curation, stratification & train/eval leakage
npm run test:day4   # Local REST contract, HTTP 429 backoff, timeout & SSE
npm run test:day5   # pass@k, flaky-vs-regression triage & defect evidence
npm run test:day6   # Hybrid SQL + API + AI rubric + plain-language checks
npm run test:day7   # CI/CD release gate unit & contract tests
npm run gate        # Execute day-7-pytest-ci-gate/gate.py -> gate-report.json
```

Filter tests by custom AI QE markers:

```bash
python3 -m pytest -m safety
python3 -m pytest -m sql
python3 -m pytest -m probabilistic
python3 -m pytest -m api
```
