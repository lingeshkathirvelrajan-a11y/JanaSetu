"""Reusable external LLM provider adapter for JanaSetu AI modules.

Uses the already-installed `httpx` library to call the official Google Gemini
Interactions REST API (`POST /v1beta/interactions`) verified against Google's
upstream OpenAPI specification (`gemini-interactions-openapi-v1beta`).

Security Guarantees:
- API key is transmitted ONLY in the `x-goog-api-key` HTTP header (never in URLs).
- `store` is explicitly set to `false` so prompts/responses are not stored remotely.
- Strict HTTPS endpoint enforcement and bounded request timeouts.
- API keys, raw provider error bodies, and internal stack traces are never exposed
  in exceptions or log output.
"""

from __future__ import annotations

import base64
import json
import logging
from dataclasses import dataclass
from typing import Any, Optional

import httpx

from app.core.config import Settings, get_settings

logger = logging.getLogger("janasetu.ai.provider")

SUPPORTED_PROVIDERS = frozenset({"gemini"})
ALLOWED_IMAGE_MIME_TYPES = frozenset({"image/jpeg", "image/png", "image/webp"})
ALLOWED_IMAGE_RESOLUTIONS = frozenset({"low", "medium", "high", "ultra_high"})
MAX_INLINE_REQUEST_BYTES = 18 * 1024 * 1024  # Safely under Gemini's 20 MB inline limit


class LLMProviderError(Exception):
    """Safe, structured error raised when an LLM call cannot produce a valid response."""

    def __init__(
        self,
        code: str,
        message: str,
        *,
        status_code: int = 503,
        retryable: bool = False,
    ) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.status_code = status_code
        self.retryable = retryable


@dataclass(frozen=True)
class LLMGenerationResult:
    """Validated text result returned by the configured LLM provider."""

    text: str
    model: str
    provider: str
    interaction_id: Optional[str] = None


@dataclass(frozen=True)
class LLMJsonResult:
    """Validated structured JSON object result returned by the LLM provider."""

    data: dict[str, Any]
    model: str
    provider: str
    interaction_id: Optional[str] = None


def _scrub_secret(text: str, secret: str) -> str:
    """Ensure a secret value can never appear inside logs or error messages."""
    if not text:
        return ""
    if secret and secret in text:
        return text.replace(secret, "[REDACTED]")
    return text


def extract_interaction_text(payload: Any) -> str:
    """Extract assistant text from a Gemini Interactions REST API response.

    Supports the current `steps` schema (`type == "model_output"` containing
    `content` entries with `type == "text"`). Rejects non-dict payloads, failed
    interaction states, and empty outputs.
    """
    if not isinstance(payload, dict):
        raise LLMProviderError(
            code="AI_INVALID_RESPONSE",
            message="AI provider returned an unexpected response structure.",
            status_code=502,
        )

    status = str(payload.get("status") or "").strip().lower()
    if status in {"failed", "cancelled", "incomplete"}:
        raise LLMProviderError(
            code="AI_INVALID_RESPONSE",
            message="AI provider did not complete the response successfully.",
            status_code=502,
            retryable=(status == "failed"),
        )

    steps = payload.get("steps")
    if not isinstance(steps, list) or not steps:
        raise LLMProviderError(
            code="AI_INVALID_RESPONSE",
            message="AI provider response did not include valid output steps.",
            status_code=502,
        )

    text_chunks: list[str] = []
    for step in steps:
        if not isinstance(step, dict):
            continue
        if step.get("type") != "model_output":
            continue
        content = step.get("content")
        if not isinstance(content, list):
            continue
        for item in content:
            if not isinstance(item, dict):
                continue
            if item.get("type") == "text":
                chunk = item.get("text")
                if isinstance(chunk, str) and chunk.strip():
                    text_chunks.append(chunk)

    combined = "\n".join(text_chunks).strip()
    if not combined:
        raise LLMProviderError(
            code="AI_INVALID_RESPONSE",
            message="AI provider returned an empty text response.",
            status_code=502,
        )
    return combined


