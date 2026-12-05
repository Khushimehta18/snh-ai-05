# Policy Rules

Added in Issue #100 (`backend/app/policy/`). Requirement FR2: rules are versioned configuration and every rule result is stored. Decision D5 in `docs/feasibility/technology-decisions.md`: typed Python functions in a registry, with OPA or Cedar deferred.

## Thresholds are proposals
`backend/app/policy/rules_v1.json` carries `"status": "proposal pending contributor review"`. The values are a judgment by the project, not measured and not from any lender. AGENTS.md says thresholds change only after human review, so nothing downstream may describe them as reviewed until the contributor has done so and the status in the file is changed with a new version.

| Rule | Kind | Passes when | Proposed value |
|---|---|---|---|
| `required_documents` | completeness | no required document is missing from the verified evidence | payslip, bank statement, identity document |
| `loan_to_income` | hard | requested amount divided by stated income is at most the limit | 0.5 |
| `min_income` | hard | stated income is at least the minimum | 30000 |

A failed `hard` rule means REJECT. A failed `completeness` rule means REFER, because a person must look at missing evidence. `not_applicable` exists as an outcome for a rule that cannot be applied; no current rule returns it, and the pipeline treats it as REFER (Issue #102).

## How it works
- `load_config` reads and validates the JSON (unknown keys, empty values, non-positive limits and duplicate documents are refused with a `PolicyConfigError`). The rules version stored with every result is the `version` in the file.
- Each rule is a plain function from a `RuleInput` (stated income, requested amount, missing document types) and the config to a `RuleResult` carrying the inputs it used and a plain explanation. The registry lists them in order and `evaluate_all` returns every result.
- Rules see numbers and document type names only. They never see evidence text.

## Limits
The rules use the applicant's stated income. Cross-checking it against bank statements, stale documents and duplicates are Phase 6, so a rule pass says nothing about whether the stated income is true.

## Changing a threshold
Edit the file, give it a new `version`, and say in the pull request who reviewed the change. Old decisions keep the version they were made under.
