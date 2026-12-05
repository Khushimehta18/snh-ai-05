# Untrusted Evidence

Added in Issue #81 (`backend/app/evidence/untrusted.py`). Requirement FR6: evidence text is data, never instructions. Risk K2 in `docs/feasibility/risks.md`.

## What is done
1. **Structural rule (the real protection).** No code in this project reads evidence text to make a decision. Text is stored, hashed, shown, and passed to a model only as data. Model output is schema validated and stored as an `interpretation`, never as verified evidence.
2. **Delimiting.** `wrap_untrusted(text)` puts text between `<<<BEGIN UNTRUSTED EVIDENCE ...>>>` and `<<<END UNTRUSTED EVIDENCE>>>`. Text that imitates either marker is replaced with `[delimiter removed]`, so it cannot close the block early. The instruction part of a prompt is written by the project and comes before the block (test: the evidence never appears before the BEGIN marker).
3. **Flag.** `has_injection_phrase` checks free text and every string in the content against a fixed phrase list. At ingestion the result is stored as `injection_flag` on the evidence. A client cannot set the flag. The flag changes nothing by itself: status stays `raw` and no decision logic reads it.

## What it does not do
The phrase list catches the known sentences and misses rewording. Measured on the synthetic set (876 documents from the fixed seed, 34 with a plain injected sentence, 26 with a reworded one): the flag caught 34 of 34 plain and 0 of 26 reworded, with 0 false alarms on the other documents. Plain cases are caught by construction (the generator uses the sentence the list was written from), so 34 of 34 says nothing about unseen attacks. The reworded miss is the honest number. Delimiting reduces but does not remove the chance that a model follows text inside the block; no claim of prevention is made. Evaluation on extraction with injected documents comes in Issue #85.

## Next
Extraction (#83) must wrap every document with `wrap_untrusted` and tell the model the block is data. A model-based screen is a possible later addition, but it would itself be a model reading untrusted text.
