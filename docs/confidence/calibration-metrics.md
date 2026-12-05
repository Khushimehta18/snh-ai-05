# Calibration Metrics

Added in Issue #126 (`backend/app/confidence/metrics.py`). Requirement FR11; research basis `docs/research/confidence-calibration.md`. Pure functions: no database and no model.

## Metrics
| Metric | Definition | Notes |
|---|---|---|
| Brier score | mean of (forecast - outcome)^2 | lower is better; the baseline is `base * (1 - base)` |
| Reliability table | equal-width bins (10 by default) with count, mean confidence, accuracy | every bin reports its count; a bin below 20 forecasts is flagged noisy |
| ECE | sum over bins of count / n times abs(accuracy - mean confidence) | the bin count is stored in the report |
| Resolution (Murphy) | mean over forecasts of (bin accuracy - base rate)^2 | calibration can be fixed, resolution cannot (spike 4) |
| Baseline | constant forecast equal to the base rate | Brier `base * (1 - base)`, resolution 0, ECE 0 on its own data |

A report is flagged `noisy` below 200 forecasts (a proposal, configurable per call). The report states `provenance`: `simulated` or `measured`. Outcomes from `simulate_bernoulli` and `simulate_correctness` carry `provenance: simulated` in the object itself, so they cannot be mistaken for real outcomes; both are seeded and repeatable.

## Measured by unit tests
- Brier of forecasts 0.9, 0.8, 0.3, 0.6 with outcomes 1, 1, 0, 0 is 0.125 (hand computed); ECE of the two-bin example is 0.25 (hand computed).
- Perfectly informative forecasts give resolution 0.25 on a 0.5 base rate; constant forecasts give resolution 0 and the baseline Brier.
- On 3000 forecasts with outcomes drawn from the same probabilities (seed 5, simulated) ECE is below 0.03.
- Empty input, length mismatch, forecasts outside [0, 1] and non-binary outcomes raise `ValueError`.

## Limits
- Simulated outcomes test the machinery, not the model: they come from assumptions, not from lenders.
- ECE depends on the bin count and is noisy for small samples; always read it with the counts.
- What a correct decision is (especially for REFER) is defined with outcomes in Phase 8. The evaluation (Issue #128) uses an oracle built from the planted facts of synthetic data and says so.
