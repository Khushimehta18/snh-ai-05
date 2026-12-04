# Issue Workflow

## Naming
`[Phase X] Descriptive task title`. Never create an Issue without the prefix.

## Template sections
Context, Objective, Scope, Proposed implementation, Dependencies, Blockers, Acceptance criteria (checklist), Deliverables, Testing, Documentation, Related Issues.

## Required metadata
- Assignee: `Khushimehta18` (single contributor).
- Labels: one phase, one type, one priority, area where relevant (see `LABEL_TAXONOMY.md`).
- Milestone matching the phase.
- Dependencies as native GitHub blocked-by links, mirrored in `docs/phases/phase-status.json`.

## Lifecycle
```mermaid
flowchart LR
    I[Issue] --> B[Branch]
    B --> C[Commits]
    C --> P[Pull request]
    P --> K[CI and phase gate]
    K --> R[Review by Khushi]
    R --> M[Merge to main]
    M --> X[Issue closed]
```
