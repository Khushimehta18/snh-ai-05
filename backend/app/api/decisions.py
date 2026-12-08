"""Run and read decisions (Issue #103). Order of use: submit, verify, decide; unverified evidence counts as missing."""
import sqlite3
from datetime import UTC, date, datetime

from fastapi import APIRouter, Request
from pydantic import BaseModel, ConfigDict

from backend.app.api.params import PathId
from backend.app.confidence.models import ConfidenceRecord
from backend.app.confidence.repository import get_confidence
from backend.app.db.connection import DatabaseError, session
from backend.app.decision import repository as decisions
from backend.app.decision.models import DecisionRecord
from backend.app.decision.run import run_decision
from backend.app.errors import AppError
from backend.app.evidence import repository as repo
from backend.app.findings.models import FindingRecord
from backend.app.findings.repository import list_findings

router = APIRouter(prefix="/applications", tags=["decisions"])


class DecisionIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    as_of: date | None = None  # the date the decision is made for; defaults to today (UTC)
    rules_version: str | None = None  # "rules-v1" or "rules-v2"; defaults to the configured version (rules-v2)


class DecisionOut(DecisionRecord):
    confidence: ConfidenceRecord | None = None  # None for decisions made before Phase 6


def _db_path(request: Request) -> str:
    path: str = request.app.state.settings.database_path
    return path


def _require_application(db: sqlite3.Connection, application_id: int) -> None:
    if repo.get_application(db, application_id) is None:
        raise AppError("not_found", f"application {application_id} not found", 404)


@router.post("/{application_id}/decision", status_code=201)
def make_decision(application_id: PathId, request: Request, body: DecisionIn | None = None) -> DecisionOut:
    state = request.app.state
    as_of = (body.as_of if body else None) or datetime.now(UTC).date()
    version = (body.rules_version if body else None) or state.default_rules_version
    config = state.policies.get(version)
    if config is None:
        known = ", ".join(sorted(state.policies))
        raise AppError("unknown_rules_version", f"unknown rules version {version!r}; known: {known}", 422)
    finding_policy = state.policies[state.default_rules_version]
    if not finding_policy.checks_findings:
        finding_policy = state.policies["rules-v2"]
    try:
        with session(_db_path(request)) as db:
            _require_application(db, application_id)
            stored = run_decision(
                db, application_id, config, finding_policy, state.confidence, state.calibrator, as_of, state.anchor_path
            )
            return DecisionOut(**stored.model_dump(), confidence=get_confidence(db, stored.id))
    except DatabaseError as exc:
        raise AppError("storage_error", f"could not store the decision: {exc}", 500) from exc


@router.get("/{application_id}/decision")
def read_decision(application_id: PathId, request: Request) -> DecisionOut:
    with session(_db_path(request)) as db:
        _require_application(db, application_id)
        latest = decisions.latest_decision(db, application_id)
        if latest is None:
            raise AppError("not_found", f"application {application_id} has no decision yet", 404)
        return DecisionOut(**latest.model_dump(), confidence=get_confidence(db, latest.id))


@router.get("/{application_id}/findings")
def read_findings(application_id: PathId, request: Request) -> list[FindingRecord]:
    with session(_db_path(request)) as db:
        _require_application(db, application_id)
        return list_findings(db, application_id)


@router.get("/{application_id}/decisions")
def read_decisions(application_id: PathId, request: Request) -> list[DecisionOut]:
    with session(_db_path(request)) as db:
        _require_application(db, application_id)
        return [
            DecisionOut(**d.model_dump(), confidence=get_confidence(db, d.id))
            for d in decisions.list_decisions(db, application_id)
        ]
