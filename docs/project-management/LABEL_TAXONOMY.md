# Label Taxonomy

All labels were created with `gh label create` and verified with `gh label list`. Colors: blue shades for phase, purple for type, red to green for priority, cool neutrals for status, soft distinct tints for area, high-contrast for special labels. Every Issue gets exactly one phase label, one type, one priority, and an area where relevant. GitHub's default labels (bug, documentation, enhancement, etc.) are left in place but not used; prefer the `type:` labels.

Status labels are hints only. Open/closed state and milestones are the source of truth for completion.

| Label | Category | Color | Description / intended use |
|---|---|---|---|
| `phase: 0-discovery` | Phase | `#bfdadc` | Phase 0: repository discovery and audit |
| `phase: 1-research` | Phase | `#a5c8f0` | Phase 1: research |
| `phase: 2-feasibility` | Phase | `#8ab8ec` | Phase 2: feasibility and architecture |
| `phase: 3-foundation` | Phase | `#6ea8e6` | Phase 3: foundation gate |
| `phase: 4-evidence` | Phase | `#5099dd` | Phase 4: evidence ingestion and provenance |
| `phase: 5-decision-engine` | Phase | `#3b8ad2` | Phase 5: AI decision engine |
| `phase: 6-confidence` | Phase | `#2b7ac7` | Phase 6: conflict detection and confidence |
| `phase: 7-audit-trail` | Phase | `#1f6bb8` | Phase 7: audit trail |
| `phase: 8-feedback` | Phase | `#1a5ca8` | Phase 8: outcome feedback and error attribution |
| `phase: 9-frontend` | Phase | `#154f97` | Phase 9: frontend and integration |
| `phase: 10-validation` | Phase | `#0f4286` | Phase 10: testing and security |
| `phase: 11-submission` | Phase | `#0a3573` | Phase 11: final submission |
| `type: research` | Type | `#d4c5f9` | Investigation and source review |
| `type: feature` | Type | `#b392f0` | New functionality |
| `type: bug` | Type | `#9a6fe0` | Defect in existing behavior |
| `type: documentation` | Type | `#8250df` | Documentation work |
| `type: testing` | Type | `#6f42c1` | Tests and validation |
| `type: infrastructure` | Type | `#5a32a3` | CI, tooling, environments |
| `type: architecture` | Type | `#4c2889` | Design and technology decisions |
| `type: maintenance` | Type | `#3c1e70` | Refactoring and upkeep |
| `type: security` | Type | `#2e1760` | Security work |
| `priority: critical` | Priority | `#b60205` | Blocks the hackathon deliverable |
| `priority: high` | Priority | `#e99695` | Needed for the MVP |
| `priority: medium` | Priority | `#fbca04` | Important but not blocking |
| `priority: low` | Priority | `#0e8a16` | Nice to have |
| `status: triage` | Status | `#ededed` | Not yet reviewed |
| `status: in-progress` | Status | `#c5def5` | Work has started |
| `status: blocked` | Status | `#adb5bd` | Waiting on a dependency |
| `status: in-review` | Status | `#9eb7c9` | PR open, awaiting review |
| `status: ready` | Status | `#bfd4f2` | Unblocked and ready to start |
| `area: frontend` | Area | `#f9d0c4` | Frontend and UI |
| `area: backend` | Area | `#c2e0c6` | Backend services |
| `area: ai` | Area | `#fef2c0` | LLM, retrieval, models |
| `area: database` | Area | `#bfdadc` | Schema and persistence |
| `area: api` | Area | `#d4e5f7` | API design |
| `area: devops` | Area | `#e6e6e6` | CI, deployment, workflows |
| `area: documentation` | Area | `#f5e6d3` | Docs content |
| `area: security` | Area | `#f4b6c2` | Security concerns |
| `area: evaluation` | Area | `#d1f0e0` | Metrics and calibration evaluation |
| `blocked` | Special | `#000000` | Cannot proceed until a named blocker is resolved |
| `hackathon-critical` | Special | `#ff0000` | Required for the submission |
| `mvp` | Special | `#0052cc` | Part of the MVP scope |
| `research-needed` | Special | `#5319e7` | Needs research before work can start |
| `needs-decision` | Special | `#ff9f1c` | Needs a decision from the contributor |
