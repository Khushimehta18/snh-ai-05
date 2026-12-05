"""Audit event for one model call (Issue #146, FR18): metadata only, never the text sent or received."""
from backend.app.audit.models import NewAuditEvent, Stage


def model_call_event(
    task: str, provider: str, model: str, prompt_version: str, fell_back: bool, error_type: str | None,
    application_id: int | None, decision_id: int | None = None, evidence_id: int | None = None,
) -> NewAuditEvent:
    """One model call, metadata only (FR18). `error_type` is the exception class name of a failure, never its text."""
    return NewAuditEvent(
        stage=Stage.MODEL_CALL, application_id=application_id, decision_id=decision_id,
        payload={
            "task": task, "provider": provider, "model": model, "prompt_version": prompt_version,
            "fell_back": fell_back, "error_type": error_type, "evidence_id": evidence_id,
        },
    )
