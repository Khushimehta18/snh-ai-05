# LLM-assisted Field Extraction

Added in Issue #83 (`backend/app/evidence/extract.py`). Requirement FR18: every model output is schema validated and records provider, model and prompt version.

## What it does
`extract_evidence(db, provider, evidence_id)` sends the free text of one evidence item to the configured provider and stores the answer as an **interpretation**: `income`, `employer`, `period` and `contains_instructions_to_the_reader`, with provider, model, prompt version and whether the answer came from the recorded fallback. The text goes through `wrap_untrusted` (see `untrusted-evidence.md`) and the prompt `extract-evidence-v1` tells the model the block is data.

## What it does not do
- An interpretation is never verified evidence. The evidence row, its content and its status are not touched (tested).
- Nothing decides from it. Comparing an interpretation with the structured content, and judging conflicts, belong to Phase 6.
- The model never sees the other documents, the stated income or any decision.

## Failures
A provider error, output that does not match the schema, or an input with no recording stores nothing and returns the error. It is logged with the error type and message but not the evidence text. Retry with backoff (up to three attempts) and the fall back to recorded output come from the LLM layer from Phase 3; a fallback answer is stored with `fell_back` true.

## Recorded fixtures
`backend/tests/fixtures/recorded_evidence_extractions.json` holds real `gemini-3.5-flash-lite` answers for the six distinct documents of the core scenarios S1 to S5, recorded on 2026-12-05 by `scripts/record_extractions.py` (6 calls, one transient server error retried; synthetic text only). Tests use these with the recorded provider, so they need no key and no network. All six recorded answers match the facts planted in the text (measured on these six only, which says nothing about accuracy in general; Issue #85 measures more). The fixture key includes the wrapped text and the prompt version, so a changed prompt needs a new recording.

## Not in this Issue
No endpoint triggers extraction yet; it is a module, used by the evaluation (#85) and the graph read (#84 shows stored interpretations).
