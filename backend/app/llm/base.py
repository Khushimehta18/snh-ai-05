"""Provider-agnostic LLM interface (decision D7). The model only extracts fields from text
and drafts explanations; it never decides. Output is always validated against a schema."""
import hashlib
from dataclasses import dataclass, field
from typing import Generic, Protocol, TypeVar

from pydantic import BaseModel

T = TypeVar("T", bound=BaseModel)


class LLMError(Exception):
    """The provider could not return a usable answer."""


class TransientLLMError(LLMError):
    """Timeout, rate limit or server error that survived the retries."""


class InvalidOutputError(LLMError):
    """The model answered but not in the required schema."""


@dataclass(frozen=True)
class ProviderMeta:
    """Recorded in the audit trail with every call."""

    provider: str
    model: str
    prompt_version: str
    fell_back: bool = False
    primary_error: str | None = None


@dataclass(frozen=True)
class LLMResult(Generic[T]):
    output: T
    meta: ProviderMeta = field(compare=False)


class LLMProvider(Protocol):
    name: str

    def extract(self, task: str, prompt_version: str, text: str, schema: type[T]) -> LLMResult[T]: ...


def fixture_key(task: str, prompt_version: str, text: str) -> str:
    return hashlib.sha256(f"{task}|{prompt_version}|{text}".encode()).hexdigest()
