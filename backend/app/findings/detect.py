"""Deterministic conflict detection over verified evidence (Issue #120, requirement FR7).

Pure functions of the structured `content` and timestamps of verified evidence, the stated income, the as-of date and
the configured tolerance. They never read free text or model interpretations. A finding that joins two documents
becomes a `contradicts` edge when it is stored (see repository.py).

Case S5, where income is overstated consistently in every document and in the application, cannot be seen by any
comparison here and stays undetected.
"""
from datetime import date, datetime
from itertools import combinations

from backend.app.decision.inputs import DecisionInput, UsedEvidence
from backend.app.findings.models import FindingKind, NewFinding, Severity

DETECTOR_VERSION = "detect-v1"
INCOME_DOCS = ("payslip", "bank_statement")


def relative_difference(a: float, b: float) -> float:
    """abs(a - b) divided by the larger value, so the result is the same whichever figure is the reference."""
    return abs(a - b) / max(abs(a), abs(b))


def _income(ev: UsedEvidence) -> float | None:
    value = ev.content.get("income")
    return float(value) if isinstance(value, int | float) and not isinstance(value, bool) else None


def _finding(
    data: DecisionInput, kind: FindingKind, severity: Severity, ids: tuple[int, ...], **details: object
) -> NewFinding:
    return NewFinding(
        application_id=data.application_id, kind=kind, severity=severity, evidence_ids=ids, details=dict(details),
        detector_version=DETECTOR_VERSION, as_of=data.as_of,
    )


def income_conflicts(data: DecisionInput, tolerance: float) -> list[NewFinding]:
    """Stated income against each income document, and the income documents against each other."""
    docs = [(e, _income(e)) for e in data.used if e.doc_type in INCOME_DOCS]
    found: list[NewFinding] = []
    for ev, value in docs:
        if value is not None and (diff := relative_difference(data.stated_income, value)) > tolerance:
            found.append(_finding(
                data, FindingKind.INCOME_MISMATCH, Severity.HIGH, (ev.evidence_id,), compared="stated_income",
                stated_income=data.stated_income, document=ev.doc_type, document_income=value,
                relative_difference=round(diff, 4), tolerance=tolerance,
            ))
    for (a, va), (b, vb) in combinations(docs, 2):
        if va is not None and vb is not None and (diff := relative_difference(va, vb)) > tolerance:
            found.append(_finding(
                data, FindingKind.INCOME_MISMATCH, Severity.HIGH, (a.evidence_id, b.evidence_id), compared="documents",
                documents=[a.doc_type, b.doc_type], incomes=[va, vb], relative_difference=round(diff, 4),
                tolerance=tolerance,
            ))
    return found


def employer_conflicts(data: DecisionInput) -> list[NewFinding]:
    """Different employer names across income documents. Low severity: a name can be written in several ways."""
    docs = [(e, e.content.get("employer")) for e in data.used if e.doc_type in INCOME_DOCS]
    found: list[NewFinding] = []
    for (a, ea), (b, eb) in combinations(docs, 2):
        if isinstance(ea, str) and isinstance(eb, str) and ea.strip().casefold() != eb.strip().casefold():
            found.append(_finding(
                data, FindingKind.EMPLOYER_MISMATCH, Severity.LOW, (a.evidence_id, b.evidence_id),
                documents=[a.doc_type, b.doc_type], employers=[ea, eb],
            ))
    return found


def _document_date(ev: UsedEvidence) -> date | None:
    try:
        return datetime.fromisoformat(ev.source_timestamp).date()
    except ValueError:
        return None


def temporal_conflicts(data: DecisionInput) -> list[NewFinding]:
    """A document dated after the as-of date, or covering a period later than the month it is dated."""
    found: list[NewFinding] = []
    for ev in data.used:
        made = _document_date(ev)
        if made is None:
            continue
        if made > data.as_of:
            found.append(_finding(
                data, FindingKind.TEMPORAL, Severity.HIGH, (ev.evidence_id,), reason="dated_after_as_of",
                document=ev.doc_type, document_date=made.isoformat(),
            ))
        period = ev.content.get("period")
        if isinstance(period, str):
            try:
                covered = datetime.strptime(period, "%B %Y").date()
            except ValueError:
                continue  # an unreadable period is not evidence of a conflict
            if (covered.year, covered.month) > (made.year, made.month):
                found.append(_finding(
                    data, FindingKind.TEMPORAL, Severity.HIGH, (ev.evidence_id,), reason="period_after_document_date",
                    document=ev.doc_type, document_date=made.isoformat(), period=period,
                ))
    return found


def detect_conflicts(data: DecisionInput, income_tolerance: float) -> list[NewFinding]:
    return [*income_conflicts(data, income_tolerance), *employer_conflicts(data), *temporal_conflicts(data)]
