# Decision Explanation

Added in Issue #104 (`backend/app/decision/explain.py`, migration `0004_decision_explanation.sql`, prompt `explain-decision-v1`). Requirement FR18: model output is schema validated, with provider, model and prompt version recorded. The model drafts words; it never decides.

## What the model sees
Only structured decision facts built from a stored decision: label, reason code and reason, rules version, the missing document types, and each rule's id, outcome and system-written explanation. No evidence text, no free text and no model interpretation of evidence goes in; a test puts a unique marker and the S4 injection sentence into the documents and checks neither reaches the prompt input.

## Output and storage
The answer must match `ExplanationOut` (one `summary` of 1 to 800 characters). It is stored in `decision_explanation`, apart from the decision, with provider, model, prompt version and whether the fallback provider answered. The table is append-only.

A failure (provider error, no recorded answer, output that does not match the schema) is logged without any evidence text and stored as an `error` row. The decision rows are not touched; a test compares them before and after.

## Never read by the rules
Nothing under `backend/app/policy/` or in the decision modules other than `explain.py` refers to the explanation table or module (checked by a test), and a decision made before and after explanations exist is identical.

## Recorded answers
`scripts/record_explanations.py` called `gemini-3.5-flash-lite` three times (measured): the core scenarios S1, S2 and S4 share one decision text, and S3 and S5 have their own. Only structured facts from synthetic applications were sent. Answers are in `backend/tests/fixtures/recorded_explanations.json`; tests use them with the recorded provider and no network. Recording more cases means running the script again with the key in `.env`.

## Limits
- Not exposed through the API yet; a later Issue can add an endpoint that calls `explain_decision`.
- A drafted explanation is not checked for faithfulness to the decision beyond the schema. The recorded answers were read by the author and match the facts, but that is a manual check on three texts, not an evaluation.
- The explanation of an approved S2 will say all rules passed. It does not know the bank income is far below the stated income; conflict detection is Phase 6.
