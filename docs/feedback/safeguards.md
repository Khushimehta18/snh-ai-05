# Feedback Safeguards

Added in Issue #173 (`backend/tests/test_feedback_safeguards.py`, 11 tests). FR6 (evidence and outcome text is data), AGENTS.md (no automatic model update, no chain-of-thought, nothing committed that is secret). All outcomes are synthetic and simulated, so these tests show that the machinery cannot be steered by text; they say nothing about real calibration or real defaults.

## What the tests show
| Safeguard | Test |
|---|---|
| Append-only | outcome, attribution and calibration rows cannot be updated or deleted |
| No double counting | 35 generated applications, each reported one to four times with random results (repeats and corrections): the bucket totals equal the number of decisions with an outcome and the right count equals the number of newest verdicts that are right; the chain verifies |
| Order does not matter | the same first-result reports applied forward and in reverse give the same final bucket counts |
| Notes cannot steer | the same S5 outcome with and without a note carrying an instruction gives identical calibration rows, attribution rows and audit events, apart from the note hash |
| Injected twins | every injected application of the first 120 generated, and its clean twin, get the same correctness, primary cause and secondary cause for the same simulated outcome |
| The note stays in its place | `source_note` appears only in the model, repository and ingestion modules (stored, then hashed), never in attribution, recalibration, metrics, simulation or summary; the audit builders record only its hash |
| No model access | the feedback package imports no model layer and never reads free text; the only interpretation read is one comparison in the attribution engine that can add a secondary cause |
| Only counts change | policy, calibrator, confidence and outcome-rule files are byte-identical after four decisions with outcomes through the API, and the only files written are the database and the anchor |
| S5 end to end | outcome contradicts the decision; attribution `evidence_wrong_or_stale`; new calibrator version `beta-bernoulli-v1+r1`; the audit stages follow the decision in order; the chain verifies; the original decision still replays as a match; the next S5 reads the new count |
| Wording | the feedback docs and the README lines about outcomes claim nothing about real calibration, and each document says simulated or synthetic |

## Stated limit, asserted by a test
The hash chain covers audit events, not the `outcome` table. Someone with file access who drops the trigger and edits an outcome row is not detected by the chain, although the audit event still holds what was reported. A check comparing the table with the events is not built.

## Limits of the tests
- One seed for the counting and twin tests, not an exhaustive search; concurrent writers are not tested.
- The note and instruction text is one sentence; rewording attacks are not enumerated, but no code path reads the note, which the source check enforces.
- The wording check is a word list and misses paraphrase.
