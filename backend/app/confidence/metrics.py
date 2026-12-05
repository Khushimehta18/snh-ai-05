"""Calibration metrics as pure functions (Issue #126, FR11). No database, no model.

For forecasts p_i in [0, 1] of "this decision is correct" and outcomes o_i in {0, 1}:
- Brier score: mean (p_i - o_i)^2, lower is better.
- Reliability table: equal-width bins, each with its count, mean confidence and observed accuracy; bins always report
  counts and are flagged noisy below `min_bin_n`.
- ECE: sum over bins of (count / n) * |accuracy - mean confidence|, with the bin count stated.
- Resolution (Murphy): (1 / n) * sum over bins of count * (accuracy - base rate)^2, higher is better. Calibration can
  be fixed by a calibrator; resolution cannot (docs/feasibility/spike-results.md, spike 4).
- Baseline: the constant forecast equal to the base rate. Its Brier score is base * (1 - base); its resolution is 0
  and its ECE is 0 on the data it was set from, so the Brier score of the baseline is the number to beat.
A whole report is flagged noisy below `min_n` forecasts. Outcomes made by `simulate_*` carry provenance "simulated".
"""
import random
from collections.abc import Sequence
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class Bin(BaseModel):
    model_config = ConfigDict(frozen=True)

    lower: float
    upper: float
    count: int = Field(ge=0)
    mean_confidence: float | None  # None for an empty bin
    accuracy: float | None
    noisy: bool


class CalibrationReport(BaseModel):
    model_config = ConfigDict(frozen=True)

    provenance: Literal["simulated", "measured"]
    n: int
    bin_count: int
    base_rate: float
    brier: float
    baseline_brier: float
    ece: float
    resolution: float
    baseline_resolution: float = 0.0
    noisy: bool
    min_n: int
    bins: tuple[Bin, ...]


class SimulatedOutcomes(BaseModel):
    model_config = ConfigDict(frozen=True)

    provenance: Literal["simulated"] = "simulated"
    seed: int
    outcomes: tuple[int, ...]


def _check(preds: Sequence[float], outcomes: Sequence[int]) -> None:
    if len(preds) != len(outcomes):
        raise ValueError("forecasts and outcomes must have the same length")
    if not preds:
        raise ValueError("at least one forecast is required")
    if any(not 0 <= p <= 1 for p in preds):
        raise ValueError("forecasts must be in [0, 1]")
    if any(o not in (0, 1) for o in outcomes):
        raise ValueError("outcomes must be 0 or 1")


def brier(preds: Sequence[float], outcomes: Sequence[int]) -> float:
    _check(preds, outcomes)
    return sum((p - o) ** 2 for p, o in zip(preds, outcomes, strict=True)) / len(preds)


def reliability_table(
    preds: Sequence[float], outcomes: Sequence[int], bins: int = 10, min_bin_n: int = 20
) -> tuple[Bin, ...]:
    _check(preds, outcomes)
    if bins < 1:
        raise ValueError("bins must be at least 1")
    groups: list[list[tuple[float, int]]] = [[] for _ in range(bins)]
    for p, o in zip(preds, outcomes, strict=True):
        groups[min(int(p * bins), bins - 1)].append((p, o))  # 1.0 falls in the last bin
    table = []
    for i, g in enumerate(groups):
        n = len(g)
        table.append(
            Bin(
                lower=i / bins, upper=(i + 1) / bins, count=n,
                mean_confidence=sum(p for p, _ in g) / n if n else None,
                accuracy=sum(o for _, o in g) / n if n else None,
                noisy=n < min_bin_n,
            )
        )
    return tuple(table)


def ece(table: Sequence[Bin]) -> float:
    n = sum(b.count for b in table)
    return sum(b.count / n * abs((b.accuracy or 0) - (b.mean_confidence or 0)) for b in table if b.count)


def resolution(table: Sequence[Bin], base_rate: float) -> float:
    n = sum(b.count for b in table)
    return sum(b.count * ((b.accuracy or 0) - base_rate) ** 2 for b in table if b.count) / n


def report(
    preds: Sequence[float], outcomes: Sequence[int], provenance: Literal["simulated", "measured"],
    bins: int = 10, min_n: int = 200, min_bin_n: int = 20,
) -> CalibrationReport:
    table = reliability_table(preds, outcomes, bins, min_bin_n)
    base = sum(outcomes) / len(outcomes)
    return CalibrationReport(
        provenance=provenance, n=len(preds), bin_count=bins, base_rate=base, brier=brier(preds, outcomes),
        baseline_brier=base * (1 - base), ece=ece(table), resolution=resolution(table, base),
        noisy=len(preds) < min_n, min_n=min_n, bins=table,
    )


def simulate_bernoulli(seed: int, probabilities: Sequence[float]) -> SimulatedOutcomes:
    """Outcomes drawn with the given true probabilities. For tests and evaluation only."""
    rng = random.Random(seed)
    return SimulatedOutcomes(seed=seed, outcomes=tuple(int(rng.random() < p) for p in probabilities))


def simulate_correctness(seed: int, oracle_correct: Sequence[bool], flip_rate: float = 0.1) -> SimulatedOutcomes:
    """The oracle's verdict per decision with each outcome flipped with probability `flip_rate` (noise)."""
    if not 0 <= flip_rate <= 1:
        raise ValueError("flip_rate must be in [0, 1]")
    rng = random.Random(seed)
    return SimulatedOutcomes(seed=seed, outcomes=tuple(int(c) ^ int(rng.random() < flip_rate) for c in oracle_correct))