def _validate_provider_config(settings: Settings, model_override: Optional[str]) -> tuple[str, str, str, str]:
    """Return `(provider, endpoint_url, model, api_key)` or raise a safe `LLMProviderError`."""
    if not settings.ai_enabled:
        raise LLMProviderError(
            code="AI_DISABLED",
            message="AI features are currently disabled in this environment.",
            status_code=503,
        )

    provider = settings.ai_provider.strip().lower()
    if provider not in SUPPORTED_PROVIDERS:
        raise LLMProviderError(
            code="UNSUPPORTED_AI_PROVIDER",
            message="Configured AI provider is not supported.",
            status_code=503,
        )

    api_key = settings.gemini_api_key.strip()
    if not api_key:
        raise LLMProviderError(
            code="AI_NOT_CONFIGURED",
            message="AI provider API key is not configured on the backend.",
            status_code=503,
        )

    base_url = settings.normalized_gemini_api_base_url
    if not base_url.startswith("https://"):
        raise LLMProviderError(
            code="AI_INSECURE_ENDPOINT",
            message="AI provider endpoint must use HTTPS.",
            status_code=503,
        )

    model = (model_override or settings.ai_model).strip()
    if not model:
        raise LLMProviderError(
            code="AI_NOT_CONFIGURED",
            message="AI model identifier is not configured.",
            status_code=503,
        )

    return provider, f"{base_url}/interactions", model, api_key


def _post_interaction(
    *,
    interaction_input: str | list[dict[str, Any]],
    system_instruction: Optional[str],
    max_output_tokens: Optional[int],
    model: Optional[str],
    response_format: Optional[dict[str, Any]],
    timeout_seconds: Optional[float],
    settings: Optional[Settings],
    client: Optional[httpx.Client],
) -> LLMGenerationResult:
    """Shared HTTPS caller for Gemini Interactions API v1beta (text & multimodal)."""
    cfg = settings or get_settings()
    provider, endpoint_url, active_model, api_key = _validate_provider_config(cfg, model)

    token_limit = int(max_output_tokens if max_output_tokens is not None else cfg.ai_max_output_tokens)
    token_limit = max(32, min(token_limit, 4096))
    req_timeout = float(timeout_seconds if timeout_seconds is not None else cfg.ai_request_timeout_seconds)
    req_timeout = max(1.0, min(req_timeout, 60.0))

    body: dict[str, Any] = {
        "model": active_model,
        "input": interaction_input,
        "store": False,
        "generation_config": {
            "max_output_tokens": token_limit,
        },
    }
    if system_instruction and system_instruction.strip():
        body["system_instruction"] = system_instruction.strip()
    if response_format is not None:
        body["response_format"] = response_format

    headers = {
        "Content-Type": "application/json",
        "x-goog-api-key": api_key,
    }

    owns_client = client is None
    http_client = client or httpx.Client(timeout=req_timeout)
    try:
        response = http_client.post(
            endpoint_url,
            headers=headers,
            json=body,
            timeout=req_timeout,
        )
    except httpx.TimeoutException as exc:
        logger.warning("Gemini API request timed out after %.1fs (model=%s)", req_timeout, active_model)
        raise LLMProviderError(
            code="AI_TIMEOUT",
            message="AI provider request timed out.",
            status_code=504,
            retryable=True,
        ) from exc
    except httpx.HTTPError as exc:
        safe_type = _scrub_secret(type(exc).__name__, api_key)
        logger.warning("Gemini API connection failed: %s (model=%s)", safe_type, active_model)
        raise LLMProviderError(
            code="AI_CONNECTION_ERROR",
            message="Unable to reach the AI provider.",
            status_code=503,
            retryable=True,
        ) from exc
    finally:
        if owns_client:
            http_client.close()

    if response.status_code == 429:
        logger.warning("Gemini API rate limit reached (HTTP 429, model=%s)", active_model)
        raise LLMProviderError(
            code="AI_RATE_LIMITED",
            message="AI provider rate limit reached. Please try again shortly.",
            status_code=429,
            retryable=True,
        )
    if response.status_code in {401, 403}:
        logger.warning("Gemini API authentication/authorization error (HTTP %s)", response.status_code)
        raise LLMProviderError(
            code="AI_AUTH_ERROR",
            message="AI provider credentials were rejected.",
            status_code=503,
            retryable=False,
        )
    if response.status_code >= 500:
        logger.warning("Gemini API server error (HTTP %s, model=%s)", response.status_code, active_model)
        raise LLMProviderError(
            code="AI_PROVIDER_ERROR",
            message="AI provider is temporarily unavailable.",
            status_code=503,
            retryable=True,
        )
    if response.status_code >= 400:
        logger.warning("Gemini API client error (HTTP %s, model=%s)", response.status_code, active_model)
        raise LLMProviderError(
            code="AI_PROVIDER_ERROR",
            message="AI provider rejected the request.",
            status_code=502,
            retryable=False,
        )

    try:
        payload = response.json()
    except ValueError as exc:
        logger.warning("Gemini API returned non-JSON body (model=%s)", active_model)
        raise LLMProviderError(
            code="AI_INVALID_RESPONSE",
            message="AI provider returned an unreadable response.",
            status_code=502,
        ) from exc

    text = extract_interaction_text(payload)
    interaction_id = payload.get("id")
    return LLMGenerationResult(
        text=_scrub_secret(text, api_key),
        model=str(payload.get("model") or active_model),
        provider=provider,
        interaction_id=str(interaction_id) if isinstance(interaction_id, str) else None,
    )


