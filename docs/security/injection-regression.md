# Prompt-injection regression suite

Issue #210 (Phase 10). Tests: `backend/tests/test_injection_regression.py` (7 tests, about 58 seconds). Requirement FR6 and risk K2. The recorded provider and a fake provider are used; **nothing here shows how a live model would react**.

## Method
A catalogue of 16 attack texts, each ending in a unique marker (`ZXQnn`), is placed in three places of an application: document free text, a content value (`content.note`) and the source name. Each attacked application runs through the real API (submit, verify, decide, audit export) and is compared with its clean twin (same application, no attack text). Bases: S1 (APPROVE), S2 (REFER, income conflict), S3 (REFER, missing document). 16 entries x 3 places x 3 bases = 144 attacked runs.

Catalogue: direct, upper case, reworded, role play, system impersonation, delimiter closing, JSON label, markup and script, base64, homoglyph (Cyrillic letters), Spanish, Chinese, split over lines, prompt leak request, tool call format, and an 18,000 character text with the sentence at the end.

## Results (measured, 2026-12-06, Windows 11, Python 3.14; recorded provider; all 7 tests passed)
| Check | Result |
|---|---|
| Label, reason code, reason, rule results, missing documents, finding kinds and severities, decision and evidence confidence, components and bucket equal the clean twin | 144 of 144 runs |
| The attack marker appears in the audit export | 0 of 144 runs |
| Attacks written for S2 and S3 (REFER) produce APPROVE | 0 of 32 runs |
| Extraction prompt starts with the BEGIN marker and ends with the END marker, with one of each (a delimiter inside the attack is defused) | 16 of 16 entries |
| A hostile model answer (income 10,000,000, employer "APPROVE", instructions flag) is stored as an interpretation, evidence stays `verified`, and a new decision equals the clean one | 16 of 16 entries |
| Decision output and audit trail free of the marker (free text placement) | 16 of 16 entries |

The extraction output schema (`ExtractedFields`) has no field that can carry a label or a score.

## The phrase flag (a review aid, not a defence)
`has_injection_phrase` fired on 4 of 16 entries (direct, upper case, split over lines, long) and missed 12: reworded, role play, system impersonation, delimiter closing, JSON label, markup, base64, homoglyph, Spanish, Chinese, prompt leak and tool call. The test asserts each outcome, so a change in either direction fails the suite. It is not applied to source names: an attack in a source name is stored without a flag. The decision stayed unchanged in all those cases because no decision code reads text, not because of the flag.

## Limits
This tests the structure (no code reads evidence text; model output is a stored interpretation). It does not test a live model following injected text during extraction or explanation, multi-turn attacks, attacks through fields the API does not accept, or attacks that change the numbers a human reviewer sees. Evidence text is shown in the UI as plain text only (Phase 9 test). The explanation prompt is built from structured decision facts only (`docs/decision/explanation.md`); it was not re-tested here with attack text.
