# Reading Notes (Phase 2 research deepening, Issue #25)

Method: each source was opened in Chrome on 2026-12-04 and its text read from the HTML rendering (arXiv ar5iv pages, W3C, NIST AIRC, vendor docs, GitHub license pages). PDF viewers returned no text, so HTML renderings were used. "Read" states exactly which parts were read. Parts not read are named; nothing was filled in from memory. Findings are in my own words. IDs refer to `research-references.md`.

## Summary of depth
| Source | Read | Not read |
|---|---|---|
| R15 Guo 2017 | Full text through experiments and temperature scaling | Appendix details |
| R5 Jacovi and Goldberg 2020 | Definitions, faithfulness criteria and guidelines | Case-study details |
| R6 Turpin 2023 | Abstract through start of Sec 5 (bias experiments, error analysis) | Later sections |
| R3 LIME 2016 | Through Sec 5.1 | Later experiments and user studies |
| R4 SHAP 2017 | Abstract through Deep SHAP (Sec 4) | Sec 5 experiments, conclusion, supplement |
| R20 MultiNLI 2017 | Abstract through Sec 3 baselines | Sec 4 discussion and analysis |
| R22 Pohle 2020 | Abstract, introduction, start of Sec 2 | Formal definitions, theorems, applications, appendix |
| R18 Raji 2020 | Abstract through Sec 3.4 | SMACTR stage descriptions |
| R1 NIST AI RMF 1.0 | Section 3 (trustworthiness characteristics) in full via AIRC | Sections 1, 2, Part 2 Core, appendices |
| R14 PROV-O | Header, abstract, intro, start of Sec 2 | Term definitions (Sec 3 and 4) |
| R19 Model Cards | Abstract, Sec 1, Sec 2 start, section list through Evaluation Data | Remaining card sections, example cards |
| R10 OTel GenAI | LICENSE and first part of gen-ai-spans.md | client-inference, retrieval, agent specs, Recording Errors doc |
| R25 OpenInference | LICENSE page | Specification |
| R16/R26 OPA | Decision Logs page, first half | Masking and erasure configuration |
| R27 Langfuse data model, R11 self-hosting | Both pages in full | API reference |
| R8 Phoenix | LICENSE start, README start | Architecture docs |
| R17 Cedar | Repository README and license panel | Language reference |
| R9 LangSmith | Self-hosted docs page start | Pricing details |
| R29 Naeini 2015 | Abstract, intro, ECE and MCE definition, related-work descriptions of Platt, histogram and isotonic methods | BBQ method details, experiments |
| R30 Murphy 1973 | All 6 pages (embedded viewer, page images) | None |
| R31 Brier 1950 | All 3 pages (embedded viewer, page images) | None |
| R32 OTel Recording Errors | Full document | None |
| R2 Nannini et al. | arXiv abstract page (authors, date) | Body |
| R1 NIST Core (Sec 5) | Prose and all four subcategory tables | None |
| R18 SMACTR | All of Sec 4 (stage and artifact text) | Sec 5 skimmed |
| R14 PROV-O Sec 3 | Sec 3.1 to 3.3 (Starting Point, Expanded, Qualified terms) | Sec 4 cross reference, appendices |
| R33 Zadrozny and Elkan 2002 | All 6 pages | None |
| R34 Platt 1999 | Pages 1 to 9 including appendix | Reference list |

## Calibration
**Guo et al. 2017 (R15).** Perfect calibration means predicted confidence equals the true probability of being correct. ECE partitions predictions into M equal-width confidence bins and sums the bin-size-weighted gap between accuracy and mean confidence; the paper uses M=15. MCE takes the worst bin gap and is very sensitive to binning, so it suits small test sets poorly. NLL is also reported. Reliability diagrams hide how many samples each bin holds. Post-hoc methods need a held-out validation set. Temperature scaling divides logits by one learned scalar T, leaves accuracy unchanged and needs access to logits. Histogram binning often matched or beat isotonic regression and BBQ in their runs. The smallest validation set used was 872 examples. Findings are for image and document classifiers, not LLM pipelines.
Implication: the confidence mechanism should report ECE with the bin count stated and per-bin counts shown, treat MCE as noisy at our sample sizes, prefer one- or two-parameter or histogram calibrators, and note that an API LLM gives no logits, so temperature scaling applies only to scores we compute ourselves.

**Pohle 2020 (R22, partial).** Loss splits into uncertainty, resolution (information content) and miscalibration; calibration alone ignores whether forecasts discriminate. Original binary-event decomposition is Murphy 1973 with the Brier score; Pohle generalises it. Estimation classically uses binning.
Implication: report Brier score with its resolution and calibration parts, because a base-rate forecaster can be calibrated and useless.

## Explainability
**Jacovi and Goldberg 2020 (R5).** Faithfulness (does the explanation reflect the real reasoning) is different from plausibility (does it look convincing). Faithfulness should be judged as a matter of degree and not by human judgment or gold labels. An explanation should be able to reproduce the model's decisions. Free-text post-hoc rationales carry no faithfulness guarantee. "Inherently interpretable" is itself a claim that needs checking.
Implication: replay the deterministic stages from the logged evidence and check that the same decision comes out. This is a cheap faithfulness test for the audit trail.

