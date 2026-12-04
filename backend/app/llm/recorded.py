"""Recorded provider: returns stored outputs, needs no key and no network (NFR1)."""
import json
from pathlib import Path
from typing import Any

from pydantic import ValidationError

from backend.app.llm.base import InvalidOutputError, LLMError, LLMResult, ProviderMeta, T, fixture_key


class RecordedProvider:
    name = "recorded"

    def __init__(self, fixtures: dict[str, dict[str, Any]]) -> None:
        self._fixtures = fixtures

    @classmethod
    def from_file(cls, path: str | Path) -> "RecordedProvider":
        try:
            return cls(json.loads(Path(path).read_text()))
        except (OSError, json.JSONDecodeError) as exc:
            raise LLMError(f"cannot load recorded fixtures from {path}: {exc}") from exc

    def extract(self, task: str, prompt_version: str, text: str, schema: type[T]) -> LLMResult[T]:
        rec = self._fixtures.get(fixture_key(task, prompt_version, text))
        if rec is None:
            raise LLMError("no recorded response for this input")
        try:
            out = schema.model_validate(rec["output"])
        except ValidationError as exc:
            raise InvalidOutputError(f"recorded output does not match schema: {exc.error_count()} errors") from exc
        return LLMResult(out, ProviderMeta("recorded", rec.get("model", "recorded"), prompt_version))
