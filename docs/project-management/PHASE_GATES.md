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
Any unverifiable condition fails. Status: workflows are not yet implemented, so gating is not enforced. Required status checks on `main` are configured in Issue #4 only after the workflows exist.