**Turpin et al. 2023 (R6, through Sec 5 start).** Adding biasing features to prompts (always-A answers, a suggested answer) lowered accuracy by up to 36.3 percent for GPT-3.5 zero-shot, and chain-of-thought explanations almost never named the bias (1 of 426 in the sample read). Of 104 unfaithful explanations sampled, 73 percent supported the biased answer. Models tested were from 2023 (text-davinci-003, Claude 1.0), so current models may differ.
Implication: never show the LLM a suggested verdict, and in Phase 10 test stability by reordering evidence.

**LIME (R3, through Sec 5.1).** Fits a sparse linear model to perturbed samples around one instance; it is local, not global. Cost is many model queries (seconds for small models, minutes for large ones in the paper).
**SHAP (R4, through Sec 4).** Additive attribution g(z)=phi0+sum phi_i z_i. Local accuracy, missingness and consistency together single out Shapley values (Theorem 1). Exact values need 2^M evaluations; LIME's heuristic kernel does not recover Shapley values.
Implication: with M evidence items, exact Shapley attribution of the deterministic decision score needs 2^M cheap evaluations (1,024 for M=10). The LLM step is too costly for this. What "evidence absent" means must be fixed in Phase 2. The three properties give unit-test invariants.

**NIST AI RMF Section 3 (R1).** Seven trustworthiness characteristics; valid and reliable is the base and accountable and transparent cuts across all. Transparency answers "what happened", explainability "how", interpretability "why". Accuracy numbers should come with the test set and methodology and may be disaggregated. Human intervention is expected where errors cannot be detected.
Implication: structure each trace into events (what), calculations and rules (how) and labelled model interpretation (why).

## Conflict detection
**MultiNLI (R20, through Sec 3).** 392,702 training pairs, 20,000 dev and 20,000 test, ten genres. Only 58.2 percent of validated pairs had unanimous labels; individual labels matched gold 88.7 percent. 2017 baselines reached about 72 percent (ESIM). The negation-shortcut claim in earlier docs was not found in the part read.
Implication: an NLI "contradiction" is advisory and routes to review. Compare structured fields deterministically where possible. Measure on our own labelled conflict set.

## Audit, provenance, documentation
**Raji et al. 2020 (R18, through Sec 3.4).** Internal, pre-deployment, process-level audit tied to declared principles. Borrows checklists, traceability (requirements to sources to design), FMEA, design history files and risk registers from aerospace, medical devices and finance. A fixed, vetted method is what makes audit results credible.
Implication: our runtime trace is a different artifact, but traceability links, versioned records and a risk register carry over.
**PROV-O (R14, intro only).** W3C Recommendation (2013); Starting Point terms are Entity, Activity, Agent with generation, derivation and attribution relations.
Implication: use the Starting Point vocabulary in JSON; no RDF stack.
**Model Cards (R19, partial).** One to two pages: details, intended use and out-of-scope, factors, metrics with thresholds, evaluation data.
Implication: a decision-engine card for Phase 7 documentation.

## Tools and standards
- OpenTelemetry GenAI conventions (R10): Apache-2.0, status Development. Fetch-response span lists `gen_ai.operation.name`, `gen_ai.provider.name`, `gen_ai.response.id` as required, `error.type` when failing, and prompt and output content as opt-in only.
- OpenInference (R25): Apache-2.0.
- Phoenix (R8): Elastic License 2.0, source-available, not OSI open source.
- Cedar (R17): Apache-2.0. OPA (R16): Apache-2.0.
- OPA decision logs (R26): each event carries decision_id, bundle revision, input, result, timestamp, redaction lists, optional trace and span ids, and non-deterministic builtin results "for decision replay".
- Langfuse (R27, R11): session, trace, observation model on OpenTelemetry; traces are batched in the background and short-lived processes must flush. Self-hosting needs web, worker, PostgreSQL, Redis, ClickHouse and blob storage; Docker Compose is for testing only; some features need a license key.
- LangSmith (R9): self-hosting is an Enterprise add-on needing a license key.
Implication: keep the audit trail in the application store, write synchronously, record non-deterministic inputs for replay, and treat content capture as an explicit choice.

