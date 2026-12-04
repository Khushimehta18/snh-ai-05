# TrustChain AI

Self-auditing AI decision engine. Problem statement SNH-AI-05.

> Status: Phases 0, 1 and 2 complete (setup, research, feasibility). Phase 3 (foundation) not started. No application code yet. Sections marked pending are filled in as phases complete.

## Overview

TrustChain AI is a self-auditing AI decision engine for the SNH hackathon (AI track, project ID SNH-AI-05). It records how each decision was reached, not just the result.

## Problem statement

AI systems produce answers, but it is hard to judge how trustworthy a specific decision is. The system must output an audit trail (evidence, justifications, uncertainty, conflicts, policy constraints, decision, outcome), compare predictions with actual outcomes and update future confidence.

## Problem significance

A decision that cannot be inspected cannot be corrected. Provenance and measured calibration make decisions reviewable.

## Proposed solution

Six components: Decision Engine, Evidence Graph, Confidence Mechanism, Audit Trail, Outcome Feedback, Error Attribution. Not implemented yet.

## Features

None implemented yet. Current status: Phase 0 and Phase 1 (setup and research). See `docs/PROJECT_ROADMAP.md`.

## Architecture

Pending. Filled in by the phase that implements it.

## Decision workflow

Pending. Filled in by the phase that implements it.

## AI approach

Pending. Filled in by the phase that implements it.

## Evidence provenance

Pending. Filled in by the phase that implements it.

## Confidence mechanism

Pending. Filled in by the phase that implements it.

## Audit trail

Pending. Filled in by the phase that implements it.

## Outcome feedback

Pending. Filled in by the phase that implements it.

## Error attribution

Pending. Filled in by the phase that implements it.

## Technology stack

Chosen in Phase 2 (see `docs/feasibility/technology-decisions.md`): Python with FastAPI and Pydantic, SQLite, a provider-agnostic LLM interface with Gemini free tier as the primary live provider and recorded responses for tests, and a React frontend. Nothing is installed yet; dependencies arrive in Phase 3.

## Models and providers

None selected yet.

## Datasets

None selected yet.

## Database architecture

Pending. Filled in by the phase that implements it.

## Installation

Not applicable yet. No application code exists.

## Environment configuration

Pending. Filled in by the phase that implements it.

## Running the application

Pending. Filled in by the phase that implements it.

## API overview

Pending. Filled in by the phase that implements it.

## Testing

Phase gate tests: `python3 -I -m unittest discover -s tests`. Results in `docs/testing/phase-gate-tests.md`.

## Evaluation metrics

Pending. Filled in by the phase that implements it.

## Benchmarks

No measurements exist yet. Results will be labeled measured, estimated, simulated or expected.

## Examples

Pending. Filled in by the phase that implements it.

## Screenshots and demo

Pending. Filled in by the phase that implements it.

## Directory structure

```text
AGENTS.md
README.md
CHANGELOG.md
CONTRIBUTING.md
.github/workflows/   (added in #3)
docs/
  PROJECT_ROADMAP.md
  PROJECT_OVERVIEW.md
  phases/             phase manifest and audit
  project-management/ labels, milestones, workflows, gates
```
Other docs folders are created when they have content.

## GitHub workflow

Issues titled `[Phase X] ...`, labels and milestones per phase, native blocked-by links, feature branches, PRs that close Issues, phase gate checks. Details in `docs/project-management/`.

## Contribution information

Single-contributor project. See `CONTRIBUTING.md`.

## Limitations

Pending. Filled in by the phase that implements it.

## Future improvements

Pending. Filled in by the phase that implements it.

## Project contributor

Khushi Mehta ([@Khushimehta18](https://github.com/Khushimehta18)).

## AI-assisted development disclosure

### Development Tools and AI Assistance

Claude Code was used as an AI-assisted development tool during this project. It supported activities such as technical research assistance, code implementation, debugging, documentation preparation and development workflow support.

Implementation decisions, generated outputs, test results and deliverables were reviewed and verified by the project contributor.

## References

Research sources are recorded in `docs/research/research-references.md`.

