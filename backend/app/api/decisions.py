"""Run and read decisions (Issue #103). Order of use: submit, verify, decide; unverified evidence counts as missing."""
import sqlite3
from datetime import UTC, date, datetime

from fastapi import APIRouter, Request
from pydantic import BaseModel, ConfigDict

from backend.app.db.connection import DatabaseError, session
from backend.app.decision import repository as decisions
from backend.app.decision.inputs import assemble
from backend.app.decision.models import DecisionRecord
from backend.app.decision.pipeline import decide
from backend.app.errors import AppError
from backend.app.evidence import repository as repo
from backend.app.policy.config import PolicyConfig

router = APIRouter(prefix="/applications", tags=["decisions"])


class DecisionIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    as_of: date | None = None  # the date the decision is made for; defaults to today (UTC)


def _db_path(request: Request) -> str:
    path: str = request.app.state.settings.database_path
    return path


def _require_application(db: sqlite3.Connection, application_id: int) -> None:
    if repo.get_application(db, application_id) is None:
        raise AppError("not_found", f"application {application_id} not found", 404)


@router.post("/{application_id}/decision", status_code=201)
def make_decision(application_id: int, request: Request, body: DecisionIn | None = None) -> DecisionRecord:
    as_of = (body.as_of if body else None) or datetime.now(UTC).date()
    config: PolicyConfig = request.app.state.policy
    try:
        with session(_db_path(request)) as db:
            _require_application(db, application_id)
            new = decide(assemble(db, application_id, config, as_of), config)
            decision_id = decisions.add_decision(db, new)
            stored = [d for d in decisions.list_decisions(db, application_id) if d.id == decision_id]
    except DatabaseError as exc:
        raise AppError("storage_error", f"could not store the decision: {exc}", 500) from exc
    return stored[0]


@router.get("/{application_id}/decision")
def read_decision(application_id: int, request: Request) -> DecisionRecord:
    with session(_db_path(request)) as db:
        _require_application(db, application_id)
        latest = decisions.latest_decision(db, application_id)
    if latest is None:
        raise AppError("not_found", f"application {application_id} has no decision yet", 404)
    return latest


@router.get("/{application_id}/decisions")
def read_decisions(application_id: int, request: Request) -> list[DecisionRecord]:
    with session(_db_path(request)) as db:
        _require_application(db, application_id)
        return decisions.list_decisions(db, application_id)
