"""Thin wrapper around the Anthropic SDK. The API key only ever lives on the server.

If no ANTHROPIC_API_KEY is configured, `LLMClient.live` is False and callers use the
deterministic demo responses in `demo_ai.py` instead. Failures of a *configured* live
client are surfaced as errors (HTTP 502/503), never disguised as successful answers.
"""

import logging

import anthropic

from app.core.config import Settings

logger = logging.getLogger(__name__)


class AIServiceError(Exception):
    """The configured LLM provider could not produce an answer."""

    def __init__(self, message: str, status_code: int = 502):
        super().__init__(message)
        self.status_code = status_code


class LLMClient:
    def __init__(self, settings: Settings):
        self.settings = settings
        self._client: anthropic.Anthropic | None = None
        if settings.ai_live:
            self._client = anthropic.Anthropic(
                api_key=settings.anthropic_api_key, timeout=settings.ai_timeout_seconds, max_retries=2
            )

    @property
    def live(self) -> bool:
        return self._client is not None

    @property
    def model(self) -> str | None:
        return self.settings.ai_model if self.live else None

    def complete(self, system: str, prompt: str, max_tokens: int = 4000) -> str:
        if self._client is None:
            raise AIServiceError("AI provider is not configured", status_code=503)
        try:
            # Server-side fallbacks re-run a refused request on another model automatically.
            response = self._client.beta.messages.create(
                model=self.settings.ai_model,
                max_tokens=max_tokens,
                system=system,
                messages=[{"role": "user", "content": prompt}],
                output_config={"effort": self.settings.ai_effort},
                betas=["server-side-fallback-2026-07-01"],
                fallbacks="default",
            )
        except anthropic.AuthenticationError:
            logger.error("AI provider rejected the configured credentials")
            raise AIServiceError("AI provider authentication failed. Check ANTHROPIC_API_KEY.", 503) from None
        except anthropic.RateLimitError:
            logger.warning("AI provider rate limit reached")
            raise AIServiceError("AI provider rate limit reached. Please retry shortly.", 503) from None
        except anthropic.APIStatusError as exc:
            logger.error("AI provider returned status %s", exc.status_code)
            raise AIServiceError("AI provider returned an error. Please retry.", 502) from None
        except anthropic.APIConnectionError:
            logger.error("Could not reach AI provider")
            raise AIServiceError("Could not reach the AI provider.", 502) from None

        if response.stop_reason == "refusal":
            raise AIServiceError("The AI provider declined to answer this request.", 422)

        text = "".join(block.text for block in response.content if block.type == "text").strip()
        if not text:
            raise AIServiceError("The AI provider returned an empty response.", 502)
        return text
