# Problem Analysis and Conflict Detection

Phase 1 research for Issue #8. Sources accessed 2026-12-04.

## Problem restated
The engine must emit a decision together with its evidence, provenance, conflicts, missing information, uncertainty and policy results, then compare predictions with outcomes and update confidence. The eight core requirements are: identify evidence, track provenance, detect conflicts, estimate confidence, identify missing information, generate a machine-readable trace, compare outcomes, update future confidence.

## Conflict taxonomy and detection approach
| Conflict type | Example | Detection approach | Deterministic or model |
|---|---|---|---|
| Inconsistent values | Two documents give different income for the same person and period | Compare normalized structured fields with tolerance | Deterministic |
| Temporal inconsistency | A document dated after the event it describes | Compare dates and ordering rules | Deterministic |
| Stale source | Evidence older than a per-type freshness limit | Age against policy threshold | Deterministic |
| Duplicate evidence | Same content from two sources counted twice | Content hash, then near-duplicate similarity | Deterministic first, model optional |
| Incomplete evidence | A required field has no supporting evidence | Required-field checklist from policy | Deterministic |
| Contradictory claims | One text says approved, another says rejected | Natural language inference between claim pairs | Model-assisted |
The table is a proposal derived from the project requirements.

## Natural language inference for contradictory claims
NLI classifies a sentence pair as entailment, contradiction or neutral. MultiNLI (Williams, Nangia, Bowman) has 392,702 training, 20,000 development and 20,000 test pairs across ten genres. Only 58.2 percent of validated pairs had unanimous labels and individual labels matched the gold label 88.7 percent of the time; 2017 baselines reached about 72 percent. [R20, read in full except references] Sec 4.3 reports that negation appears in 31 percent of MultiNLI dev pairs (5 percent in SNLI) and that the most frequent label in that subset is contradiction (48 percent), so negation is a weak cue for contradiction; the baselines scored slightly higher on negation, which the authors say suggests they may be tracking it as a predictor. Baselines scored about 15 percent lower on MultiNLI than on SNLI and below average on discourse markers such as despite and however. Sec 4.1 notes that the label of a pair can depend on whether two mentions are assumed to refer to the same entity (their boat example is contradiction or neutral depending on that choice). Consequence: a model verdict of "contradiction" is stored as a model interpretation with its score, and high-impact conflicts need either a deterministic confirmation or human review. This is a design decision, not a finding from R20.

## Approach for the MVP
1. Extract claims into structured fields where possible so most conflicts become deterministic comparisons.
2. Use a model-based comparison only for free-text claims, and mark it as model-generated.
3. Every detected conflict becomes a first-class record linked to the evidence IDs involved.

## Limitations
No NLI model was evaluated here. Accuracy on this project's data is unknown and must be measured in Phase 6 and 10.
