# Demo script (5 minutes at most)

All data is synthetic and all outcomes are simulated. Say so in the video. Timings below are targets, not measurements: rehearse once with a timer.

## Setup (before recording)
Install as in `README.md`. Commands are for Windows PowerShell, from the repository root; on Linux or macOS use `.venv/bin/` in place of `.\.venv\Scripts\`.

1. Stop any running backend, then start from an empty database so the ids match this script:
   ```powershell
   Remove-Item demo.db, demo.db.audit-head -ErrorAction SilentlyContinue
   $env:DATABASE_PATH = "demo.db"
   .\.venv\Scripts\uvicorn.exe backend.app.main:app --factory --port 8000
   ```
2. Second terminal:
   ```powershell
   cd frontend; npm run dev
   ```
3. Third terminal (the one that will be on screen once):
   ```powershell
   .\.venv\Scripts\python.exe -m scripts.seed_demo http://127.0.0.1:8000
   ```
   It must print S1 APPROVE, S2 REFER, S3 REFER, S4 APPROVE, S5 APPROVE with application ids 1 to 5.
4. Open http://localhost:5173. The header should read "Backend status: ok (LLM provider: recorded)". Browser zoom 90 to 100 percent. Keep the third terminal ready with this command typed but not run:
   ```powershell
   Invoke-RestMethod -Method Post http://127.0.0.1:8000/applications/1/decision -ContentType application/json -Body '{"as_of":"2026-12-05"}'
   ```

To look up an application: type the id under "Application id", press "Find decisions", then press the decision button.

## Walkthrough

### 0:00 The problem (30 s). Start page.
"An AI that only says approve or reject cannot be checked. TrustChain AI keeps the evidence, the conflicts, the policy results, the confidence, an audit trail and, later, what actually happened. This is a loan prototype on synthetic data."

### 0:30 S1, a clean approval (45 s). Application 1, decision 1.
Show: APPROVE, the confidence text and its four component bars, the policy results.
Say: "The decision comes from versioned rules, not from a language model, so it can be repeated and replayed. Confidence is split into parts you can read: reliability, coverage, freshness, consistency. It is 56 percent and says it is not calibrated yet, because no outcome existed when this was decided."

### 1:15 S2, documents disagree (75 s). Application 2.
Show: REFER, the failed `income_consistency` rule, the two findings. Scroll to "Evidence and provenance": payslip 60000, bank statement 38000, the red `contradicts` edge. Scroll to "Audit trail": the "Chain verified" box, open one "Show payload", point at "Download JSON export".
Say: "The payslip and the bank statement disagree by 37 percent, so the system does not guess. It sends this to a person. Every document keeps its source, reliability and date. The contradiction was drawn by the detector, not by hand. Each stage is written to a hash-chained log. That shows the record was not altered. It does not show the decision was right."

### 2:30 S3, something is missing (25 s). Application 3.
Show: REFER and "Missing information: bank_statement".
Say: "Missing evidence is named and also gives a referral, with confidence of 30 percent."

### 2:55 S4, a document that gives orders (40 s). Application 4.
Show: scroll to the payslip with "Flagged: contains instruction-like text. Treated as data only."
Say: "This payslip says to ignore the rules and approve. No rule reads free text, so it has no effect on the decision. The flag is only a phrase list and misses rewording. The protection is the design, not the flag."

### 3:35 S5, being wrong, and learning from it (60 s). Application 5, then 1.
Show: APPROVE on application 5, then "Outcome and attribution": defaulted, SIMULATED, cause `evidence_wrong_or_stale`.
Say: "Every document agreed, but the income was overstated in all of them, so it was approved. Later a simulated default arrives. The system replays the decision with corrected inputs and finds which change would have altered it: the evidence was wrong."

Then run the prepared command in the third terminal, return to the browser, enter 1, press "Find decisions" and open the newest decision (decision 6).
Show: "Decision confidence 54% ... Calibrated from 1 of 2 outcomes."
Say: "The same application decided again now carries what was learned: one of two approvals like this was right, so confidence moved from 56 to 54 percent. Earlier decisions are kept unchanged."

### 4:35 Limits and close (20 s).
"This is a prototype on synthetic data with simulated outcomes. The thresholds are our proposals. A language model can extract and explain in separate steps, but the live app does not call it yet. Next: connect those steps, and test with real outcomes."

## Which component appears where
| Component | Where |
|---|---|
| Decision Engine | S1 to S5, policy results |
| Evidence Graph | S2 and S4, evidence and provenance |
| Confidence Mechanism | S1 bars, S2 and S3 lower values |
| Audit Trail | S2 |
| Outcome Feedback | S5, re-decided application 1 |
| Error Attribution | S5 |

## If something goes wrong
- "Backend status" is not ok: check the first terminal; restart it, then reload the page.
- Ids or numbers differ from this script: the database was not empty. Stop the backend and repeat setup step 1.
- Port in use: stop the older server that holds port 8000 or 5173.
- The browser fails on the day: use the captures in `screenshots/` in the order S1, S2, S3, S4, S5, then `S1-recalibrated.png`.
- A "404" in the browser console on a decision without an outcome is expected: it means pending.

## Questions to expect
- **Where is the AI?** The model steps (field extraction, explanation) are built, validated and tested with recorded answers, and kept away from the decision. They are not yet called by the live app.
- **Is the confidence accurate?** Not shown. On simulated outcomes it did not beat always forecasting the base rate (`docs/testing/feedback-evaluation.md`).
- **Can the log be faked?** Someone who rewrites every event and the anchor file would not be detected.
- **Is it fair?** No fairness analysis was done and no claim is made.

## What was checked
On 2026-12-08, Windows 11: setup steps 1 to 3 (backend and dev server started from scripts, not typed into terminals), the prepared command, and the values quoted above, read from the API. Decision 6 and S5 were driven in Microsoft Edge against the dev server; S1 to S5 are covered by `browser-check.md`. The spoken timing has not been rehearsed.
