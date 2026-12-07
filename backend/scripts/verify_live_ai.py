"""Check live Anthropic connectivity using the settings in backend/.env.

Run from the backend/ directory:   python -m scripts.verify_live_ai

It confirms the configured model exists for this key (Models API) and that a real
Messages request succeeds. It never prints the API key. Exit code 0 means live AI works.
"""

import sys

from app.core.config import get_settings
from app.services.ai_client import LLMClient


def main() -> int:
    settings = get_settings()
    if not settings.ai_live:
        print("ANTHROPIC_API_KEY is not set in backend/.env - the AI features will run in demo mode.")
        return 1
    result = LLMClient(settings).verify()
    print(f"model:            {result.model}")
    print(f"model available:  {result.model_available} ({result.model_display_name or '-'})")
    print(f"live request:     {'OK' if result.connected else 'FAILED'}" + (f" in {result.latency_ms} ms" if result.latency_ms else ""))
    if result.error:
        print(f"error:            {result.error}")
    return 0 if result.connected else 1


if __name__ == "__main__":
    sys.exit(main())
