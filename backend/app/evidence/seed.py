"""Store a synthetic application in a database, as the API would (used by tests and evaluation scripts)."""
import sqlite3

from backend.app.evidence import repository as repo
from backend.app.evidence.generator import SyntheticApplication
from backend.app.evidence.models import IngestDocument, NewApplication
from backend.app.evidence.reliability import source_for
from backend.app.evidence.untrusted import has_injection_phrase
from backend.app.evidence.verify import verify_application


def store_synthetic(db: sqlite3.Connection, app: SyntheticApplication, verify: bool = True) -> int:
    """Ingest the application and, unless verify is False, run verification. Returns the application id."""
    docs = [
        IngestDocument(
            doc_type=d.doc_type,
            content=dict(d.content),
            free_text=d.free_text,
            source_timestamp=d.source_timestamp,
            injection_flag=has_injection_phrase(d.free_text, d.content),
            source=source_for(d.doc_type, d.doc_type),
        )
        for d in app.documents
    ]
    new = NewApplication(external_ref=app.key, stated_income=app.stated_income, requested_amount=app.requested_amount)
    application_id, _ = repo.ingest_application(db, new, docs)
    if verify:
        verify_application(db, application_id)
    return application_id
