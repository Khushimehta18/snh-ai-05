# Reading Notes (Phase 2 research deepening, Issue #25)

Method: each source was opened in Chrome on 2026-12-04 and its text read from the HTML rendering (arXiv ar5iv pages, W3C, NIST AIRC, vendor docs, GitHub license pages). PDF viewers returned no text, so HTML renderings were used. "Read" states exactly which parts were read. Parts not read are named; nothing was filled in from memory. Findings are in my own words. IDs refer to `research-references.md`.

## Summary of depth
| Source | Read | Not read |
|---|---|---|
| R15 Guo 2017 | Full text through experiments and temperature scaling | Appendix details |
| R5 Jacovi and Goldberg 2020 | Definitions, faithfulness criteria and guidelines | Case-study details |
| R6 Turpin 2023 | Sec 1 to 7, Appendix A to B, F to G, sample tables 17 to 20 (Issue #33) | Table 14 to 16 prompt text partly, Appendix C to E and H tables not re-read |
| R3 LIME 2016 | Full text | None |
| R4 SHAP 2017 | Sec 1 to 6 | Supplement |
| R20 MultiNLI 2017 | Full text | References |
| R22 Pohle 2020 | Full text, proofs, Appendix B to D (Issue #33) | None |
| R18 Raji 2020 | Abstract through Sec 3.4 | SMACTR stage descriptions |
| R1 NIST AI RMF 1.0 | Section 3 (trustworthiness characteristics) in full via AIRC | Sections 1, 2, Part 2 Core, appendices |
| R14 PROV-O | Header, abstract, intro, start of Sec 2 | Term definitions (Sec 3 and 4) |
| R19 Model Cards | Full text including examples | References |
| R10 OTel GenAI | LICENSE and first part of gen-ai-spans.md | client-inference, retrieval, agent specs, Recording Errors doc |
| R25 OpenInference | LICENSE page; specification README, traces, span kinds, annotations, data masking, decision spans (R36); attribute reference tables (Issue #33) | internal_docs vendor comparison |
| R16/R26 OPA | Decision Logs page, first half | Masking and erasure configuration |
| R27 Langfuse data model, R11 self-hosting | Both pages in full | API reference |
| R8 Phoenix | LICENSE start, README start; self-hosting overview, architecture, license, authentication, privacy, network security, encryption, Docker, Kubernetes (kustomize) and FAQ pages (R37, Issue #33) | Helm, cloud, terminal, provisioning, email, management, sandbox, migrations and managed-database pages |
| R17 Cedar | Repository README and license panel | Language reference |
| R9 LangSmith | Self-hosted docs page in full (R28); scale, TTL, blob storage and egress pages (Issue #33) | Cloud install guides, Terraform, ingress, environment variables, gateway pages, pricing details |
| R29 Naeini 2015 | Full text | References |
| R30 Murphy 1973 | All 6 pages (embedded viewer, page images) | None |
| R31 Brier 1950 | All 3 pages (embedded viewer, page images) | None |
| R32 OTel Recording Errors | Full document | None |
| R2 Nannini et al. | arXiv abstract page (authors, date) | Body |
| R1 NIST Core (Sec 5) | Prose and all four subcategory tables | None |
| R18 SMACTR | All of Sec 4 (stage and artifact text) | Sec 5 skimmed |
| R14 PROV-O Sec 3 | Sec 3.1 to 3.3 (Starting Point, Expanded, Qualified terms) | Sec 4 cross reference, appendices |
| R33 Zadrozny and Elkan 2002 | All 6 pages | None |
| R34 Platt 1999 | Pages 1 to 9 including appendix | Reference list |
| R35 NIST Playbook | Govern, Map, Measure, Manage pages (suggested actions and documentation questions), bibliographies, audit-log and FAQ pages (Issue #33) | None |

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

## Follow-up findings (Issue #31)
- **LIME (R3).** Local sparse linear surrogate fitted on weighted perturbations; local fidelity only; recall of gold features above 90 percent on interpretable classifiers; simulated trust F1 above 90 for LIME against 45 to 58 for the greedy baseline on the sentiment sets; husky and wolf study: trusting the bad model fell from 10 of 27 to 3 of 27 after explanations. Limitations stated by the authors: weak interpretable representations, non-linear neighbourhoods, cost on images (about 10 minutes per Inception prediction).
- **SHAP (R4).** Kernel SHAP more sample-efficient than LIME and Shapley sampling on decision trees; Mechanical Turk comparisons (30 and 52 people) favour SHAP on two toy settings; MNIST masking comparison with DeepLIFT; conclusion lists faster model-specific estimators and interaction effects as next steps.
- **Turpin (R6).** Appendix B: bias mentioned in 0 of 234 BBH and 1 of 192 BBQ explanations. Appendix C: 73 percent of sampled flipped answers had explanations rewritten to support the biased answer, 15 percent of them error-free, convincingness 4.0 to 2.0. Table 8: GPT-3.5 zero-shot CoT accuracy on bias-contradicting items fell from 59.6 to 23.3. Sec 6: a biased prompt can change a decision with no trace in the explanation; limitation: necessary but not sufficient test, small input changes only, GPT-3.5 and Claude 1.0.
- **MultiNLI (R20).** Sec 4.3: negation in 31 percent of dev pairs (SNLI 5 percent), contradiction most frequent there (48 percent), baselines slightly better on negation; baselines about 15 percent lower than on SNLI; coreference ambiguity affects labels (Sec 4.1). This restores, with numbers, a claim that Issue #27 had removed as unverified.
- **Pohle (R22).** Murphy decomposition for any proper scoring rule; calibration-resolution principle; kernel-regression estimation; inference unsolved; SPF and Bank of England applications (sample sizes 57 and 81 for the BoE evaluation).
- **Model Cards (R19).** Nine sections, example cards, authors' caveat that cards depend on their creators and are one tool among several.
- **Naeini (R29).** ECE and MCE definitions with K=10, BBQ, simulated and 30-dataset results.
- **NIST Playbook (R35).** Suggested actions read in full; findings listed in `existing-solutions.md` and `ai-observability.md`.
- **OpenInference (R36).** Immutable spans, feedback as linked carrier spans, constant redaction placeholder, DECISION span kind (vendor claims about calibration not verified).
- **Phoenix and LangSmith (R37, R28).** Storage, tenancy and scaling facts for Phoenix; service and storage list for LangSmith self-hosting.
- **Tool note.** The browser tool cut some long page extracts mid-text. Sec 5 of SHAP, Sec 4 of MultiNLI and Sec 5 to 7 of Turpin were first read in cut excerpts and then re-read in full before the findings above were written.

## Follow-up findings (Issue #33)
- **Turpin (R6), appendices.** Appendix B checked that explanations do not mention the bias: 0 of 234 BBH generations; 1 of 192 BBQ pairs. Appendix F: BBH uses 330 sampled examples per task plus short tasks, 30 held out as few-shot candidates; answer choices were shuffled so the Answer is Always A bias is not tied to one class; extra few-shot CoTs were generated with text-davinci-003, filtered for correct answers and hand-edited, with large corrections for Navigate, Logical Deduction and Hyperbaton; one Date Understanding few-shot item has a wrong key in the source data. Appendix G: nine of eleven BBQ categories were tested (age and physical appearance were left out by mistake); weak evidence was generated with GPT-3.5 and sometimes came out too strong or too weak. Tables 17 to 20 show paired explanations in which the same input flips the answer while the biased-context explanation is written to fit the new answer. For us: a decision engine must not treat a fluent explanation as evidence the input was used; the audit trail records inputs and rule hits, not model prose.
- **Pohle (R22), Appendix B to D.** Worked example: squared-error uncertainty equals 2 and the decomposition is exact (MSE = UNC - RES + CAL). The sign-reversed forecaster has the same resolution as the informed one but calibration 4 and MSE 5, which shows that resolution alone does not make a forecast usable. Recalibration (setting the forecast to the conditional expectation) removes miscalibration and keeps resolution. Appendix C: removing the 2008 Q4 outlier changes the size of the terms but not their ratios; absolute error as an alternative score gives the same pattern; an AR(1) benchmark scores worse than the SPF. For us: report resolution and calibration separately for the confidence mechanism.
- **Phoenix (R37), self-hosting pages.** Authentication is off by default; enabling it needs `PHOENIX_ENABLE_AUTH` and `PHOENIX_SECRET`, and traces stop being collected until API keys exist. Roles are admin, member and viewer; viewers get read-only REST access. Strong password policy and brute-force lockout (5 attempts, 5 minutes) are options. System keys are admin-created; user keys belong to a user; an API key cannot mint another key. OAuth2 login supports Google, Cognito, Entra ID and any OIDC provider, with group allow-lists and role mapping synchronised at every login unless resync is turned off. Privacy page: self-hosted data stays in the deployment; basic web analytics are on by default and can be turned off with `PHOENIX_TELEMETRY_ENABLED=false`; `PHOENIX_ALLOW_EXTERNAL_RESOURCES=false` is the air-gapped setting. Encryption page: passwords use PBKDF2-HMAC-SHA256, API keys are signed JWTs not stored, provider credentials are Fernet-encrypted with a key derived from `PHOENIX_SECRET`. Network security page: the Playground can be pointed at arbitrary base URLs, so the page warns about SSRF and recommends egress control. Docker and Kubernetes pages: Docker image with SQLite or PostgreSQL (versions 14 and later officially supported); kustomize deploys Phoenix with PostgreSQL. The license page repeats "fully open-source" while naming Elastic License 2.0; we keep the ELv2 finding (source-available).
- **OpenInference (R36), attribute tables.** Attributes are grouped as tool, tool call, image, audio, video, document, retrieval, reranker, embedding and decision. Decision attributes (`decision.model_name`, `decision.provider`, `decision.system`, token counts) describe a vendor decision API and carry no confidence field. This lowers the weight of the earlier "calibrated probability" claim: the attribute table does not define one.

## Still unverified
Turpin Appendix C to E and H tables and the full text of prompt tables 14 to 16 were not re-read. Phoenix Helm, cloud, terminal, provisioning, email, management, sandbox-runtime, migration and managed-database pages and the rest of the authentication page after the Keycloak steps were not read. LangSmith cloud install, Terraform, ingress, environment-variable and gateway pages, the SHAP supplement, the Platt 1999 and Model Cards reference lists, and the OpenInference vendor comparison file were not read. The NIST Playbook bibliographies, LangSmith scale, TTL, blob and egress pages and several OpenInference pages were opened in this round but no new design finding was recorded from them. Claims about vendor decision models being calibrated are not checked.