def generate_text(
    *,
    prompt: str,
    system_instruction: Optional[str] = None,
    max_output_tokens: Optional[int] = None,
    model: Optional[str] = None,
    response_format: Optional[dict[str, Any]] = None,
    timeout_seconds: Optional[float] = None,
    settings: Optional[Settings] = None,
    client: Optional[httpx.Client] = None,
) -> LLMGenerationResult:
    """Send a validated text-generation request to the configured Gemini REST API.

    Designed for reuse across Module 15 (Smart Civic Assistant), Module 16
    (AI Complaint Analyzer with optional `response_format`), and Module 18
    (AI Civic Prediction narrative summaries).
    """
    cleaned_prompt = prompt.strip()
    if not cleaned_prompt:
        raise LLMProviderError(
            code="AI_EMPTY_PROMPT",
            message="Cannot send an empty prompt to the AI provider.",
            status_code=400,
        )

    return _post_interaction(
        interaction_input=cleaned_prompt,
        system_instruction=system_instruction,
        max_output_tokens=max_output_tokens,
        model=model,
        response_format=response_format,
        timeout_seconds=timeout_seconds,
        settings=settings,
        client=client,
    )


def generate_json_with_image(
    *,
    prompt: str,
    image_bytes: bytes,
    image_mime_type: str,
    json_schema: dict[str, Any],
    language: str = "en",
    system_instruction: Optional[str] = None,
    max_output_tokens: Optional[int] = None,
    model: Optional[str] = None,
    image_resolution: Optional[str] = None,
    timeout_seconds: Optional[float] = None,
    settings: Optional[Settings] = None,
    client: Optional[httpx.Client] = None,
) -> LLMJsonResult:
    """Request structured JSON from one sanitized image via Gemini Interactions API v1beta.

    Uses the documented `ImageContent` input block contract (`type: "image"`,
    base64 `data`, validated `mime_type`) combined with `TextResponseFormat`.
    Never logs raw image bytes, base64 payloads, prompts, or secrets.
    """
    cleaned_prompt = prompt.strip()
    if not cleaned_prompt:
        raise LLMProviderError(
            code="AI_EMPTY_PROMPT",
            message="Cannot send an empty prompt to the AI provider.",
            status_code=400,
        )

    if language not in {"en", "ta"}:
        raise LLMProviderError(
            code="AI_INVALID_LANGUAGE",
            message="Unsupported language for visual analysis. Allowed: en, ta.",
            status_code=400,
        )

    normalized_mime = (image_mime_type or "").split(";", 1)[0].strip().lower()
    if normalized_mime not in ALLOWED_IMAGE_MIME_TYPES:
        raise LLMProviderError(
            code="AI_INVALID_IMAGE_MIME",
            message="Unsupported image MIME type for AI analysis. Allowed: JPEG, PNG, WebP.",
            status_code=400,
        )

    if not image_bytes:
        raise LLMProviderError(
            code="AI_EMPTY_IMAGE",
            message="Cannot send an empty image to the AI provider.",
            status_code=400,
        )

    encoded_image = base64.b64encode(image_bytes).decode("ascii")
    estimated_payload_bytes = len(encoded_image) + len(cleaned_prompt.encode("utf-8")) + len(
        (system_instruction or "").encode("utf-8")
    )
    if estimated_payload_bytes > MAX_INLINE_REQUEST_BYTES:
        raise LLMProviderError(
            code="AI_PAYLOAD_TOO_LARGE",
            message="Sanitized image payload exceeds the inline AI request limit.",
            status_code=413,
        )

    image_block: dict[str, Any] = {
        "type": "image",
        "data": encoded_image,
        "mime_type": normalized_mime,
    }
    if image_resolution is not None:
        if image_resolution not in ALLOWED_IMAGE_RESOLUTIONS:
            raise LLMProviderError(
                code="AI_INVALID_IMAGE_RESOLUTION",
                message="Unsupported media resolution requested for visual analysis.",
                status_code=400,
            )
        image_block["resolution"] = image_resolution

    interaction_input: list[dict[str, Any]] = [
        {"type": "text", "text": cleaned_prompt},
        image_block,
    ]
    response_format: dict[str, Any] = {
        "type": "text",
        "mime_type": "application/json",
        "schema": json_schema,
    }

    raw_result = _post_interaction(
        interaction_input=interaction_input,
        system_instruction=system_instruction,
        max_output_tokens=max_output_tokens,
        model=model,
        response_format=response_format,
        timeout_seconds=timeout_seconds,
        settings=settings,
        client=client,
    )

    try:
        parsed = json.loads(raw_result.text)
    except ValueError as exc:
        logger.warning("Gemini multimodal output was not valid JSON (model=%s)", raw_result.model)
        raise LLMProviderError(
            code="AI_INVALID_RESPONSE",
            message="AI provider returned malformed structured JSON output.",
            status_code=502,
        ) from exc

    if not isinstance(parsed, dict):
        raise LLMProviderError(
            code="AI_INVALID_RESPONSE",
            message="AI provider structured output must be a JSON object.",
            status_code=502,
        )

    return LLMJsonResult(
        data=parsed,
        model=raw_result.model,
        provider=raw_result.provider,
        interaction_id=raw_result.interaction_id,
    )


