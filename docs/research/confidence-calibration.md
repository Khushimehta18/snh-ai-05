# Confidence Calibration Approaches

Phase 1 research for Issue #9. Sources accessed 2026-12-04.

## Question
How can TrustChain AI report a confidence that can be checked against actual outcomes, with very little outcome data?

## Four quantities kept separate
| Quantity | Meaning | Produced by |
|---|---|---|
| Model confidence | What the LLM or classifier says about its own output | Model (untrusted, may be absent) |
| Evidence confidence | Reliability and coverage of the evidence used | Deterministic calculation over evidence metadata |
| Decision confidence | Probability the decision is correct, after conflicts and missing information | Deterministic calculation, then recalibrated |
| Calibration quality | How well past decision confidences matched outcomes | Metrics below, computed from recorded outcomes |

## Metrics

### Brier score
\[
BS = \frac{1}{N}\sum_{i=1}^{N}(p_i - y_i)^2
\]
- `p_i`: predicted probability that decision `i` is correct. `y_i`: 1 if it was correct, else 0. `N`: number of decisions with a known outcome.
- Range 0 to 1 for this binary form; lower is better. Brier's original 1950 score was twice this value; the binary form above is the modern convention. The 1950 paper was not read; this comes from a secondary summary.
- Assumption: outcomes are observed for all decisions or a representative sample. Biased outcome collection biases the score.
- Murphy's decomposition splits the score into reliability, resolution and uncertainty, so calibration (reliability) can be separated from informativeness (resolution). [R22] A generalized form is treated in R22.

### Expected calibration error
\[
ECE = \sum_{b=1}^{B}\frac{|S_b|}{N}\,\bigl|\operatorname{acc}(S_b)-\operatorname{conf}(S_b)\bigr|
\]
- Predictions are grouped into `B` bins by confidence; `S_b` is bin `b`, `acc` the fraction correct in it, `conf` the mean predicted confidence. ECE is used as the primary calibration metric by Guo et al. [R15]; they attribute it to Naeini et al. (2015), which was not opened. The paper uses equal-width bins with `B=15`.
- Limitation: with few outcomes most bins hold only a handful of items, so ECE is noisy and depends on bin choice. Always report per-bin counts. Guo et al. note that reliability diagrams hide bin counts and that the worst-bin variant (MCE) is very sensitive to binning; their smallest validation set had 872 examples, far above what we will have. [R15]

### Accuracy, precision, recall, F1
Reported for the decision labels (APPROVE, REJECT, NEEDS_REVIEW) against actual outcomes. Standard definitions; NEEDS_REVIEW abstentions are reported separately as an abstention rate so they do not inflate accuracy.

## Recalibration methods
- Temperature scaling divides model logits by one learned parameter before the softmax. Guo et al. report it is often effective for calibrating modern neural networks. [R15] It needs logits and leaves accuracy unchanged. Whether the chosen LLM provider exposes them was not checked, so it may be unavailable. In their runs histogram binning often matched or beat isotonic regression and BBQ, and all post-hoc methods need held-out data. [R15, image and document classifiers, not LLM pipelines] Pohle's Murphy decomposition (uncertainty, resolution, miscalibration) shows why calibration alone is insufficient; a base-rate forecaster is calibrated but has no resolution. [R22, read through the start of Sec 2]
- Bayesian updating of a rate (design proposal): treat the probability that a decision type is correct as `Beta(\alpha, \beta)`. After `k` correct outcomes in `n` decisions the posterior is `Beta(\alpha+k, \beta+n-k)`, with mean
\[
\hat p = \frac{\alpha + k}{\alpha + \beta + n}
\]
This is exact for independent Bernoulli outcomes and is stable with small `n`, because the prior pulls estimates toward `\alpha/(\alpha+\beta)` until evidence accumulates. Assumption: outcomes within a bucket are exchangeable. Buckets might be defined by decision type or evidence-confidence band.
- Other post-hoc methods such as Platt scaling and isotonic regression exist; they were not researched in this phase.

## Recommendation (for Phase 2 review)
1. Compute decision confidence from transparent deterministic components; do not use raw model confidence as the answer.
2. Recalibrate per bucket with the Beta-Bernoulli update, store the prior, counts and calibrator version in the trace.
3. Report Brier score, a reliability table with counts and ECE (flagged as noisy at small N). Label any numbers produced from seeded demo data as simulated.
4. Do not change model weights.

## Component mapping
Confidence Mechanism (primary), Outcome Feedback (recalibration inputs), Audit Trail (stores components and calibrator version).
