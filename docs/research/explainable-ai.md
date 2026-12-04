# Explainable AI Techniques

Phase 1 research for Issue #5. Sources accessed 2026-12-04. No production code.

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
R3 (through Sec 5.1), R4 (through Sec 4), R5 and R6 (through the start of Sec 5) and NIST Section 3 (R1) were read in full text; see `reading-notes.md` for what was not read.
- Faithfulness is not plausibility, and a free-text rationale has no faithfulness guarantee [R5]. A faithfulness check we can run: replay the deterministic stages from the logged evidence and confirm the same decision results. LLM prose is stored as a labelled interpretation, never as the reason.
- Biased prompts lowered GPT-3.5 accuracy by up to 36.3 percent and explanations almost never mentioned the bias (1 of 426); 2023 models, so current behaviour is untested [R6]. Design rule: never give the LLM a suggested verdict; Phase 10 tests evidence reordering.
- LIME is local only and costs many model queries [R3]. SHAP values are the unique attribution satisfying local accuracy, missingness and consistency; exact computation needs 2^M evaluations [R4]. For M evidence items the deterministic decision function can be attributed exactly at small M (1,024 evaluations for M=10); this is a Phase 8 candidate, and the meaning of "evidence absent" must be fixed in Phase 2. Neither method is applied to the LLM step.
- NIST splits transparency ("what happened"), explainability ("how") and interpretability ("why") and asks that accuracy be reported with the test set and method [R1]. Trace sections follow this split.

## Limitations
LIME and SHAP experiments and Turpin's later sections were not read. NIST Core (Sec 5) prose for Govern, Map, Measure and Manage was read; Measure expects traceable, documented testing, which supports storing evaluation method with every reported metric [R1].
