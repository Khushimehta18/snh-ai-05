"""Feedback metrics (Issue #172): accuracy, calibration before and after, attribution accuracy, pending exclusion.

Pure functions over plain rows. Every result states its sample size and a baseline, and the provenance is "simulated"
in this project. Quality is reported only on held-out rows: the counts that set the calibrated forecast come from the
fit half and never from the rows being scored (FR11; `docs/feasibility/data-and-evaluation.md`).
"""
from collections import Counter
from collections.abc import Sequence
from typing import Literal

from pydantic import BaseModel, ConfigDict

from backend.app.confidence import metrics as calibration
from backend.app.confidence.calibrator import bucket_for, posterior_mean, prior
from backend.app.confidence.config import CalibratorConfig
from backend.app.feedback.models import Cause


class _Frozen(BaseModel):
    model_config = ConfigDict(frozen=True)


class Row(_Frozen):
    """One decision with its newest outcome judged."""

    label: str
    evidence_confidence: float
    correct: bool


class LabelAccuracy(_Frozen):
    n: int
    right: int
    rate: float | None


class Accuracy(_Frozen):
    n: int
    right: int
    rate: float | None
    by_label: dict[str, LabelAccuracy]
    baseline_always_right_rate: float | None  # "always predict the more common verdict" accuracy, for scale


class BeforeAfter(_Frozen):
    provenance: Literal["simulated", "measured"]
    fit_n: int
    held_n: int
    fit_base_rate: float
    before: calibration.CalibrationReport  # held rows scored with the evidence confidence as the forecast
    after: calibration.CalibrationReport  # held rows scored with the per-bucket calibrated forecast
    base_rate_brier: float  # the constant fit base-rate forecast on the held rows


class AttributionAccuracy(_Frozen):
    n: int
    correct: int
    rate: float | None
    baseline_cause: str | None  # the most common planted cause
    baseline_correct: int
    baseline_rate: float | None
    by_cause: dict[str, LabelAccuracy]


class Pending(_Frozen):
    decisions: int
    with_outcome: int
    pending: int  # excluded from every metric above


def accuracy(rows: Sequence[Row]) -> Accuracy:
    by: dict[str, list[bool]] = {}
    for r in rows:
        by.setdefault(r.label, []).append(r.correct)
    right = sum(r.correct for r in rows)
    n = len(rows)
    return Accuracy(
        n=n, right=right, rate=right / n if n else None,
        by_label={k: LabelAccuracy(n=len(v), right=sum(v), rate=sum(v) / len(v)) for k, v in sorted(by.items())},
        baseline_always_right_rate=max(right, n - right) / n if n else None,
    )


def fit_held_split(n: int) -> tuple[list[int], list[int]]:
    """Even positions fit the counts, odd positions are scored. Deterministic and disjoint."""
    return list(range(0, n, 2)), list(range(1, n, 2))


def calibration_before_after(
    rows: Sequence[Row], cfg: CalibratorConfig, provenance: Literal["simulated", "measured"] = "simulated"
) -> BeforeAfter:
    fit, held = fit_held_split(len(rows))
    if not fit or not held:
        raise ValueError("need at least two rows to split into fit and held-out")
    counts: dict[str, tuple[int, int]] = {}
    for i in fit:
        b = bucket_for(rows[i].label, rows[i].evidence_confidence, cfg)
        c, t = counts.get(b, (0, 0))
        counts[b] = (c + int(rows[i].correct), t + 1)
    held_outcomes = [int(rows[i].correct) for i in held]
    before_f = [rows[i].evidence_confidence for i in held]
    after_f: list[float] = []
    for i in held:
        r = rows[i]
        alpha, beta = prior(r.evidence_confidence, cfg)
        c, t = counts.get(bucket_for(r.label, r.evidence_confidence, cfg), (0, 0))
        after_f.append(posterior_mean(alpha, beta, c, t))
    base = sum(int(rows[i].correct) for i in fit) / len(fit)
    return BeforeAfter(
        provenance=provenance, fit_n=len(fit), held_n=len(held), fit_base_rate=base,
        before=calibration.report(before_f, held_outcomes, provenance),
        after=calibration.report(after_f, held_outcomes, provenance),
        base_rate_brier=calibration.brier([base] * len(held), held_outcomes),
    )


def attribution_accuracy(pairs: Sequence[tuple[Cause, Cause]]) -> AttributionAccuracy:
    """`pairs` are (planted cause, attributed primary cause). Baseline: always say the most common planted cause."""
    n = len(pairs)
    correct = sum(expected is got for expected, got in pairs)
    planted = Counter(expected for expected, _ in pairs)
    top = planted.most_common(1)[0][0] if planted else None
    base_correct = planted[top] if top else 0
    by: dict[str, list[bool]] = {}
    for expected, got in pairs:
        by.setdefault(expected.value, []).append(expected is got)
    return AttributionAccuracy(
        n=n, correct=correct, rate=correct / n if n else None, baseline_cause=top.value if top else None,
        baseline_correct=base_correct, baseline_rate=base_correct / n if n else None,
        by_cause={k: LabelAccuracy(n=len(v), right=sum(v), rate=sum(v) / len(v)) for k, v in sorted(by.items())},
    )


def pending_exclusion(decisions: int, with_outcome: int) -> Pending:
    if not 0 <= with_outcome <= decisions:
        raise ValueError("with_outcome must be between 0 and decisions")
    return Pending(decisions=decisions, with_outcome=with_outcome, pending=decisions - with_outcome)
