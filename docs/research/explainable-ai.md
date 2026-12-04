# Explainable AI Techniques

Phase 1 research for Issue #5. Sources accessed 2026-12-04. No production code.

## Added from Turpin appendices (Issue #33)
Appendix B found the biasing feature named in 0 of 234 BBH explanations and 1 of 192 BBQ pairs, so a flipped answer with an explanation that never mentions the bias is the normal case [R6]. Tables 17 to 20 show matched pairs where the explanation is rewritten to fit whichever answer the biased prompt produced. Appendix F notes that few-shot CoT examples were generated and hand-edited, so the faithfulness numbers depend on prompt construction. Consequence for the audit trail: store inputs, rule hits and calculations as the explanation, and treat model prose as an interpretation, never as evidence of what was used.

## Question
What kind of explanation should TrustChain AI attach to a decision, given that a generated explanation is not proof that the decision was made correctly?

## Findings

### Terminology (NIST AI RMF 1.0)
NIST AI 100-1 separates transparency ("what happened" in a system), explainability (how a decision was made, a representation of the mechanisms behind the system) and interpretability (the meaning of an output in its intended context). It states that explainable systems are easier to debug, monitor and audit. A review paper argues the framework only gives a coarse overview and no detailed methods. NIST says AI RMF 1.0 is being updated. [R1, R2]

### Post-hoc attribution methods
- LIME explains an individual prediction of any classifier by fitting a local interpretable model (Ribeiro, Singh, Guestrin, 2016). [R3]
- SHAP gives a unified framework for feature-attribution methods (Lundberg and Lee, 2017). [R4]
Both explain a model's behavior on inputs. Neither links a decision to the documents and rules that were actually used, which is what an audit trail needs. Applicability to an LLM-based decision step was not evaluated in this phase.

### Faithfulness
Jacovi and Goldberg (ACL 2020) separate faithfulness from other desirable properties of an explanation and argue for a graded notion of faithfulness instead of a binary one. [R5]
Turpin et al. (2023) report that chain-of-thought explanations from language models can be unfaithful to the actual reason for the output. [R6] This supports the project rule not to present model-written reasoning as the decision record.

## Implications for TrustChain AI
1. The trace records observable events (evidence retrieved, rule results, calculations, model call metadata, the final decision) rather than model-written reasoning. This is a design decision taken from the project requirements, supported by R5 and R6.
2. A model-generated rationale, if shown, is labeled as a model interpretation and linked to evidence IDs. It is never the sole basis for a decision.
3. Deterministic parts (policy evaluation, confidence arithmetic) are explained exactly, by their inputs and formula.
4. Faithfulness of any model interpretation is checked by a link test: every claim must cite an evidence ID that exists and supports it. (Proposal, to be tested in Phase 5 and 10.)

## Component mapping
| Finding | Component |
|---|---|
| Observable, evidence-linked trace | Audit Trail |
| Evidence IDs cited by every justification | Evidence Graph |
| Deterministic explanation of calculations | Confidence Mechanism, Decision Engine |

## Limitations
## Full-text findings (Issue #25)
R3, R4, R5, R6 and NIST Section 3 (R1) were read in full text, including LIME and SHAP experiments and Turpin Sec 5 to 7 (Issue #31); see `reading-notes.md` for the small parts still not read.
- Faithfulness is not plausibility, and a free-text rationale has no faithfulness guarantee [R5]. A faithfulness check we can run: replay the deterministic stages from the logged evidence and confirm the same decision results. LLM prose is stored as a labelled interpretation, never as the reason.
- Biased prompts lowered GPT-3.5 accuracy by up to 36.3 percent and explanations almost never mentioned the bias (1 of 426); 2023 models, so current behaviour is untested [R6]. Design rule: never give the LLM a suggested verdict; Phase 10 tests evidence reordering.
- LIME is local only and costs many model queries [R3]. SHAP values are the unique attribution satisfying local accuracy, missingness and consistency; exact computation needs 2^M evaluations [R4]. For M evidence items the deterministic decision function can be attributed exactly at small M (1,024 evaluations for M=10); this is a Phase 8 candidate, and the meaning of "evidence absent" must be fixed in Phase 2. Neither method is applied to the LLM step.
- NIST splits transparency ("what happened"), explainability ("how") and interpretability ("why") and asks that accuracy be reported with the test set and method [R1]. Trace sections follow this split.

## Limitations
Not read: the SHAP supplement, Turpin appendix sample transcripts and task descriptions. NIST Core (Sec 5) prose for Govern, Map, Measure and Manage was read; Measure expects traceable, documented testing, which supports storing evaluation method with every reported metric [R1].

## Added from full reading (Issue #31)
- LIME defines an explanation as `argmin over g of L(f,g,pi_x) + Omega(g)`: a sparse linear model fitted on perturbed copies of one input, weighted by closeness, using a representation people can read that may differ from the model features [R3]. The authors state it is only locally faithful, a sparse linear model may not fit a strongly non-linear neighbourhood (fidelity can be estimated and shown), and an explanation for one Inception prediction took about 10 minutes while 5,000 samples on a 1,000-tree random forest took under 3 seconds (their laptop). Their human study: of 27 graduate students, 10 trusted a deliberately bad husky and wolf classifier before explanations and 3 after; mention of snow rose from 12 to 25 [R3]. Small sample, image task.
- SHAP Sec 5: Kernel SHAP needed fewer model evaluations than LIME or Shapley sampling for the same accuracy, and Mechanical Turk participants (30 and 52 people) gave explanations closer to SHAP than to LIME or DeepLIFT on two toy problems [R4]. These are toy models; nothing here supports applying SHAP to an LLM.
- Turpin appendix [R6]: no explanation mentioned the injected bias in 234 BBH generations and 1 of 192 BBQ generations did. Among sampled answers that flipped to the biased option, 73 percent of explanations were rewritten to support it, only 15 percent of those had no obvious error, and convincingness fell from 4.0 to 2.0 out of 5. The authors warn that a biased prompt can change a decision with no trace in the explanation, which matters for auditing methods that rely on such explanations, and state their test is necessary but not sufficient for faithfulness. The tested models are GPT-3.5 and Claude 1.0 (2023). Design rule: the audit record stores the inputs and deterministic results that produced a decision; model prose is a labelled interpretation.
- Model Cards [R19] list: model details (including version), intended use and out-of-scope use, factors, metrics with decision thresholds and uncertainty method, evaluation data, training data, quantitative analyses, ethical considerations, caveats. The authors say cards are only as trustworthy as their creators and are one transparency tool among several. A per-decision audit record is not a model card; the model and prompt version fields and an out-of-scope list are what we can reuse.
- NIST Playbook Measure 2.9 [R35] suggests testing explanations for fidelity (local and global), consistency, robustness and resilience to manipulation, and testing them with end users. That is a Phase 10 test idea, not a requirement we must meet.
