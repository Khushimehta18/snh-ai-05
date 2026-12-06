"""Submit an application with its documents and read it back (Issue #80). Evidence arrives as raw."""
from datetime import datetime
from typing import Any

from fastapi import APIRouter, Request
from pydantic import BaseModel, ConfigDict, Field, field_validator

from backend.app.api.params import MAX_ID, PathId, check_depth
from backend.app.db.connection import DatabaseError, session
from backend.app.errors import AppError
from backend.app.evidence import repository as repo
from backend.app.evidence.models import (
    ApplicationRecord,
    EdgeRecord,
    EvidenceRecord,
    IngestDocument,
    InterpretationRecord,
    NewApplication,
    NewEdge,
    Relation,
)
from backend.app.evidence.reliability import source_for
from backend.app.evidence.untrusted import has_injection_phrase
from backend.app.evidence.verify import verify_application

router = APIRouter(prefix="/applications", tags=["applications"])


class SourceIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name: str = Field(min_length=1, max_length=200)
    source_type: str = Field(min_length=1, max_length=100)


class DocumentIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    doc_type: str = Field(min_length=1, max_length=100)
    content: dict[str, Any] = Field(default_factory=dict)

    @field_validator("content")
    @classmethod
    def _shallow(cls, v: dict[str, Any]) -> dict[str, Any]:
        check_depth(v)
        return v

    free_text: str = Field(default="", max_length=20000)
    source_timestamp: str
    source: SourceIn

    @field_validator("source_timestamp")
    @classmethod
    def _iso(cls, v: str) -> str:
        try:
            datetime.fromisoformat(v)
        except ValueError:
            raise ValueError("must be an ISO 8601 date or time, for example 2026-11-20") from None
        return v


class ApplicationIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    external_ref: str | None = Field(default=None, max_length=200)
    stated_income: float = Field(gt=0, strict=True)  # strict: no numeric strings, no true or false
    requested_amount: float = Field(gt=0, strict=True)
    documents: list[DocumentIn] = Field(min_length=1, max_length=20)


class IngestedOut(BaseModel):
    evidence_id: int
    doc_type: str
    created: bool
    content_hash: str


class SubmissionOut(BaseModel):
    application_id: int
    evidence: list[IngestedOut]


class ApplicationOut(NewApplication):
    id: int
    created_at: str
    evidence_count: int


def _db_path(request: Request) -> str:
    path: str = request.app.state.settings.database_path
    return path


@router.post("", status_code=201)
def submit(body: ApplicationIn, request: Request) -> SubmissionOut:
    docs = [
        IngestDocument(
            doc_type=d.doc_type,
            content=d.content,
            free_text=d.free_text,
            source_timestamp=d.source_timestamp,
            injection_flag=has_injection_phrase(d.free_text, d.content),
            source=source_for(d.source.name, d.source.source_type),
        )
        for d in body.documents
    ]
    app = NewApplication(
        external_ref=body.external_ref, stated_income=body.stated_income, requested_amount=body.requested_amount
    )
    try:
        with session(_db_path(request)) as db:
            application_id, results = repo.ingest_application(db, app, docs)
    except DatabaseError as exc:
        raise AppError("storage_error", f"could not store the application: {exc}", 500) from exc
    return SubmissionOut(
        application_id=application_id,
        evidence=[
            IngestedOut(evidence_id=r.evidence_id, doc_type=d.doc_type, created=r.created, content_hash=r.content_hash)
            for r, d in zip(results, docs, strict=True)
        ],
    )


class VerificationOut(BaseModel):
    evidence_id: int
    status: str
    reason: str
    changed: bool


@router.post("/{application_id}/verify")
def verify(application_id: PathId, request: Request) -> list[VerificationOut]:
    """Run the deterministic checks on every raw item; items already decided are reported unchanged."""
    with session(_db_path(request)) as db:
        if repo.get_application(db, application_id) is None:
            raise AppError("not_found", f"application {application_id} not found", 404)
        try:
            results = verify_application(db, application_id)
        except DatabaseError as exc:
            raise AppError("storage_error", f"could not record verification: {exc}", 500) from exc
    return [
        VerificationOut(evidence_id=r.evidence_id, status=r.status.value, reason=r.reason, changed=r.changed)
        for r in results
    ]


@router.get("/{application_id}")
def read_application(application_id: PathId, request: Request) -> ApplicationOut:
    with session(_db_path(request)) as db:
        app = repo.get_application(db, application_id)
        if app is None:
            raise AppError("not_found", f"application {application_id} not found", 404)
        count = len(repo.list_evidence(db, application_id))
    return ApplicationOut(**app.model_dump(), evidence_count=count)


@router.get("/{application_id}/evidence")
def read_evidence(application_id: PathId, request: Request) -> list[EvidenceRecord]:
    with session(_db_path(request)) as db:
        if repo.get_application(db, application_id) is None:
            raise AppError("not_found", f"application {application_id} not found", 404)
        return repo.list_evidence(db, application_id)


class EdgeIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    from_evidence_id: int = Field(ge=1, le=MAX_ID)
    to_evidence_id: int = Field(ge=1, le=MAX_ID)
    relation: Relation
    created_by: str = Field(min_length=1, max_length=100)

    @field_validator("to_evidence_id")
    @classmethod
    def _not_self(cls, v: int, info: Any) -> int:
        if v == info.data.get("from_evidence_id"):
            raise ValueError("an edge cannot join evidence to itself")
        return v


@router.post("/{application_id}/edges", status_code=201)
def add_edge(application_id: PathId, body: EdgeIn, request: Request) -> EdgeRecord:
    """Store an edge between two evidence items of this application. Later phases decide which edges exist."""
    with session(_db_path(request)) as db:
        if repo.get_application(db, application_id) is None:
            raise AppError("not_found", f"application {application_id} not found", 404)
        for evidence_id in (body.from_evidence_id, body.to_evidence_id):
            ev = repo.get_evidence(db, evidence_id)
            if ev is None or ev.application_id != application_id:
                message = f"evidence {evidence_id} is not part of application {application_id}"
                raise AppError("invalid_edge", message, 422)
        existing = {(e.from_evidence_id, e.to_evidence_id, e.relation) for e in repo.list_edges(db, application_id)}
        if (body.from_evidence_id, body.to_evidence_id, body.relation) in existing:
            raise AppError("edge_exists", "this edge is already stored", 409)
        try:
            edge_id = repo.add_edge(db, NewEdge(application_id=application_id, **body.model_dump()))
        except DatabaseError as exc:
            raise AppError("storage_error", f"could not store the edge: {exc}", 500) from exc
        return next(e for e in repo.list_edges(db, application_id) if e.id == edge_id)


class GraphEvidence(EvidenceRecord):
    interpretations: list[InterpretationRecord]


class GraphOut(BaseModel):
    application: ApplicationRecord
    evidence: list[GraphEvidence]
    edges: list[EdgeRecord]


@router.get("/{application_id}/graph")
def graph(application_id: PathId, request: Request) -> GraphOut:
    """The evidence graph of an application: evidence with status, reliability and interpretations, and its edges."""
    with session(_db_path(request)) as db:
        app = repo.get_application(db, application_id)
        if app is None:
            raise AppError("not_found", f"application {application_id} not found", 404)
        evidence = [
            GraphEvidence(**ev.model_dump(), interpretations=repo.list_interpretations(db, ev.id))
            for ev in repo.list_evidence(db, application_id)
        ]
        return GraphOut(application=app, evidence=evidence, edges=repo.list_edges(db, application_id))
