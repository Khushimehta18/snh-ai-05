"""Build the provider from settings. Invalid output is never retried or hidden: it raises."""
from pathlib import Path

from backend.app.config import Settings
from backend.app.llm.base import LLMProvider
from backend.app.llm.fallback import FallbackProvider
from backend.app.llm.gemini import GeminiProvider
from backend.app.llm.recorded import RecordedProvider

DEFAULT_FIXTURES = Path("backend/tests/fixtures/recorded_extractions.json")


def build_provider(settings: Settings, fixtures: str | Path = DEFAULT_FIXTURES) -> LLMProvider:
    recorded = RecordedProvider.from_file(fixtures)
    if settings.llm_provider == "recorded":
        return recorded
    key = settings.gemini_api_key.get_secret_value() if settings.gemini_api_key else ""
    primary = GeminiProvider(key, settings.llm_model, settings.llm_timeout_seconds)
    return FallbackProvider(primary, recorded)
