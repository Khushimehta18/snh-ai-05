"""Gemini provider. Free tier returned 503 and 504 errors in spike 6, so every call has a
timeout and a bounded retry with backoff. The key comes from settings, never from code."""
import logging
import time
from collections.abc import Callable
from typing import Any

from pydantic import ValidationError

from backend.app.llm.base import InvalidOutputError, LLMError, LLMResult, ProviderMeta, T, TransientLLMError
from backend.app.llm.prompts import get_prompt

log = logging.getLogger(__name__)
RETRY_CODES = {429, 500, 502, 503, 504}


def _is_transient(exc: Exception) -> bool:
    if getattr(exc, "code", None) in RETRY_CODES:
        return True
    return type(exc).__name__ in {"TimeoutException", "ReadTimeout", "ConnectTimeout", "TimeoutError"}


class GeminiProvider:
    name = "gemini"

    def __init__(self, api_key: str, model: str, timeout_seconds: float = 30.0, max_attempts: int = 3,
                 client: Any = None, sleep: Callable[[float], None] = time.sleep) -> None:
        if client is None:
            if not api_key:
                raise LLMError("GEMINI_API_KEY is not set")
            from google import genai  # imported here so tests and the recorded provider need no SDK call

            client = genai.Client(api_key=api_key, http_options={"timeout": int(timeout_seconds * 1000)})
        self._client, self._model, self._max, self._sleep = client, model, max_attempts, sleep

    def extract(self, task: str, prompt_version: str, text: str, schema: type[T]) -> LLMResult[T]:
        prompt = get_prompt(prompt_version) + text
        last: Exception | None = None
        for attempt in range(1, self._max + 1):
            try:
                response = self._client.models.generate_content(
                    model=self._model, contents=prompt,
                    config={"response_mime_type": "application/json", "response_schema": schema, "temperature": 0},
                )
                break
            except Exception as exc:  # noqa: BLE001 - classified below
                if not _is_transient(exc):
                    raise LLMError(f"gemini call failed: {type(exc).__name__}") from exc
                last = exc
                log.warning("gemini transient error on attempt %d of %d: %s", attempt, self._max, type(exc).__name__)
                if attempt < self._max:
                    self._sleep(2 ** (attempt - 1))
        else:
            raise TransientLLMError(f"gemini failed after {self._max} attempts: {type(last).__name__}") from last
        try:
            out = schema.model_validate_json(response.text)
        except (ValidationError, ValueError, TypeError) as exc:
            raise InvalidOutputError("gemini output did not match the schema") from exc
        return LLMResult(out, ProviderMeta("gemini", self._model, prompt_version))
