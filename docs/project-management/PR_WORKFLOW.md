# PR Workflow

- Branch names: `research/`, `feat/`, `fix/`, `docs/`, `test/`, `chore/` followed by a short description.
- Title: descriptive conventional style, e.g. `feat: implement evidence ingestion service`.
- Body sections: What changed, Why, Implementation details, Testing, Related Issues (`Closes #N`).
- Writing rules: no em dashes, no filler, no claims or test results that were not obtained.
- No `Co-Authored-By` trailers. Claude Code use is disclosed in README.
- Review: automated CI, phase gate, diff inspection and acceptance-criteria check, then review and merge by Khushi (single contributor, so no second reviewer is required).
- After merge: verify `main`, update the Issue and `docs/PROJECT_ROADMAP.md`.
