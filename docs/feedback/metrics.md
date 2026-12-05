# Feedback Metrics

Added in Issue #172 (`backend/app/feedback/metrics.py`, 9 tests with hand-computed values). FR11 and the metrics table in `docs/feasibility/data-and-evaluation.md`. Pure functions over plain rows; the evaluation (#174) feeds them simulated outcomes, so every result is labelled simulated. No UI, no model.

| Metric | Reported with |
|---|---|
| Accuracy overall and per label | sample size and right count. There is no baseline: with simulated outcomes the ceiling is set by the flip rate (about 0.90), and a "more common verdict" baseline would equal the accuracy itself |
| Calibration before and after | on held-out rows only: Brier, reliability table, ECE, resolution and the noisy flag from `confidence/metrics.py`, beside the constant base-rate forecast (Brier of the fit half's base rate) |
| Attribution accuracy | planted versus attributed primary cause, per cause, beside always saying the most common planted cause |
| Pending exclusion | decisions, decisions with an outcome, pending (excluded from every metric above) |

## Held-out rule
`fit_held_split` puts even positions in the fit half and odd positions in the held half. The per-bucket counts that set the calibrated forecast come only from the fit half (a bucket is the decision label and the evidence confidence band, as in the calibrator); the held rows are scored but never counted. Tests show that flipping a held row's outcome leaves the calibrated forecasts unchanged and flipping a fit row's outcome changes them. "Before" is the evidence confidence used as the forecast, "after" is the Beta-Bernoulli posterior mean per bucket.

## Limits
- Few rows make every value noisy; the flag from the Phase 6 metrics module says when. It is not significance testing.
- Calibration here fixes miscalibration only; earlier work found it creates no resolution, and these functions report resolution so that it can be seen, not assumed.
- A single even and odd split, not cross-validation.
