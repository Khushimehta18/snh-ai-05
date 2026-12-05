"""Evidence confidence: a deterministic calculation over stored evidence metadata and findings (Issue #123, FR9).

Four components, each in [0, 1], returned separately and combined by a product so that any one of them can pull the
result down and nothing can be traded against it:
- reliability: mean source reliability of the verified evidence used;
- coverage: share of the required documents that are verified;
- freshness: mean of max(0, 1 - age / limit) over the verified evidence, using the as-of date;
- consistency: product of a penalty per finding (high or low severity); stale findings are skipped because freshness
  already counts age.
The inputs are structured fields only. Free text, model interpretations and any model self-reported confidence are not
read. The penalties are proposals pending the contributor's review (confidence_v1.json).
"""
from datetime import date, datetime
from math import prod

from pydantic import BaseModel, ConfigDict, Field

from backend.app.confidence.config import ConfidenceConfig
from backend.app.confidence.models import ConfidenceComponents
from backend.app.decision.inputs import DecisionInput, UsedEvidence
from backend.app.findings.models import FindingKind, Severity


class EvidenceConfidence(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    value: float = Field(ge=0, le=1)
    components: ConfidenceComponents
    formula_version: str


def _age_days(ev: UsedEvidence, as_of: date) -> int:
    try:
        made = datetime.fromisoformat(ev.source_timestamp).date()
    except ValueError:
        return 10**6  # an unreadable date earns no freshness
    return max(0, (as_of - made).days)  # a future date is a temporal conflict, not extra freshness


def evidence_confidence(
    data: DecisionInput, required_documents: tuple[str, ...], max_age_days: int, cfg: ConfidenceConfig
) -> EvidenceConfidence:
    used = data.used
    reliability = sum(e.reliability for e in used) / len(used) if used else 0.0
    have = {e.doc_type for e in used}
    coverage = sum(1 for d in required_documents if d in have) / len(required_documents)
    freshness = sum(max(0.0, 1 - _age_days(e, data.as_of) / max_age_days) for e in used) / len(used) if used else 0.0
    penalty = {Severity.HIGH: cfg.conflict_penalty_high, Severity.LOW: cfg.conflict_penalty_low}
    consistency = prod(penalty[f.severity] for f in data.findings if f.kind is not FindingKind.STALE)
    components = ConfidenceComponents(
        reliability=reliability, coverage=coverage, freshness=freshness, consistency=consistency
    )
    value = reliability * coverage * freshness * consistency
    return EvidenceConfidence(value=value, components=components, formula_version=cfg.version)
