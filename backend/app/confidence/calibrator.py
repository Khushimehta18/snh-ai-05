"""Decision confidence and a Beta-Bernoulli calibrator per bucket (Issue #124, FR9 and FR10).

Decision confidence is the probability that a decision is judged correct once its outcome is known. It starts from the
evidence confidence as a prior and is updated by the outcome counts of the decision's bucket (decision label and
evidence confidence band):

    prior      Beta(a0, b0) with mean p0 = evidence confidence kept inside [floor, 1 - floor] and a0 + b0 = strength
    posterior  mean = (a0 + correct) / (a0 + b0 + total)

With no outcomes in the bucket the value is the prior and the result says so (uncalibrated). The update fixes
calibration only; it cannot create resolution (spike 4 in docs/feasibility/spike-results.md). Log-probabilities are
not available from the provider, so temperature scaling is not used, and no model confidence is an input. What counts
as correct for a REFER decision is defined with outcomes in Phase 8; this module only counts.
"""
from pydantic import BaseModel, ConfigDict, Field

from backend.app.confidence.config import CalibratorConfig
from backend.app.confidence.evidence import EvidenceConfidence
from backend.app.confidence.models import CalibrationState, NewConfidence


class DecisionConfidence(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    value: float = Field(ge=0, le=1)
    bucket: str
    prior_alpha: float = Field(gt=0)
    prior_beta: float = Field(gt=0)
    bucket_correct: int = Field(ge=0)
    bucket_total: int = Field(ge=0)
    calibrator_version: str

    @property
    def calibrated(self) -> bool:
        return self.bucket_total > 0


def band(evidence_confidence_value: float, cfg: CalibratorConfig) -> str:
    if evidence_confidence_value < cfg.band_low:
        return "low"
    return "mid" if evidence_confidence_value < cfg.band_high else "high"


def bucket_for(label: str, evidence_confidence_value: float, cfg: CalibratorConfig) -> str:
    return f"{label}:{band(evidence_confidence_value, cfg)}"


def prior(evidence_confidence_value: float, cfg: CalibratorConfig) -> tuple[float, float]:
    mean = min(max(evidence_confidence_value, cfg.prior_floor), 1 - cfg.prior_floor)
    return mean * cfg.prior_strength, (1 - mean) * cfg.prior_strength


def posterior_mean(alpha: float, beta: float, correct: int, total: int) -> float:
    return (alpha + correct) / (alpha + beta + total)


def update_counts(state: CalibrationState, correct: bool, calibrator_version: str) -> CalibrationState:
    """The state after one more outcome. Pure: storing it is a separate step."""
    return CalibrationState(
        bucket=state.bucket, correct=state.correct + int(correct), total=state.total + 1,
        calibrator_version=calibrator_version,
    )


def decision_confidence(
    label: str, evidence: EvidenceConfidence, state: CalibrationState | None, cfg: CalibratorConfig
) -> DecisionConfidence:
    bucket = bucket_for(label, evidence.value, cfg)
    if state is not None and state.bucket != bucket:
        raise ValueError(f"state is for bucket {state.bucket!r}, not {bucket!r}")
    correct, total = (state.correct, state.total) if state else (0, 0)
    alpha, beta = prior(evidence.value, cfg)
    return DecisionConfidence(
        value=posterior_mean(alpha, beta, correct, total), bucket=bucket, prior_alpha=alpha, prior_beta=beta,
        bucket_correct=correct, bucket_total=total, calibrator_version=cfg.version,
    )


def to_record(decision_id: int, evidence: EvidenceConfidence, decision: DecisionConfidence) -> NewConfidence:
    """The row stored with a decision: both confidences, the components, the bucket, versions, prior and counts."""
    return NewConfidence(
        decision_id=decision_id, evidence_confidence=evidence.value, decision_confidence=decision.value,
        components=evidence.components, bucket=decision.bucket, formula_version=evidence.formula_version,
        calibrator_version=decision.calibrator_version, prior_alpha=decision.prior_alpha,
        prior_beta=decision.prior_beta, bucket_correct=decision.bucket_correct, bucket_total=decision.bucket_total,
    )
