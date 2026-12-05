# Decision Integration and rules-v2

Added in Issue #122 (`backend/app/policy/rules_v2.json`, `backend/app/policy/rules.py`, `backend/app/decision/pipeline.py`, `backend/app/decision/prepare.py`). Requirement FR3: REFER is mandatory when a high-impact conflict is unresolved or required evidence is missing; NFR3: the same stored input, as-of date and rules version give the same decision.

## What changed
- `rules-v2` is a new rules version. `rules_v1.json` and the three Phase 5 rules are unchanged, and a config without the two new settings runs exactly the Phase 5 rules, so old decisions replay. The config chooses the rules (`rules_for`).
- `prepare_input` assembles the input and, for a v2 config, attaches the findings from the detectors (conflict, stale, duplicate) as structured data. The pipeline stays a pure function; the snapshot records the findings used (kind, severity, evidence ids).
- Two rules were added: `document_freshness` (fails when a required document has a stale finding) and `income_consistency` (fails when a high-severity finding exists).

## Precedence, highest first
1. a required document is missing: REFER, `missing_evidence`;
2. a required document is stale: REFER, `stale_evidence`;
3. an unresolved high-impact conflict: REFER, `unresolved_conflict` (even when a hard rule also fails; the failed rule is still reported);
4. a rule that cannot be applied: REFER, `rule_not_applicable`;
5. a failed hard rule: REJECT, `hard_rule_failed`;
6. otherwise APPROVE, `all_rules_passed`.

Low-severity findings (employer mismatch, duplicates, a single stale document that is not required) do not force REFER; they will lower the evidence confidence (Issue #123).

## Thresholds are proposals
`rules_v2.json` carries `"status": "proposal pending contributor review"`. The first three values are unchanged from v1; `income_tolerance` (0.10) and `max_document_age_days` (90) are judgment, taken from the Phase 2 spike, not measured and not from any lender. Change them only with a new rules version.

## Measured (unit tests and a one-off run on synthetic data, as-of 2026-12-05)
- On the same stored input, S2 is APPROVE under `rules-v1` and REFER (`unresolved_conflict`) under `rules-v2`. S1, S4 and S5 are APPROVE, S3 is REFER (`missing_evidence`).
- A required document that is 135 days old at the as-of date gives REFER with `stale_evidence`.
- Over the synthetic set, 91 of the 172 Phase 5 approvals (seed 20261205, 310 applications) and 93 of 161 (seed 7) become REFER under v2 (simulated data, one run; the full evaluation is Issue #128).
- Every planted missing, conflict or stale case in the first 125 generated applications is REFER under v2.

## Limits
- S5 (income overstated consistently everywhere) is still approved: no comparison can see it.
- The hard rules still use the stated income, which the findings only check against documents.
- Explanations were recorded for v1 decision texts only; v2 decisions list more rules, so their explanations were not recorded (explanations are not exposed by the API).
