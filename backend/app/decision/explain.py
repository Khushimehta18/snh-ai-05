"""Draft a plain-language explanation of a stored decision with the model (Issue #104).

The model sees only structured decision facts (label, reason, rule outcomes, missing documents), never evidence text.
Its answer is schema-validated and stored apart from the decision with provider, model and prompt version. Nothing in
the decision path reads it, and a failure is stored as an error and leaves the decision as it was.
"""
import logging
import sqlite3
from pathlib import Path
from typing import NamedTuple

from pydantic import BaseModel, Field

from backend.app.audit.anchor import refresh_after_commit
from backend.app.audit.chain import append_event
from backend.app.audit.model_calls import model_call_event
from backend.app.decision.models import DecisionRecord
from backend.app.evidence.repository import _rows, _run
from backend.app.llm.base import LLMError, LLMProvider

log = logging.getLogger(__name__)
TASK = "decision-explanation"
PROMPT_VERSION = "explain-decision-v1"


class ExplanationOut(BaseModel):
    summary: str = Field(min_length=1, max_length=800)


class StoredExplanation(NamedTuple):
    id: int
    decision_id: int
    summary: str | None
    error: str | None
    provider: str
    model: str
    prompt_version: str
    fell_back: bool


def prompt_text(decision: DecisionRecord) -> str:
    """The only input the model gets. Built from decision fields, none of which holds evidence text."""
    lines = [
        f"decision: {decision.label.value}",
        f"reason code: {decision.reason_code}",
        f"reason: {decision.reason}",
        f"rules version: {decision.rules_version}",
        f"missing documents: {', '.join(decision.snapshot.get('missing_documents', [])) or 'none'}",
        "rule results:",
        *[f"- {r.rule_id}: {r.outcome.value}. {r.explanation}" for r in decision.rule_results],
    ]
    return "\n".join(lines)


def explain_decision(
    db: sqlite3.Connection, provider: LLMProvider, decision: DecisionRecord, anchor_path: Path | None = None
) -> StoredExplanation:
    try:
        result = provider.extract(TASK, PROMPT_VERSION, prompt_text(decision), ExplanationOut)
    except LLMError as exc:
        log.warning("explanation failed for decision %d: %s: %s", decision.id, type(exc).__name__, exc)
        stored = _store(db, decision, None, f"{type(exc).__name__}: {exc}", provider.name, "unknown", False)
    else:
        meta = result.meta
        stored = _store(db, decision, result.output.summary, None, meta.provider, meta.model, meta.fell_back)
    refresh_after_commit(db, anchor_path)
    return stored


def _store(
    db: sqlite3.Connection, decision: DecisionRecord, summary: str | None, error: str | None,
    provider: str, model: str, fell_back: bool,
) -> StoredExplanation:
    decision_id = decision.id
    error_type = error.split(":", 1)[0] if error else None  # the exception class name only, never its text

    def work() -> int:
        cur = db.execute(
            "INSERT INTO decision_explanation(decision_id, summary, error, provider, model, prompt_version, fell_back) "
            "VALUES (?, ?, ?, ?, ?, ?, ?)",
            (decision_id, summary, error, provider, model, PROMPT_VERSION, int(fell_back)),
        )
        assert cur.lastrowid is not None
        append_event(db, model_call_event(
            TASK, provider, model, PROMPT_VERSION, fell_back, error_type, decision.application_id,
            decision_id=decision_id,
        ))
        return cur.lastrowid

    new_id = _run(db, work)
    return next(e for e in list_explanations(db, decision_id) if e.id == new_id)


def list_explanations(db: sqlite3.Connection, decision_id: int) -> list[StoredExplanation]:
    rows = _rows(db, "SELECT * FROM decision_explanation WHERE decision_id = ? ORDER BY id", (decision_id,))
    return [
        StoredExplanation(
            r["id"], r["decision_id"], r["summary"], r["error"], r["provider"], r["model"], r["prompt_version"],
            bool(r["fell_back"]),
        )
        for r in rows
    ]