## Follow-up findings (Issue #27)
Statements about Brier 1950, Murphy 1973 and Platt below were limited by what was readable then; Issue #29 below supersedes them.
- **Naeini 2015 (R29).** ECE and MCE are computed over the sorted predictions split into K fixed bins (K=10 in their experiments), comparing the true fraction of positives with the mean predicted probability, weighted by bin share for ECE and taking the worst bin for MCE. Related work describes Platt scaling (sigmoid fitted by maximum likelihood; the fixed form rarely fits), histogram binning (needs a bin count; fixed boundaries) and isotonic regression (monotone mapping, usually pool adjacent violators, like binning with data-driven boundaries). These are Naeini's descriptions of Platt 1999 and Zadrozny and Elkan 2002, which were not opened.
- **Murphy 1973 (R30).** The abstract states a three-term partition of the Brier score: uncertainty, reliability and a new resolution measure that differs from the earlier partition's resolution term. Body not readable.
- **Brier 1950 (R31).** The journal page has no abstract and no readable text, so the claim that the original score was twice the modern binary form stays unverified. A first bot check on this publisher was completed by the user, not by me.
- **NIST Core (R1, Sec 5).** Four functions: Govern (cross-cutting culture, processes and documentation), Map (context and risk framing), Measure (quantitative and qualitative testing with uncertainty measures, benchmarks, documented results, independent review), Manage (prioritized risk response, monitoring, incident plans). Actions are not a checklist. Implication: store the test method, uncertainty and results next to every reported metric.
- **PROV-O Sec 3.1 (R14).** Entity, Activity (startedAtTime, endedAtTime), Agent; wasGeneratedBy, used, wasInformedBy, wasDerivedFrom, wasAssociatedWith, wasAttributedTo, actedOnBehalfOf.
- **SMACTR (R18).** Five stages: Scoping, Mapping, Artifact Collection, Testing, Reflection. Artifacts: ethical review of use case, social impact assessment, stakeholder map, ethnographic field study, design checklist, datasheets and model cards, adversarial testing, ethical risk analysis chart, FMEA, remediation plan, algorithmic design history file, audit summary report. Testing is driven by the FMEA risk ranking. The design history file is meant to let auditors reconstruct key decisions and events. Implication: our versioned decision record plays the design-history role per decision.
- **OTel Recording Errors (R32).** Failure means an exception or an error return; handled retries are not recorded. On failure SHOULD set status Error and `error.type`, optional description without sensitive detail; status stays unset on success.
- **R2.** Nannini, Balayn, Smith; submitted 20 April 2023.

## Follow-up findings (Issue #29)
- **Brier 1950 (R31).** Score `P = (1/n) sum_i sum_j (f_ij - E_ij)^2` over all classes, range 0 (perfect) to 2 (worst), so for two classes it is twice the single-probability binary form. Best constant forecast is the observed class frequencies with score `1 - sum p_j^2`. Verified from the primary text.
- **Murphy 1973 (R30).** Uncertainty plus reliability minus resolution; forecasts grouped by distinct value; resolution is how far group outcome frequencies differ from the overall frequency. Worked example 0.480 + 0.136 - 0.330 = 0.286. Reliability is shared with the earlier partition; resolution is not linearly related to the earlier one.
- **Platt 1999 (R34).** Sigmoid `1/(1+exp(A f + B))` fitted by maximum likelihood; fit data must be unbiased (hold-out about 30 percent or 3-fold cross-validation); soft targets `(N+ +1)/(N+ +2)` and `1/(N- +2)` prevent overfitting on separable data; a 0.5 probability threshold can beat the raw zero threshold under skewed priors; SVM plus sigmoid was comparable to a regularized-likelihood kernel machine. Table numbers were read from screenshots and are not reused.
- **Zadrozny and Elkan 2002 (R33).** Binning needs a cross-validated bin count and has arbitrary edges; isotonic regression via pair-adjacent-violators is monotone and collapses to the base rate for uninformative scores; sigmoid and isotonic clearly reduce mean squared error for naive Bayes, isotonic slightly better and slightly overfit; both beat 5 to 50 fixed bins; mean squared error is the Brier score and splits into calibration and refinement; multiclass is handled by reducing to binary problems.
- **NIST Core tables (R1).** Measure 2.1 documents test sets, metrics and tools; 2.13 evaluates the metrics themselves; 3.3 brings user feedback and appeals into evaluation; Manage 2.4 supports superseding or disengaging a system; 4.1 and 4.3 cover appeal, override, incident tracking and communication.
- **PROV-O Sec 3.2 and 3.3 (R14).** Expanded: Person, Organization, SoftwareAgent, Collection, Bundle, Plan, wasInfluencedBy, wasQuotedFrom, wasRevisionOf, hadPrimarySource, atLocation. Qualified: intermediate influence classes carrying extra attributes (Usage, Generation, Association, Derivation, Delegation and others).
- **SMACTR (R18).** Scoping (clarify objective, begin risk analysis, minimal system interaction), Mapping (stakeholder map as accountability record, FMEA starts), Artifact Collection (design checklist, datasheets and model cards, retroactive documentation can be enforced), Testing (adversarial, non-statistical tailored inputs; ethical risk chart ranks by likelihood and severity), Reflection (FMEA with designer versus user mental models, remediation plan with thresholds, design history file, summary report).
- **OTel Recording Errors (R32).** Operation-duration metric includes `error.type` only on failure; one metric for success and failure; span and metric agree; exceptions recorded once as a log record and not when handled.

## Still unverified
Parts named as not read in the summary table above and in `research-references.md` (NIST Playbook, SHAP Sec 5, LIME after Sec 5.1, Turpin after the start of Sec 5, MultiNLI Sec 4, Pohle after the start of Sec 2, Model Cards after the section list, Naeini experiments, OpenInference specification, Phoenix and LangSmith architecture).
