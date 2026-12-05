# Changelog

All notable changes are recorded here.

## Unreleased
- Repository bootstrap, project instructions, documentation structure, phase manifest.
- Phase gate and issue labeling scripts, tests and workflows.
- Ruleset `protect-main` requiring PRs and the `ci` and `phase-gate` checks.
- Phase 0 completion record.
- Phase 1 research documents (explainable AI, observability, provenance, conflicts, calibration, feedback, policy engines, existing solutions).
- Phase 1 completion record.
- Phase 2 research deepening (Issue #25): reading notes from full-text reading, corrected MultiNLI figures, confirmed licenses (Phoenix ELv2; OTel GenAI and OpenInference Apache-2.0), expanded calibration and explainability findings, sources R25 to R28.
- Follow-up research (Issue #27): Naeini 2015, Murphy 1973 abstract, NIST Core, PROV-O Starting Point terms, SMACTR stages, OTel Recording Errors, R2 metadata; sources R29 to R32.
- Remaining partly read sources read to the end (Issue #31): LIME, SHAP, Turpin, MultiNLI, Pohle, Model Cards, Naeini, NIST Playbook, OpenInference specification, Phoenix and LangSmith architecture; sources R35 to R37; MultiNLI negation finding restored with numbers.
- Primary-source reading (Issue #29): Brier 1950, Murphy 1973, Zadrozny and Elkan 2002, Platt 1999 read in full; NIST Core tables, PROV-O Sec 3.2 and 3.3, SMACTR stages, OTel Recording Errors completed; sources R33 and R34.
- Appendices and vendor pages read (Issue #33): Turpin Appendix A to B, F to G, Pohle Appendix B to D, Phoenix self-hosting pages, OpenInference attribute tables; remaining unread parts named in reading-notes.
- Phoenix, LangSmith and appendix pages read (Issue #35): remaining Phoenix self-hosting pages, LangSmith cloud and operations pages, Turpin Appendix C to E and H, Model Cards references, OpenInference vendor comparison, NIST Playbook audit log and FAQ; unread parts named in reading-notes.
- SHAP supplement and Platt 1999 reference list read (Issue #37); remaining unread parts named in reading-notes.
- Read remaining LangSmith pages, NIST Playbook reference lists and Turpin prompt tables (Issue #39); unread parts named in reading-notes.
- Read Kroll and Cobbe, Lee and Singh in full (Issue #41); reference lists and arXiv licences not checked.
- Read the cut-off tails of the LangSmith pages (Issue #43); collapsed and tabbed content still unread.
- Read the full Platt 1999 PDF and hidden LangSmith tabs and accordions (Issue #45).
- Added MVP scope and requirements for the loan demo (Issue #47).
- Chose the technology stack and recorded decisions, including Gemini free tier as primary LLM provider (Issue #49).
- Recorded feasibility risks and a schedule check against the 2026-12-06 deadline (Issue #51).
- Ran feasibility spikes on the chosen stack and corrected decisions and risks (Issue #53).
- Defined synthetic data and evaluation plan (Issue #55).
- Recorded Phase 2 completion (Issue #56).
- Opened the Phase 3 Foundation Issues #59 to #66.
- Added the backend skeleton: health endpoint, validated settings, structured logging, error convention, pinned dependencies (Issue #59).
- Added SQLite connection helper, ordered migration runner and append-only guard (Issue #60).
- Added the provider-agnostic LLM interface with recorded and Gemini providers, retry, timeout and fallback (Issue #61).
- Added the React frontend skeleton with a backend health page, tests and pinned dependencies (Issue #62).
- Added ruff, mypy, a local check script and CI steps for the backend and frontend (Issue #63).
- Closed the open Phase 2 verification items: live server, httpx2 pin, Gemini limits and terms, second latency session (Issue #64).
- Documented setup, configuration, running and testing; fixed 404 and 405 responses to use the common error shape (Issue #65).
- Recorded Phase 3 completion (Issue #66).
- Opened the Phase 4 Evidence Issues #77 to #87 and added the evidence data model: migration, typed records, append-only guards and PROV mapping (Issue #77).
- Added the evidence repository: canonical content hash, transactional writes, status history, interpretations and edges (Issue #78).
- Added the seeded synthetic data generator with planted labels, a stored fixture of 300 applications and notes (Issue #79).
- Added the application and evidence ingestion API with atomic storage, a source reliability proposal table and startup migrations (Issue #80).
- Added untrusted evidence handling: delimiting of evidence text for models and a stored phrase-list injection flag with its measured limit (Issue #81).
- Added deterministic evidence verification (raw to verified or rejected with reason and actor), the verify endpoint, and reliability in evidence reads (Issue #82).
- Added LLM-assisted field extraction stored as model interpretations, the versioned prompt extract-evidence-v1, and recorded Gemini answers for the core scenarios (Issue #83).
- Added evidence edge storage endpoint and the evidence graph read endpoint (Issue #84).
- Added the evidence evaluation script and report: injection flag miss rate, ingestion failures and live Gemini extraction accuracy against a regex baseline on synthetic data (Issue #85).
- Documented the evidence engine: diagram, README sections, test notes (Issue #86).
- Recorded Phase 4 completion (Issue #87).
- Opened the Phase 5 Decision Engine Issues #99 to #108 and added the decision data model: migration, typed records and append-only guards (Issue #99).
- Added the policy rule registry and versioned configuration: loan-to-income, minimum income and required documents, with thresholds marked as proposals pending review (Issue #100).
