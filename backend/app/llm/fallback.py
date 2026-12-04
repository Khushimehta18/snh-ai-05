"""Use the primary provider; if it keeps failing transiently, answer from recorded output and say so."""
import logging
from dataclasses import replace

from backend.app.llm.base import LLMProvider, LLMResult, T, TransientLLMError

log = logging.getLogger(__name__)


class FallbackProvider:
    def __init__(self, primary: LLMProvider, fallback: LLMProvider) -> None:
        self._primary, self._fallback, self.name = primary, fallback, primary.name

    def extract(self, task: str, prompt_version: str, text: str, schema: type[T]) -> LLMResult[T]:
        try:
            return self._primary.extract(task, prompt_version, text, schema)
        except TransientLLMError as exc:
            log.warning("primary provider unavailable, using recorded output: %s", exc)
            result = self._fallback.extract(task, prompt_version, text, schema)
            return LLMResult(result.output, replace(result.meta, fell_back=True, primary_error=str(exc)))
