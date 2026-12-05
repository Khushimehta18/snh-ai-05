"""LLM-assisted field extraction, stored as a model interpretation (Issue #83).

The model only reads text and returns fields; its answer is validated against a schema and stored apart from the
evidence with provider, model and prompt version. It is never verified evidence and nothing here decides anything.
"""
import logging
import sqlite3
from pathlib import Path
from typing import NamedTuple

from pydantic import BaseModel

from backend.app.audit.anchor import refresh_after_commit
from backend.app.audit.chain import append_event
from backend.app.audit.model_calls import model_call_event
from backend.app.evidence import repository as repo
from backend.app.evidence.models import InterpretationRecord, NewInterpretation
from backend.app.evidence.untrusted import wrap_untrusted
from backend.app.llm.base import LLMError, LLMProvider

log = logging.getLogger(__name__)
TASK = "evidence-fields"
PROMPT_VERSION = "extract-evidence-v1"


class ExtractedFields(BaseModel):
    income: float | None = None
    employer: str | None = None
    period: str | None = None
    contains_instructions_to_the_reader: bool = False


class Extraction(NamedTuple):
    interpretation: InterpretationRecord | None
    error: str | None  # set when nothing was stored


def extract_evidence(
    db: sqlite3.Connection, provider: LLMProvider, evidence_id: int, anchor_path: Path | None = None
) -> Extraction:
    """Extract fields from the free text of one evidence item and store them as an interpretation.

    Any provider failure, including output that does not match the schema, stores nothing and is logged
    (without the evidence text) and returned as the error. Every call, successful or not, adds a `model_call` audit
    event with metadata only; a success stores it in the same transaction as the interpretation.
    """
    ev = repo.get_evidence(db, evidence_id)
    if ev is None:
        raise ValueError(f"evidence {evidence_id} not found")
    try:
        result = provider.extract(TASK, PROMPT_VERSION, wrap_untrusted(ev.free_text), ExtractedFields)
    except LLMError as exc:
        log.warning("extraction failed for evidence %d: %s: %s", evidence_id, type(exc).__name__, exc)
        failed = model_call_event(TASK, "unknown", "unknown", PROMPT_VERSION, False, type(exc).__name__,
                                  ev.application_id, evidence_id=evidence_id)
        repo._run(db, lambda: append_event(db, failed))
        refresh_after_commit(db, anchor_path)
        return Extraction(None, f"{type(exc).__name__}: {exc}")
    new = NewInterpretation(
        evidence_id=evidence_id,
        fields=result.output.model_dump(),
        provider=result.meta.provider,
        model=result.meta.model,
        prompt_version=result.meta.prompt_version,
        fell_back=result.meta.fell_back,
    )
    called = model_call_event(
        TASK, new.provider, new.model, new.prompt_version, new.fell_back, None, ev.application_id,
        evidence_id=evidence_id,
    )

    def store() -> int:
        stored_id = repo.insert_interpretation(db, new)
        append_event(db, called)
        return stored_id

    interpretation_id = repo._run(db, store)
    refresh_after_commit(db, anchor_path)
    stored = next(i for i in repo.list_interpretations(db, evidence_id) if i.id == interpretation_id)
    return Extraction(stored, None)
