"""Minimal Anthropic Messages API client with local .env key loading."""

from __future__ import annotations

import json
import os
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parents[1]
API_URL = "https://api.anthropic.com/v1/messages"
API_VERSION = "2026-10-21"
DEFAULT_MODEL = "claude-haiku-5-5"


def _local_env_values() -> dict[str, str]:
    env_file = ROOT / ".env"
    values: dict[str, str] = {}
    if not env_file.is_file():
        return values
    for raw_line in env_file.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        name, value = line.split("=", 1)
        values[name.strip()] = value.strip().strip("\"'")
    return values


def load_api_key() -> str:
    """Read the key from process environment first, then the ignored repo .env."""
    key = os.environ.get("ANTHROPIC_API_KEY", "").strip()
    if key:
        return key
    values = _local_env_values()
    if not values:
        raise RuntimeError("Thiếu ANTHROPIC_API_KEY. Hãy tạo .env cục bộ từ .env.example; đừng gửi key qua chat.")
    value = values.get("ANTHROPIC_API_KEY", "")
    if value and value != "your_anthropic_api_key_here":
        return value
    raise RuntimeError(".env chưa có giá trị ANTHROPIC_API_KEY hợp lệ.")


def get_model_id() -> str:
    """Read optional model override from process environment or local .env."""
    return (os.environ.get("ANTHROPIC_MODEL") or _local_env_values().get("ANTHROPIC_MODEL") or DEFAULT_MODEL).strip()


class AnthropicAPIError(RuntimeError):
    def __init__(self, status: int, message: str):
        super().__init__(f"Anthropic API HTTP {status}: {message}")
        self.status = status


def create_message(
    *, model: str, system: str, prompt: str, max_tokens: int = 1024,
    timeout: int = 60, retries: int = 3,
) -> tuple[str, dict[str, int], str | None]:
    """Call the official Messages endpoint; never log or return the API key."""
    api_key = load_api_key()
    payload = {
        "model": model,
        "max_tokens": max_tokens,
        "output_config": {
            "effort": "low",
            "format": {
                "type": "json_schema",
                "schema": {
                    "type": "object",
                    "properties": {"slot_id": {"type": "string"}},
                    "required": ["slot_id"],
                    "additionalProperties": False,
                },
            },
        },
        "system": system,
        "messages": [{"role": "user", "content": prompt}],
    }
    request = urllib.request.Request(
        API_URL,
        data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
        headers={
            "content-type": "application/json",
            "x-api-key": api_key,
            "anthropic-version": API_VERSION,
        },
        method="POST",
    )
    retryable = {429, 500, 502, 503, 529}
    for attempt in range(retries + 1):
        try:
            with urllib.request.urlopen(request, timeout=timeout) as response:
                body = json.loads(response.read().decode("utf-8"))
                request_id = response.headers.get("request-id") or response.headers.get("x-request-id")
            text_blocks = [block.get("text", "") for block in body.get("content", []) if block.get("type") == "text"]
            if not text_blocks:
                block_types = ",".join(str(block.get("type", "unknown")) for block in body.get("content", [])) or "none"
                usage = body.get("usage", {})
                raise RuntimeError(
                    "Anthropic API không trả block text "
                    f"(content_types={block_types}, stop_reason={body.get('stop_reason')}, "
                    f"input_tokens={usage.get('input_tokens', 0)}, output_tokens={usage.get('output_tokens', 0)})."
                )
            raw_usage = body.get("usage", {})
            usage = {
                "input_tokens": int(raw_usage.get("input_tokens", 0)),
                "output_tokens": int(raw_usage.get("output_tokens", 0)),
            }
            return "".join(text_blocks), usage, request_id
        except urllib.error.HTTPError as exc:
            detail = ""
            try:
                error_body = json.loads(exc.read().decode("utf-8"))
                detail = str(error_body.get("error", {}).get("message", ""))[:400]
            except (UnicodeDecodeError, json.JSONDecodeError):
                detail = ""
            if exc.code in retryable and attempt < retries:
                time.sleep(min(2 ** attempt, 8))
                continue
            raise AnthropicAPIError(exc.code, detail or "Request rejected") from None
        except (urllib.error.URLError, TimeoutError) as exc:
            if attempt < retries:
                time.sleep(min(2 ** attempt, 8))
                continue
            raise RuntimeError(f"Không kết nối được Anthropic API: {type(exc).__name__}") from None
    raise RuntimeError("Anthropic request failed after retries")
