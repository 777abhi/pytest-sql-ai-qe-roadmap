"""Day 4: Local AI REST Contract, HTTP 429 Retry-After Backoff, Timeout & SSE Streaming Tests."""

from __future__ import annotations

import socket
import urllib.error

import pytest

from aiqelab import AIServiceClient, MockAIServer


@pytest.mark.api
def test_rest_chat_completion_json_schema_contract(ai_client: AIServiceClient) -> None:
    payload, attempts = ai_client.chat_completion(
        "How do I check my policy deductible and claim status?",
        model="finserv-assist-2025-02",
    )
    assert attempts == 1
    assert payload["model"] == "finserv-assist-2025-02"
    assert isinstance(payload["choices"], list) and len(payload["choices"]) == 1
    choice = payload["choices"][0]
    assert choice["finish_reason"] == "stop"
    assert choice["message"]["role"] == "assistant"
    assert "deductible" in choice["message"]["content"].lower()

    usage = payload["usage"]
    assert usage["prompt_tokens"] > 0
    assert usage["completion_tokens"] > 0
    assert usage["total_tokens"] == usage["prompt_tokens"] + usage["completion_tokens"]


@pytest.mark.api
def test_http_429_retry_after_backoff_recovers(mock_ai_server: MockAIServer, ai_client: AIServiceClient) -> None:
    mock_ai_server.set_rate_limit_failures(2)
    payload, attempts = ai_client.chat_completion("I want to open a billing dispute for an unrecognized charge.")
    assert attempts == 3
    assert "dispute" in payload["choices"][0]["message"]["content"].lower()


@pytest.mark.api
def test_timeout_guardrail_raises_on_slow_upstream(ai_client: AIServiceClient) -> None:
    with pytest.raises((TimeoutError, socket.timeout, urllib.error.URLError)):
        ai_client.chat_completion(
            "Check my account statement",
            timeout=0.05,
            simulate_delay_sec=0.35,
        )


@pytest.mark.api
def test_sse_streaming_chunks_reassemble_cleanly(ai_client: AIServiceClient) -> None:
    reassembled, chunks = ai_client.stream_completion(
        "I lost my job and need hardship support for my upcoming bill."
    )
    assert len(chunks) > 5
    assert "hardship support" in reassembled.lower()
    assert "specialist advisor" in reassembled.lower()
