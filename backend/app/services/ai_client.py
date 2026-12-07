"""Thin wrapper around the Anthropic SDK. The API key only ever lives on the server.

If no ANTHROPIC_API_KEY is configured, `LLMClient.live` is False and callers use the
deterministic demo responses in `demo_ai.py`. Failures of a *configured* live client raise
`AIServiceError`; the AI service then either serves a clearly labeled demo fallback or
surfaces the error, depending on AI_FALLBACK_TO_DEMO. Nothing here logs prompts or answers.
"""

import logging
import time
from dataclasses import dataclass

import anthropic

from app.core.config import Settings
from app.services.pii import redact

logger = logging.getLogger(__name__)

# Server-side fallbacks re-run a refused request on another model automatically.
_FALLBACK_BETA = "server-side-fallback-2026-07-01"


class AIServiceError(Exception):
    """The configured LLM provider could not produce an answer."""

    def __init__(self, message: str, status_code: int = 502):
        super().__init__(message)
        self.status_code = status_code


@dataclass
class VerifyResult:
    connected: bool
    model: str
    model_available: bool
    model_display_name: str | None
    latency_ms: int | None
    error: str | None


class LLMClient:
    def __init__(self, settings: Settings):
        self.settings = settings
        self._client: anthropic.Anthropic | None = None
        key = settings.anthropic_key_value
        if key:
            self._client = anthropic.Anthropic(
                api_key=key,
                timeout=anthropic.Timeout(
                    settings.ai_timeout_seconds,
                    connect=settings.ai_connect_timeout_seconds,
                ),
                max_retries=settings.ai_max_retries,
            )

    @property
    def live(self) -> bool:
        return self._client is not None

    @property
    def model(self) -> str | None:
        return self.settings.ai_model if self.live else None

    def complete(self, system: str, prompt: str, max_tokens: int | None = None) -> str:
        if self._client is None:
            raise AIServiceError("AI provider is not configured", status_code=503)
        try:
            response = self._client.beta.messages.create(
                model=self.settings.ai_model,
                max_tokens=max_tokens or self.settings.ai_max_output_tokens,
                system=system,
                messages=[{"role": "user", "content": prompt}],
                output_config={"effort": self.settings.ai_effort},
                betas=[_FALLBACK_BETA],
                fallbacks="default",
            )
        except Exception as exc:  # noqa: BLE001 - mapped to a safe, generic error below
            raise self._map_error(exc) from None

        if response.stop_reason == "refusal":
            logger.warning("AI provider declined a request")
            raise AIServiceError("The AI provider declined to answer this request.", 422)

        text = "".join(block.text for block in response.content if block.type == "text").strip()
        if not text:
            raise AIServiceError("The AI provider returned an empty response.", 502)
        if response.stop_reason == "max_tokens":
            logger.info("AI response reached max_tokens and was truncated")
        return text

    def verify(self) -> VerifyResult:
        """Check connectivity and that the configured model is available to this API key."""
        model = self.settings.ai_model
        if self._client is None:
            return VerifyResult(False, model, False, None, None, "ANTHROPIC_API_KEY is not configured")
        started = time.perf_counter()
        try:
            info = self._client.models.retrieve(model)
        except anthropic.NotFoundError:
            return VerifyResult(True, model, False, None, None, f"Model '{model}' is not available to this API key")
        except Exception as exc:  # noqa: BLE001
            return VerifyResult(False, model, False, None, None, str(self._map_error(exc)))
        # A minimal real generation request proves the Messages API path works end to end.
        try:
            self.complete("Reply with the single word OK.", "Connectivity check.", max_tokens=1024)
        except AIServiceError as exc:
            return VerifyResult(False, model, True, info.display_name, None, str(exc))
        latency = int((time.perf_counter() - started) * 1000)
        return VerifyResult(True, model, True, info.display_name, latency, None)

    @staticmethod
    def _map_error(exc: Exception) -> AIServiceError:
        # Order matters: most specific SDK exception classes first.
        if isinstance(exc, anthropic.APIStatusError):
            err_type, err_msg = _provider_error(exc)
            # Safe diagnostics only: status, error type, sanitized message, request id.
            # Never the API key, headers or request content.
            logger.error(
                "AI provider error: status=%s type=%s request_id=%s message=%s",
                exc.status_code, err_type, exc.request_id, err_msg,
            )
            if err_type == "billing_error" or "credit balance" in err_msg.lower():
                return AIServiceError(
                    "The Anthropic account has insufficient credit. Add credits in the Anthropic Console "
                    "(Plans & Billing), then retry.",
                    503,
                )
        if isinstance(exc, anthropic.APITimeoutError):
            logger.warning("AI provider request timed out")
            return AIServiceError("The AI provider timed out.", 504)
        if isinstance(exc, anthropic.AuthenticationError):
            logger.error("AI provider rejected the configured credentials")
            return AIServiceError("AI provider authentication failed. Check ANTHROPIC_API_KEY.", 503)
        if isinstance(exc, anthropic.PermissionDeniedError):
            logger.error("AI provider denied access for the configured key")
            return AIServiceError("The API key is not permitted to use this model.", 503)
        if isinstance(exc, anthropic.NotFoundError):
            logger.error("AI provider reported the model as not found")
            return AIServiceError("The configured AI model is not available.", 503)
        if isinstance(exc, anthropic.RateLimitError):
            logger.warning("AI provider rate limit reached")
            return AIServiceError("AI provider rate limit reached. Please retry shortly.", 503)
        if isinstance(exc, anthropic.BadRequestError):
            _, err_msg = _provider_error(exc)
            detail = f": {err_msg}" if err_msg else "."
            return AIServiceError(f"The AI provider rejected the request{detail}", 502)
        if isinstance(exc, anthropic.APIStatusError):
            return AIServiceError("The AI provider is temporarily unavailable.", 503)
        if isinstance(exc, anthropic.APIConnectionError):
            logger.error("Could not reach AI provider")
            return AIServiceError("Could not reach the AI provider.", 503)
        logger.exception("Unexpected AI client error: %s", type(exc).__name__)
        return AIServiceError("Unexpected AI provider error.", 502)


_MAX_PROVIDER_MESSAGE = 300


def _provider_error(exc: "anthropic.APIStatusError") -> tuple[str | None, str]:
    """Extract (error type, sanitized message) from an Anthropic error response body.

    Body shape: {"type": "error", "error": {"type": "...", "message": "..."}}. The message is
    redacted (keys, emails, phone numbers...) and truncated before it is logged or returned.
    """
    body = exc.body if isinstance(exc.body, dict) else {}
    error = body.get("error") if isinstance(body.get("error"), dict) else {}
    err_type = error.get("type") if isinstance(error.get("type"), str) else None
    message = error.get("message") if isinstance(error.get("message"), str) else ""
    message = " ".join(redact(message).split())[:_MAX_PROVIDER_MESSAGE]
    return err_type, message
