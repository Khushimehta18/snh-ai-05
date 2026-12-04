# Confidence Calibration Approaches

Phase 1 research for Issue #9. Sources accessed 2026-12-04.

## Added from Pohle Appendix B (Issue #33)
In the worked example the sign-reversed forecaster keeps the informed forecaster's resolution (1) but has calibration 4 and squared error 5, and the unconditional forecaster has no resolution; recalibrating a noisy forecaster to its conditional expectation removes the miscalibration term and leaves resolution unchanged [R22]. Consequence: the confidence mechanism should report calibration and resolution separately, and recalibration can fix the first but not the second.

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
- Range 0 to 1 for this binary form; lower is better. Brier's original 1950 score sums over all classes, `P = (1/n) sum_i sum_j (f_ij - E_ij)^2`, with range 0 to 2, so for two classes it is twice the binary form above. [R31, read in full] Brier also shows the best constant forecast is the observed class frequencies, scoring `1 - sum p_j^2` (0.42 for rain 3 times in 10 in his example), which gives a baseline for any forecaster.
- Assumption: outcomes are observed for all decisions or a representative sample. Biased outcome collection biases the score.
- Murphy's decomposition splits the score into reliability, resolution and uncertainty, so calibration (reliability) can be separated from informativeness (resolution). [R22] Murphy's 1973 article (read in full) writes the score as uncertainty (the score of the overall sample relative frequencies) plus reliability minus resolution, where forecasts are grouped by distinct forecast value and resolution measures how far each group's outcome frequency differs from the overall frequency. His worked example: 0.480 + 0.136 - 0.330 = 0.286. Reliability is the same in the earlier Sanders-style partition, resolution differs and is not linearly related to it. [R30] A generalized form is treated in R22.

### Expected calibration error
\[
ECE = \sum_{b=1}^{B}\frac{|S_b|}{N}\,\bigl|\operatorname{acc}(S_b)-\operatorname{conf}(S_b)\bigr|
\]
- Predictions are grouped into `B` bins by confidence; `S_b` is bin `b`, `acc` the fraction correct in it, `conf` the mean predicted confidence. ECE is used as the primary calibration metric by Guo et al. [R15]. Naeini et al. (2015) define ECE and MCE over the sorted predictions split into fixed bins (K=10 in their experiments) using the true fraction of positives and mean predicted probability per bin. [R29] The paper uses equal-width bins with `B=15`.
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
- Post-hoc methods from the primary texts:
  - Platt scaling [R34]: `P(y=1|f)=1/(1+exp(A f+B))`, with `A` and `B` fitted by maximum likelihood (cross-entropy). It is monotone when `A<0`. The fit data must not be the data the classifier was trained on, because training biases the scores (hold-out of about 30 percent, or 3-fold cross-validation). To avoid overfitting on separable data it uses soft targets `t+=(N+ +1)/(N+ +2)` and `t-=1/(N- +2)` instead of 0 and 1. Platt reports sigmoid-fitted SVM outputs matching a regularized-likelihood kernel machine in quality, and that a 0.5 probability threshold can beat the raw zero threshold when class priors are skewed.
  - Histogram binning and isotonic regression [R33]: binning needs a bin count chosen by cross-validation, which is unreliable on small or unbalanced data, and bin edges are arbitrary. Isotonic regression fits a non-decreasing step function (pair-adjacent-violators, O(n)); uninformative scores collapse to the base rate. In their data sigmoid and isotonic both clearly reduced mean squared error for naive Bayes, isotonic slightly better on the KDD-98 test set (0.09528 against 0.09533), with slight overfitting to training data, and both beat 5 to 50 fixed bins. Calibration also moved the best decision threshold away from 0.5.
  - Naeini's BBQ [R29] averages over many binning models.
  - Consequence for us: with at most a few hundred outcomes, fit a one- or two-parameter or monotone map on data held out from anything used to design the scores, use soft targets as in Platt, and state the sample size and split with every reported number.

## Recommendation (for Phase 2 review)
1. Compute decision confidence from transparent deterministic components; do not use raw model confidence as the answer.
2. Recalibrate per bucket with the Beta-Bernoulli update, store the prior, counts and calibrator version in the trace.
3. Report Brier score, a reliability table with counts and ECE (flagged as noisy at small N). Label any numbers produced from seeded demo data as simulated.
4. Do not change model weights.

## Component mapping
Confidence Mechanism (primary), Outcome Feedback (recalibration inputs), Audit Trail (stores components and calibrator version).

## Added from full reading (Issue #31)
- Pohle 2020 generalises the Murphy decomposition to any consistent scoring function: expected loss = uncertainty minus resolution plus miscalibration [R22]. For squared error that is Var(Y) - Var(E[Y|X]) + E[(X - E[Y|X])^2]. Calibration alone is not accuracy: a constant forecaster equal to the base rate is perfectly calibrated with zero resolution. In his stylised example a sign-reversed forecaster has the same resolution (1) as the informed one but miscalibration 4, so mean squared error 5 against 1 [R22]. Consequence for us: report calibration (reliability) and discrimination (resolution) together, and compare against a constant base-rate forecast.
- Pohle estimates the terms with local linear kernel regression instead of the binning used in meteorology, and states that inference (confidence intervals or tests) for the terms is not solved [R22]. With a few hundred outcomes we report point values, the sample size and the binning used, and make no significance claims.
- In his SPF inflation data the mean squared error jumped from 1.28 (current quarter) to 3.41 one quarter ahead with uncertainty 3.47; resolution fell from 2.39 to 0.12 while miscalibration stayed small, so the loss rise was lack of information, not systematic bias [R22, Table 4]. He cautions that the cause of low resolution (unused information, missing information or an unpredictable target) cannot be separated empirically.
- Naeini 2015 [R29, read in full]: ECE averages, over K bins of the sorted predictions (K=10), the gap between observed fraction positive and mean predicted probability, weighted by bin share; MCE takes the largest bin gap. BBQ averages many equal-frequency binnings. On a simulated set (1,000 train and 1,000 test) with a linear SVM, ECE was 0.28 raw, 0.07 histogram, 0.28 Platt, 0.35 isotonic and 0.03 BBQ; on 30 UCI and LibSVM sets BBQ had statistically lower ECE and MCE than the others and RMSE equivalent to isotonic regression. BBQ is binary only; the authors list multi-class as future work. Their results depend on K, so any ECE we report names K and n.
