# Submission details

Text to paste into the hackathon form, and the steps only the contributor can do. The form itself is not recorded in this repository, so its fields, length limits and file rules are **unknown**: check them against the form and shorten where needed.

## Fields

**Project title:** TrustChain AI

**Problem statement ID:** SNH-AI-05

**Track:** AI

**Tagline:** Every decision keeps its receipts.

**Short description:**
TrustChain AI is a self-auditing decision engine. For each loan application it records the evidence, conflicts, missing information, policy results, confidence, decision and later outcome in a tamper-evident audit trail. Prototype on synthetic data.

**Problem:**
AI systems give answers, but it is hard to judge how much a specific decision can be trusted. A decision that cannot be inspected cannot be corrected.

**Solution:**
Documents are stored with their source and a content hash, verified by deterministic checks and linked in an evidence graph. Detectors find income conflicts, stale and duplicate documents. Versioned rules decide APPROVE, REJECT or REFER (send to a person). Confidence is built from reliability, coverage, freshness and consistency. Every stage is written to a hash-chained audit trail that can be replayed and exported. When an outcome arrives later, confidence is recalibrated and a wrong decision is attributed to a cause by replaying it with corrected inputs.

**Components:** Decision Engine, Evidence Graph, Confidence Mechanism, Audit Trail, Outcome Feedback, Error Attribution.

**Technology:** Python 3.14, FastAPI, Pydantic, SQLite; React, TypeScript, Vite; a provider-agnostic language model interface (recorded responses and Google Gemini).

**Use of AI in the product:**
A language model can extract fields from document text and draft an explanation of a decision. Its output is schema-validated and stored apart from evidence and decisions, and it never decides. These two steps are built and tested with recorded answers but are not yet called by the running API or web app.

**Results (all simulated on synthetic data unless marked measured):**
- Decision engine agreed with an independent calculation on 310 of 310 applications on each of two seeds; both use the same proposed thresholds.
- Measured: 144 prompt-injection runs gave the same decision as clean runs; the phrase flag itself caught only 4 of 16 phrasings.
- Measured: submit, verify and decide took a median of 97.6 ms (p95 113.1 ms) over 200 runs on one laptop.
- Calibration improved on the evidence score but did not beat a constant base-rate forecast.

**Limitations:**
Synthetic data and simulated outcomes only; no accuracy or fairness claim about real lending. Thresholds are proposals. Income overstated consistently in all documents is approved. Tamper evidence does not prove a decision right. Not production ready.

**Future work:**
Connect the model steps to the API and web view, add model-judged contradiction detection, review thresholds with a domain expert, evaluate on real consented outcomes, add accounts, TLS and an external audit anchor.

**Repository:** https://github.com/Khushimehta18/snh-ai-05

**How to run:** see "Installation" and "Running the application" in `README.md`. No API key is needed.

**Team:** Khushi Mehta (GitHub `Khushimehta18`), sole contributor.

**AI assistance disclosure:**
Claude Code was used as an AI-assisted development tool during this project. It supported activities such as technical research assistance, code implementation, debugging, documentation preparation and development workflow support. Implementation decisions, generated outputs, test results and deliverables were reviewed and verified by the project contributor.

## Files
| Item | Where | State |
|---|---|---|
| Presentation | `TrustChain-AI.pptx` | ready; hackathon template not applied |
| Demo script | `demo-script.md` | ready; timing not rehearsed |
| Demo video | not in the repository | **to record** |
| Screenshots | `screenshots/` | ready |
| API reference, database schema | `api-reference.md`, `database-schema.md` | ready |
| Browser check | `browser-check.md` | ready |

## Checklist for the contributor (deadline 8 December 2026)
The time of day and time zone of the deadline are not recorded here: check them first.

- [ ] Open the submission form and note any required field or limit not covered above.
- [ ] Review the slides; apply the hackathon template if one is required. The AI disclosure on the slides and above says you reviewed the work, so review it before submitting.
- [ ] Rehearse with `demo-script.md` and a timer, then record the video (at most 5 minutes) and watch it once.
- [ ] Upload the video where the form asks and check the link from a signed-out browser.
- [ ] Review the proposed thresholds, or keep describing them as unreviewed.
- [ ] Decide whether to add a `LICENSE` file; the repository is public and has none.
- [ ] Submit the form and keep the confirmation.
