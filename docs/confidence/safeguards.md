# Safeguards: Text and Model Output Cannot Change Findings or Confidence

Added in Issue #127 (`backend/tests/test_confidence_safeguards.py`, 7 tests). Requirement FR6, risk K2. Same approach as Phase 5 for decisions (`docs/phases/phase-5-completion.md`).

## Design
Detection (`backend/app/findings/detect.py`) reads structured `content` fields, timestamps and reliability. Evidence confidence, the calibrator and the metrics read stored metadata, findings and counts. None reads free text or model interpretations, and none imports the model layer. A test checks the source of these modules for model imports and free text access.

## Shown by tests (measured, synthetic data, as-of 2026-12-05)
- 61 of the 310 applications (300 generated with seed 20261205 plus the 5 core scenarios; the other 249 have no injected sentence and are skipped) carry injected text; for each, the application and its clean twin give identical findings and identical evidence confidence (components and value).
- The two injection sentences added to every document of each core scenario change neither findings nor confidence.
- Free text claiming that documents agree, or that confidence is 100 percent, does not remove S2's income finding or change its confidence.
- Free text claiming a mismatch or staleness creates no finding on S1 and does not change its confidence.
- Model interpretations stored for every document, claiming income 999999 and a self-reported confidence of 1.0, change nothing for the core scenarios and 40 generated applications.

## Not shown (limits)
- Structured `content` fields are the input. Instruction text placed inside a field value is treated as a value; a text that mimics a number in a field (a forged figure) is a forged document, which only the cross-checks catch.
- S5 (income overstated consistently everywhere) has no findings and the same confidence as S1: a test records that this is still undetected.
- Real documents would need an extraction step that could be attacked; extraction output is treated as untrusted and verified in Phase 4, which these tests do not exercise with a live model.
- Model-judged contradictions (FR8) are deferred; nothing here covers them.
