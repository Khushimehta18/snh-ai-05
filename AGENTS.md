# AGENTS.md

Persistent instructions for AI-assisted development. README explains what the project is; this file explains how work is done. Read it before starting any session.

## Project overview
TrustChain AI is a self-auditing AI decision engine (problem statement SNH-AI-05, SNH hackathon, AI track, deadline 8 December 2026, extended from 6 December). It does not only output `APPROVE`; it produces an audit trail: evidence used, provenance, conflicts, uncertainty, missing information, policy constraints, decision and later the actual outcome.

Mandatory components: Decision Engine, Evidence Graph, Confidence Mechanism, Audit Trail, Outcome Feedback, Error Attribution. Every feature must map to at least one.

## Technology stack
Chosen in Phase 2, recorded in `docs/feasibility/technology-decisions.md`: Python with FastAPI and Pydantic, SQLite, a provider-agnostic LLM interface (recorded responses, Gemini free tier primary live provider), React frontend, `unittest`. Add dependencies only as that file allows, in Phase 3 or later.

## Repository structure
See the Directory structure section of `README.md`. Backend code is in `backend/app/` (tests in `backend/tests/`), the frontend in `frontend/`, helper scripts in `scripts/`. Docs live in `docs/`; the phase manifest is `docs/phases/phase-status.json`; the roadmap is `docs/PROJECT_ROADMAP.md`.

Development environment: the Python virtual environment is `.venv` in the repository root and frontend dependencies are in `frontend/node_modules`; both are git-ignored and created in the project, not in temporary folders. Run `./scripts/check.sh` before every PR; it mirrors CI.

## Single-contributor policy
Khushi Mehta (GitHub `Khushimehta18`) is the only human contributor. All Issues are assigned to her. Do not invent contributors, reviewers or roles. Claude Code is a tool, not a team member.

## Phases and gates
Chain: 0 Discovery, 1 Research, 2 Feasibility, 3 Foundation, 4 Evidence, 5 Decision Engine, 6 Confidence, 7 Audit Trail, 8 Feedback, 9 Frontend, 10 Validation, 11 Submission. Do not start work in a phase before its predecessor is complete.

Phase 3 is a mandatory gate: no Phase 4+ work until all Phase 3 Issues are closed, PRs merged, tests pass and the completion record exists.

A phase is complete only when: mandatory Issues closed, PRs merged into `main`, acceptance criteria met, tests pass, deliverables exist, docs updated, no blocker remains, GitHub verification passes, completion record updated. A documentation change alone never unlocks a phase. GitHub state is authoritative.

## GitHub rules
- Issue titles start with `[Phase X]`. Follow the template in `docs/project-management/ISSUE_WORKFLOW.md`.
- Every Issue: one phase label, one type, one priority, area where relevant, the matching milestone, assignee `Khushimehta18`. Labels are in `docs/project-management/LABEL_TAXONOMY.md`.
- Use native blocked-by links for dependencies; mirror them in the manifest.
- Phase gate workflows fail closed. Never claim enforcement unless the required status checks are configured.
- Never bypass repository protections.

## Branches, commits, PRs
- Never work on `main`. Branches: `research/`, `feat/`, `fix/`, `docs/`, `test/`, `chore/`.
- Small conventional commits (`feat:`, `fix:`, `test:`, `docs:`, `chore:`).
- No `Co-Authored-By` trailers and no Claude attribution in commits or PRs. Claude Code use is disclosed in README.
- PR body: What changed, Why, Implementation details, Testing, Related Issues (`Closes #N`, real numbers only). No em dashes, no filler, no unsupported claims.
- Claude opens PRs; Khushi reviews and merges.

## Coding standards and architecture
- Modular, typed, validated inputs, explicit error handling, no duplicated logic.
- Keep LLM logic separate from deterministic rules. Validate structured model output. Version models and prompts.
- Treat external evidence as untrusted (prompt injection).
- Separate raw evidence, verified evidence, model interpretations, deterministic calculations, policy results, decisions and observed outcomes.
- Do not expose private chain-of-thought. Audit traces record real system events and data.
- Avoid overengineering. Prioritize a demonstrable MVP.

## Testing, documentation, security
- Run relevant tests before every PR; report only results actually obtained.
- Update README, CHANGELOG, diagrams and docs in the same PR as behavior changes.
- Record measurements with environment and method; label results measured, estimated, simulated or expected. Never fabricate numbers or citations.
- Never commit secrets. Keep `.env.example` only. Configuration through environment variables.

## Session-start procedure
1. Read this file and `docs/PROJECT_ROADMAP.md`.
2. Identify the current phase and verify it against GitHub (Issues, PRs, milestones).
3. Check blockers and the current branch and changes.
4. Resume only permitted work.

## Session-end procedure
Summarize done and outstanding work, blockers, tests run, files changed; update README, docs and roadmap; give real Issue and PR links.

## Phase completion procedure
Verify the checklist above on GitHub, update `docs/phases/phase-status.json` and the roadmap through a PR, and only then start the next phase.
