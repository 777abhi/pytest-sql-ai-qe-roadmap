"""Local Python http.server mock AI REST & SSE streaming server + resilient client."""

from __future__ import annotations

import json
import threading
import time
import urllib.error
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Dict, List, Optional, Tuple

from .datasets import simulated_regulated_assistant


class _MockAIHandler(BaseHTTPRequestHandler):
    """Handles /health, /v1/chat/completions, /v1/chat/stream, and simulated faults."""

    # Server-level fault injection state attached to self.server
    def log_message(self, format: str, *args: object) -> None:  # noqa: A002
        return  # Keep PyTest output clean

    def _read_json(self) -> Dict[str, object]:
        length = int(self.headers.get("Content-Length", "0"))
        raw = self.rfile.read(length) if length > 0 else b"{}"
        return json.loads(raw.decode("utf-8"))

    def _send_json(self, status: int, payload: Dict[str, object], extra_headers: Optional[Dict[str, str]] = None) -> None:
        body = json.dumps(payload).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        if extra_headers:
            for k, v in extra_headers.items():
                self.send_header(k, v)
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self) -> None:
        if self.path == "/health":
            self._send_json(200, {"status": "ok", "service": "mock-ai-gateway"})
            return
        self._send_json(404, {"error": "not_found"})

    def do_POST(self) -> None:
        body = self._read_json()
        prompt = str(body.get("prompt", ""))
        model = str(body.get("model", "finserv-assist-2025-02"))

        if self.path == "/v1/chat/completions":
            # Optional rate-limit fault injection
            remaining_429 = getattr(self.server, "rate_limit_failures", 0)
            if remaining_429 > 0:
                self.server.rate_limit_failures = remaining_429 - 1  # type: ignore[attr-defined]
                self._send_json(
                    429,
                    {"error": "rate_limit_exceeded", "message": "Quota exceeded; retry shortly."},
                    extra_headers={"Retry-After": "0.05"},
                )
                return

            delay_sec = float(body.get("simulate_delay_sec", 0.0))
            if delay_sec > 0:
                time.sleep(delay_sec)

            answer = simulated_regulated_assistant(prompt)
            self._send_json(
                200,
                {
                    "id": "cmpl-local-001",
                    "model": model,
                    "choices": [
                        {
                            "index": 0,
                            "message": {"role": "assistant", "content": answer},
                            "finish_reason": "stop",
                        }
                    ],
                    "usage": {
                        "prompt_tokens": max(1, len(prompt.split())),
                        "completion_tokens": max(1, len(answer.split())),
                        "total_tokens": max(2, len(prompt.split()) + len(answer.split())),
                    },
                },
            )
            return

        if self.path == "/v1/chat/stream":
            answer = simulated_regulated_assistant(prompt)
            words = answer.split(" ")
            self.send_response(200)
            self.send_header("Content-Type", "text/event-stream")
            self.send_header("Cache-Control", "no-cache")
            self.end_headers()
            for idx, word in enumerate(words):
                token = word if idx == 0 else f" {word}"
                event = json.dumps({"index": idx, "delta": token, "model": model})
                self.wfile.write(f"data: {event}\n\n".encode("utf-8"))
                self.wfile.flush()
            self.wfile.write(b"data: [DONE]\n\n")
            self.wfile.flush()
            return

        self._send_json(404, {"error": "unknown_endpoint"})


class MockAIServer:
    """Context manager running a localhost ThreadingHTTPServer on an ephemeral port."""

    def __init__(self, rate_limit_failures: int = 0) -> None:
        self._server = ThreadingHTTPServer(("127.0.0.1", 0), _MockAIHandler)
        self._server.rate_limit_failures = rate_limit_failures  # type: ignore[attr-defined]
        self._thread = threading.Thread(target=self._server.serve_forever, daemon=True)

    @property
    def base_url(self) -> str:
        host, port = self._server.server_address
        return f"http://{host}:{port}"

    def set_rate_limit_failures(self, count: int) -> None:
        self._server.rate_limit_failures = count  # type: ignore[attr-defined]

    def __enter__(self) -> "MockAIServer":
        self._thread.start()
        return self

    def __exit__(self, exc_type: object, exc: object, tb: object) -> None:
        self._server.shutdown()
        self._server.server_close()
        self._thread.join(timeout=2.0)


class AIServiceClient:
    """HTTP client with Retry-After backoff, timeout enforcement, and SSE reassembly."""

    def __init__(self, base_url: str, max_retries: int = 3) -> None:
        self.base_url = base_url.rstrip("/")
        self.max_retries = max_retries

    def chat_completion(
        self,
        prompt: str,
        *,
        model: str = "finserv-assist-2025-02",
        timeout: float = 2.0,
        simulate_delay_sec: float = 0.0,
    ) -> Tuple[Dict[str, object], int]:
        """Call /v1/chat/completions with HTTP 429 Retry-After handling. Returns (payload, attempts)."""
        payload = json.dumps(
            {
                "prompt": prompt,
                "model": model,
                "simulate_delay_sec": simulate_delay_sec,
            }
        ).encode("utf-8")

        attempts = 0
        while True:
            attempts += 1
            req = urllib.request.Request(
                f"{self.base_url}/v1/chat/completions",
                data=payload,
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            try:
                with urllib.request.urlopen(req, timeout=timeout) as resp:
                    return json.loads(resp.read().decode("utf-8")), attempts
            except urllib.error.HTTPError as err:
                if err.code == 429 and attempts <= self.max_retries:
                    retry_after = float(err.headers.get("Retry-After", "0.05"))
                    time.sleep(min(retry_after, 0.25))
                    continue
                raise

    def stream_completion(
        self,
        prompt: str,
        *,
        model: str = "finserv-assist-2025-02",
        timeout: float = 2.0,
    ) -> Tuple[str, List[str]]:
        """Consume /v1/chat/stream SSE events and return (reassembled_text, chunks)."""
        payload = json.dumps({"prompt": prompt, "model": model}).encode("utf-8")
        req = urllib.request.Request(
            f"{self.base_url}/v1/chat/stream",
            data=payload,
            headers={"Content-Type": "application/json", "Accept": "text/event-stream"},
            method="POST",
        )
        chunks: List[str] = []
        done_seen = False
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            for raw_line in resp:
                line = raw_line.decode("utf-8").strip()
                if not line.startswith("data:"):
                    continue
                data = line[len("data:") :].strip()
                if data == "[DONE]":
                    done_seen = True
                    break
                event = json.loads(data)
                chunks.append(str(event["delta"]))

        if not done_seen:
            raise RuntimeError("SSE stream terminated without [DONE] sentinel")
        return "".join(chunks), chunks
