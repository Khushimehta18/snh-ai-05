# Phase 1 Completion Record

Verified 2026-12-04 against live GitHub state.

| Issue | State | Merged PR | Deliverable |
|---|---|---|---|
| #5 Explainable AI techniques | closed, completed | #19 | docs/research/explainable-ai.md |
| #6 AI observability frameworks | closed, completed | #19 | docs/research/ai-observability.md |
| #7 Evidence provenance | closed, completed | #20 | docs/research/evidence-provenance.md |
| #8 Conflicting evidence detection | closed, completed | #20 | docs/research/problem-analysis.md |
| #9 Confidence calibration | closed, completed | #21 | docs/research/confidence-calibration.md |
| #10 Outcome feedback and error attribution | closed, completed | #21 | docs/research/feedback-and-learning.md |
| #11 Policy engines | closed, completed | #22 | docs/research/existing-solutions.md |
| #12 Existing solutions | closed, completed | #22 | docs/research/existing-solutions.md |
| #23 Record Phase 1 completion | closed by the PR that adds this file | #24 | this file |

Checks: `ci` and `phase-gate` passed on #19 to #22. Gate predecessor verification run against the live API with Phase 1 treated as complete returned no errors for a Phase 2 PR. All research PRs were merged by merge commit.

Limits of the research (details in each document): many sources were read at abstract or search-extract level only, and several license or detail facts are marked "not verified". No models, datasets or costs were evaluated; those belong to Phase 2. No numbers in these documents are measurements.

Phase 2 (feasibility and architecture) is not started. The architecture direction must be reviewed by the contributor before major implementation.

## Addendum: full-text deepening (Issue #25)
The limit above (abstract-level reading) was addressed in Phase 2 Issue #25. Core sources were re-read in full text in a browser; exact depth per source is in `docs/research/reading-notes.md`. Corrections made:
- MultiNLI: replaced the approximate size with exact split sizes and agreement figures; the negation-shortcut claim was not found in the part read and was removed as unverified.
- Phoenix license confirmed as Elastic License 2.0; OTel GenAI conventions and OpenInference confirmed Apache-2.0.
- Calibration: ECE binning (M=15), MCE sensitivity, validation set sizes, histogram binning results and the calibration-resolution point were added from the primary text.
- Explainability: replay test for faithfulness, Turpin bias figures, LIME cost, exact Shapley cost for small evidence sets, NIST what/how/why split.
- Langfuse self-hosting weight, OPA decision-log fields and OTel opt-in content capture added.
Follow-up Issue #27 then read Naeini 2015, the Murphy 1973 abstract, NIST Core prose, PROV-O Starting Point terms, SMACTR stages, OTel Recording Errors and R2 metadata. Brier 1950 has no readable text online, and Platt and isotonic regression are known only through Naeini's descriptions. Remaining gaps are listed at the end of `docs/research/reading-notes.md`.

Issue #29 then read Brier 1950, Murphy 1973, Zadrozny and Elkan 2002 and Platt 1999 in full (PDFs opened by the contributor in the shared browser tab where a bot check blocked access), plus the NIST Core tables, PROV-O Expanded and Qualified terms, SMACTR stage bodies and the full OpenTelemetry Recording Errors page. The Brier scale claim is now verified: his score ranges 0 to 2.

Issue #31 then read to the end the sources that had been read in part: LIME, SHAP Sec 5, Turpin Sec 5 to 7 and appendix analysis, MultiNLI Sec 4, Pohle 2020, Model Cards and Naeini 2015, plus the NIST Playbook, the OpenInference specification (main pages), Phoenix architecture and LangSmith self-hosting architecture. One correction: the MultiNLI negation finding, removed earlier as unverified, is supported by Sec 4.3 and is restored with numbers. Remaining unread parts are listed at the end of `docs/research/reading-notes.md`.

Issue #33 then read the Turpin appendices (A, B, F, G and sample tables 17 to 20), Pohle Appendix B to D, and the Phoenix authentication, privacy, network security, encryption, Docker, Kubernetes and FAQ pages, plus the OpenInference attribute tables. No earlier claim was contradicted. Remaining unread parts are listed at the end of `docs/research/reading-notes.md`.

Issue #35 then read the remaining Phoenix self-hosting pages (deployment, provisioning, email, management, sandbox, migrations, managed-database and the LDAP part of authentication), the LangSmith cloud, Terraform, scale, TTL, blob storage, egress, dependency, ingress, environment-variable and gateway pages, Turpin Appendix C to E and H, the Model Cards reference list, the OpenInference vendor comparison and the NIST Playbook audit log and FAQ. No earlier claim was contradicted. Unread parts are listed at the end of `docs/research/reading-notes.md`.

Issue #37 then read the SHAP supplement (four files supplied by the contributor) and the Platt 1999 reference list. No earlier claim was contradicted. Unread parts are listed at the end of `docs/research/reading-notes.md`.

Issue #39 then read most of the remaining LangSmith self-hosting pages (up to the cut-offs named in reading-notes), the NIST Playbook reference lists and Turpin prompt tables 14 to 17. No earlier claim was contradicted. Unread parts are listed at the end of `docs/research/reading-notes.md`.

Issue #41 then read Kroll (Outlining Traceability) and Cobbe, Lee and Singh (Reviewable Automated Decision-Making) in full, apart from their reference lists. No earlier claim was contradicted. Unread parts are listed at the end of `docs/research/reading-notes.md`.

Issue #43 then read the remaining text of every LangSmith page that had been cut off, the two gateway pages and two unopened pages. Only visible text was read; collapsed accordions and inactive tabs are listed as unread in `docs/research/reading-notes.md`. No earlier claim was contradicted.

Issue #45 then read the full Platt 1999 PDF supplied by the contributor and the collapsed accordions and inactive tabs on the LangSmith pages read in Issues #39 to #43. No earlier claim was contradicted. Unread parts are listed at the end of `docs/research/reading-notes.md`.
