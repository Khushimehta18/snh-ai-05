# Phase Gates

## Chain
```mermaid
flowchart TD
    P0[0 Discovery] --> P1[1 Research] --> P2[2 Feasibility] --> P3[3 Foundation]
    P3 --> P4[4 Evidence] --> P5[5 Decision Engine] --> P6[6 Confidence]
    P6 --> P7[7 Audit Trail] --> P8[8 Feedback] --> P9[9 Frontend] --> P10[10 Validation] --> P11[11 Submission]
```
Phase 3 is the mandatory foundation gate.

## Documented vs verified completion
`docs/phases/phase-status.json` and the roadmap record documented completion. GitHub-verified completion (closed Issues, merged PRs, passing checks) is authoritative. A docs edit alone never unlocks a later phase.

## Enforcement (planned in Issues #3 and #4)
```mermaid
flowchart TD
    A[PR opened] --> B{Targets main?}
    B -- no --> F[fail]
    B -- yes --> C{Closes a valid Issue?}
    C -- no --> F
    C -- yes --> D{Title, label, milestone agree on phase?}
    D -- no --> F
    D -- yes --> E{Predecessor phase Issues closed and PRs merged?}
    E -- no --> F
    E -- yes --> G{CI green and API readable?}
    G -- no --> F
    G -- yes --> H[pass]
```
Any unverifiable condition fails. Implementation: `scripts/phase_gate.py` run by `.github/workflows/phase-gate.yml` (job `phase-gate`), with CI in job `ci`. The workflow uses the `pull_request` trigger, runs the script checked out from `main`, and reads the manifest from `main` through the API. A PR that edits the gate workflow file itself could change its own gate; with a single contributor this is accepted and documented as a limitation. Predecessor phases (transitively) must be marked complete in the manifest and each required Issue must be closed as completed with a merged PR referencing it. The gate waits up to 15 minutes for `ci`. Test results: `docs/testing/phase-gate-tests.md`.

## Ruleset on `main`
Ruleset `protect-main` (id 28768531, enforcement active, no bypass actors) was created on 2026-12-04 and read back with `gh api repos/Khushimehta18/snh-ai-05/rules/branches/main`. Rules: block deletion, block non-fast-forward (force push), require a pull request, require status checks `ci` and `phase-gate`. Required approvals are 0 because there is a single contributor and no second eligible reviewer. The definition is stored in `main-ruleset.json`.

Limitations: the required checks only gate merges through the API or UI; the repository owner can edit or remove the ruleset. The gate trusts the manifest on `main` and re-verifies it through the API, but phase membership of required Issues is still defined by that manifest.
