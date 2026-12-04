# Outcome Feedback and Error Attribution

Phase 1 research for Issue #10. Sources accessed 2026-12-04.

## Question
How should actual outcomes be collected, compared with predictions and attributed to causes, without blindly changing the model?

## Auditing context
Raji et al. propose an internal auditing framework applied across the development lifecycle, where each stage yields documents that together form an audit report, and where traced-back sources of emergent issues are a stated difficulty. [R18] This supports keeping decision records, outcomes and attributions as linked documents rather than loose logs.

## Outcome loop (design proposal)
1. A decision record stores the prediction (label and confidence), evidence IDs and calibrator version.
2. An outcome record is added later with the actual result, who or what reported it, and when. Outcomes are append-only; corrections create a new record.
3. Comparison: correct or incorrect per decision, plus the confidence-based metrics in `confidence-calibration.md`.
4. For incorrect decisions, attribution (below) produces a structured error record.
5. Recalibration updates only the confidence mapping, versioned, using outcomes the calibrator has not already been tuned on where possible.

Delayed or missing outcomes are normal; decisions without outcomes stay "pending" and are excluded from metrics, with the exclusion count reported.

## Error attribution categories (proposal)
| Category | Meaning | Check |
|---|---|---|
| `evidence_missing` | Needed evidence never retrieved | Required-field checklist vs retrieved evidence |
| `evidence_wrong_or_stale` | Evidence was incorrect or out of date | Outcome-time facts vs evidence content and date |
| `conflict_undetected` | Contradiction existed but was not flagged | Replay conflict detection with corrected labels |
| `policy_rule_error` | Rule gave the wrong verdict | Replay rule with the actual facts |
| `model_judgment` | Model interpretation was wrong while inputs were right | Inputs correct, deterministic parts correct, model output differs from outcome |
| `calibration_error` | Decision correct class but confidence too high or low | Reliability table |
| `outcome_unreliable` | Outcome label itself is doubtful | Manual flag |
Attribution method: replay the deterministic stages of the stored trace with corrected inputs and see which change flips the decision. Replay is only possible because the audit trail stores inputs, evidence references and rule versions. Categories can overlap; an error record lists a primary and optional secondary cause.

## Constraints
- No automatic model weight updates (project rule). Only the confidence calibrator and, after human review, rule thresholds change.
- Feedback on seeded demo outcomes is labeled simulated and kept apart from real records.

## Component mapping
Outcome Feedback, Error Attribution (primary); Confidence Mechanism (recalibration); Audit Trail (replay inputs).

## Added from full reading (Issue #31)
- OpenInference writes later feedback as a new record linked to the original span instead of editing it, because ended spans are immutable; feedback has a name, optional score, label and explanation, and a judge kind of human, LLM or code [R36]. Our outcome record follows this: append-only, linked to the decision id, with the source of the label (human or code) stored.
- NIST Playbook suggests measuring how often a system's output is overridden and feeding that back, and maintaining a database of reported errors, near-misses and incidents with date, count, severity and response [R35, Measure 4.2 and Manage 4.3].
- Pohle shows why outcome-based evaluation needs both a calibration term and an information term, and that significance testing for those terms is unresolved [R22]; see `confidence-calibration.md`.