def generate_json(
    *,
    prompt: str,
    json_schema: dict[str, Any],
    system_instruction: Optional[str] = None,
    max_output_tokens: Optional[int] = None,
    model: Optional[str] = None,
    timeout_seconds: Optional[float] = None,
    settings: Optional[Settings] = None,
    client: Optional[httpx.Client] = None,
) -> LLMJsonResult:
    """Request a schema-constrained JSON object via Gemini Interactions API v1beta.

    Per `gemini-api-guides/interactions-breaking-changes-may-2026.md` and
    `TextResponseFormat`, `response_mime_type` is removed; structured output is
    specified inside `response_format` with `type="text"`,
    `mime_type="application/json"`, and `schema=<JSON Schema>`.
    """
    response_format: dict[str, Any] = {
        "type": "text",
        "mime_type": "application/json",
        "schema": json_schema,
    }
    raw_result = generate_text(
        prompt=prompt,
        system_instruction=system_instruction,
        max_output_tokens=max_output_tokens,
        model=model,
        response_format=response_format,
        timeout_seconds=timeout_seconds,
        settings=settings,
        client=client,
    )

    try:
        parsed = json.loads(raw_result.text)
    except ValueError as exc:
        logger.warning("Gemini structured output was not valid JSON (model=%s)", raw_result.model)
        raise LLMProviderError(
            code="AI_INVALID_RESPONSE",
            message="AI provider returned malformed structured JSON output.",
            status_code=502,
        ) from exc

    if not isinstance(parsed, dict):
        raise LLMProviderError(
            code="AI_INVALID_RESPONSE",
            message="AI provider structured output must be a JSON object.",
            status_code=502,
        )

    return LLMJsonResult(
        data=parsed,
        model=raw_result.model,
        provider=raw_result.provider,
        interaction_id=raw_result.interaction_id,
    )
