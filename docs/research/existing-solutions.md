# Policy Engines and Existing Solutions

Phase 1 research for Issues #11 and #12. Sources accessed 2026-12-04.

## Part 1: Policy engines (Issue #11)

Policy constraints must be evaluated deterministically and written into the trace as policy results (rule ID, version, inputs, verdict).

| | Open Policy Agent (Rego) | Cedar | Plain typed rules in application code |
|---|---|---|---|
| Purpose | General-purpose policy engine | Language and engine for authorization policies | Rules as functions in the backend language |
| License | Apache 2.0 [R16] | Apache 2.0 [R17] | Project code |
| Maturity | CNCF Graduated (accepted 2018, graduated 2021) [R23] | CNCF Sandbox, accepted 8 October 2025 [R24] | Not applicable |
| Features | Policy language, general purpose | Fine-grained permissions (RBAC, ABAC, relation-based), validator with schema, formal analysis, Rust implementation with WebAssembly and CLI crates [R17, R24] | Full flexibility, unit-testable |
| Limitations | Separate language and, usually, a separate process or library | Built for authorization (who may do what); decision rules such as "income over threshold" fit less naturally, to be checked | Rules not separable from code; no policy language tooling |
| Integration effort | New language, service or embedding, decision-log wiring | New language and Rust or WASM integration | Lowest |
| Suitability for MVP | Possible later | Possible later | Best fit |

Notes: OPA decision-log details were not researched. Cedar's fit for non-authorization decision rules is a judgment, not a verified fact.

Recommendation for Phase 2 review: implement policy rules as versioned, typed functions with a registry (ID, version, description, inputs). Each evaluation returns a structured result stored in the trace. Keep the interface narrow so a policy engine could replace the registry later.

## Part 2: Existing audit and decision-trace solutions (Issue #12)

| Source | Type | License or terms | What it offers | Gap against TrustChain AI |
|---|---|---|---|---|
| NIST AI RMF 1.0 (NIST AI 100-1) [R1] | Framework document | Not checked (NIST publication) | Vocabulary for transparency, explainability, interpretability; Core functions Govern, Map, Measure, Manage, read with subcategory tables: Measure 2.1 asks that test sets, metrics and tools be documented, Measure 2.13 that the metrics themselves be evaluated, Measure 3.3 that user feedback and appeals feed evaluation, Manage 4.1 and 4.3 for appeal, override, incident tracking and communication, Manage 2.4 for ability to supersede or disengage a system [R1, Sec 5] | No implementation, no data model |
| Raji et al., internal algorithmic auditing framework [R18] | Paper | Not checked | SMACTR: five stages (Scoping, Mapping, Artifact Collection, Testing, Reflection), each with named artifacts (for example ethical review, stakeholder map, design checklist, datasheets and model cards, FMEA, remediation plan, design history file, audit summary report); the design history file is meant to let auditors reconstruct key decisions [R18, Sec 4 read in full]. Scoping clarifies intended impact and begins risk analysis, Mapping records who contributed (an accountability trace) and starts the FMEA, Artifact Collection inventories documentation with a design checklist, Testing is ordered by FMEA risk and uses likelihood and severity to rank risks, Reflection produces a remediation plan that needs acceptable-performance thresholds | Process framework, not a runtime decision trace |
| Mitchell et al., Model Cards [R19] | Paper | Not checked | Documentation format for model reporting | Describes models, not individual decisions |
| Langfuse [R7] | Open-source platform | MIT (outside `ee/`) | Tracing, evaluation, datasets | No evidence graph, policy or outcome attribution (see ai-observability.md) |
| Arize Phoenix [R8] | Source-available platform | Elastic License 2.0 | Tracing, experiments, evaluation | Same |
| OpenTelemetry GenAI conventions [R10] | Specification | Apache-2.0 | Naming for GenAI spans and metrics (status Development) | No decision-level fields |

R19, R1 (including the Core tables) and R18 were read in full text. Paper licenses were not checked.

### Gap analysis
| Mandatory component | Covered by existing work? | Our contribution |
|---|---|---|
| Decision Engine | Not in these sources | Hybrid LLM plus deterministic pipeline with abstention |
| Evidence Graph | PROV gives a vocabulary (see evidence-provenance.md) | Domain graph with reliability metadata |
| Confidence Mechanism | Calibration literature (see confidence-calibration.md) | Transparent component confidence, recalibrated per bucket |
| Audit Trail | Observability tools record LLM calls; frameworks describe audit process | Decision-level trace with evidence, conflicts, policy results, outcome |
| Outcome Feedback | Calibration metrics | Stored outcomes, comparison, recalibration |
| Error Attribution | Not found in these sources | Replay-based attribution categories |
The "not found" entries mean not found in the sources reviewed here, not that none exist.

## Component mapping
Decision Engine (policy rules), Audit Trail (policy results), plus positioning for all six components.

## Added from full reading (Issue #31)
- The NIST AI RMF Playbook [R35] is voluntary and says it is not a checklist; its suggested actions for Govern, Map, Measure and Manage were read in full. Relevant suggestions: document metrics that were considered but not used and risks that are not measured with a reason (Measure 1.1); keep audit logs and override statistics (Measure 2.8); compare against simpler models and a human baseline (Measure 3.1); feed appeals and feedback into evaluation (Measure 3.3); keep an inventory with questions such as when a model was last refreshed (Govern 1.6); preserve predictions and explanations when decommissioning (Govern 1.7); document go and no-go decisions by accountable parties (Measure 2.8). None of these claims that a product implements them; they are practices we can cite for design choices.
- Model Cards [R19] document a model, not a decision; they list out-of-scope use and decision thresholds, which we reuse as fields.
