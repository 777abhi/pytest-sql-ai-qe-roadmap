"""Root PyTest configuration and shared fixtures for AI Quality Engineering."""

from __future__ import annotations

from typing import Generator

import pytest

from aiqelab import AIServiceClient, EvalCollector, EvalDatabase, MockAIServer


@pytest.fixture(scope="function")
def eval_collector() -> EvalCollector:
    """Fresh structured evaluation collector per test function."""
    return EvalCollector(suite_name="ai-qe-pytest-suite")


@pytest.fixture(scope="function")
def curated_sqlite_db() -> Generator[EvalDatabase, None, None]:
    """In-memory SQLite3 database pre-seeded with a clean, leak-free golden dataset."""
    db = EvalDatabase(":memory:")
    db.seed_curated_dataset()
    try:
        yield db
    finally:
        db.close()


@pytest.fixture(scope="module")
def mock_ai_server() -> Generator[MockAIServer, None, None]:
    """Local ThreadingHTTPServer exposing REST and SSE streaming AI endpoints."""
    with MockAIServer() as server:
        yield server


@pytest.fixture(scope="function")
def ai_client(mock_ai_server: MockAIServer) -> AIServiceClient:
    """Resilient HTTP client connected to the local mock AI gateway."""
    mock_ai_server.set_rate_limit_failures(0)
    return AIServiceClient(mock_ai_server.base_url, max_retries=3)
