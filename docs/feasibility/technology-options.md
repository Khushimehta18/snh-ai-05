# Technology Options

Phase 2 input for Issue #49. Options are compared against `requirements.md` (FR and NFR IDs). Version numbers of libraries were not checked and are not stated; they are pinned in Phase 3. "Judgment" means no source was consulted.

| Area | Options considered | Serves | Notes |
|---|---|---|---|
| Backend language and framework | Python with FastAPI and Pydantic; TypeScript with Node; Python with Streamlit | FR18, NFR3, NFR4 | Python already runs the repository's gate scripts and tests. Pydantic gives schema validation of model output. TypeScript has weaker calibration tooling (judgment). Streamlit is the fastest UI but limits the audit and evidence views (judgment). |
| Storage | SQLite; PostgreSQL; JSON files | FR4, FR5, FR12, NFR1 | SQLite ships with Python, needs no server and keeps the audit log local. PostgreSQL adds a service for no MVP benefit (judgment). JSON files make edge queries and append-only guarantees harder (judgment). |
| Audit integrity | SHA-256 hash chain in the database; signed records; external ledger | FR12, FR14 | A hash chain detects later edits. Kroll treats such integrity checks as plain integrity, not as proof of correct decisions [R38]. Signing and ledgers need key management and services, out of MVP scope. |
| Evidence graph | Relational tables plus an edge table; a graph database; RDF with PROV-O | FR4, FR5 | The provenance research recommends relational tables with PROV-inspired names and a documented mapping, so PROV export stays possible [R14]. A graph database adds a service. |
| Policy rules | Typed Python rules with a registry; Open Policy Agent; Cedar | FR2 | Existing-solutions research found plain typed rules the best MVP fit, OPA and Cedar possible later [R16, R17, R23, R24, R26]. |
| Confidence | Deterministic components with a Beta-Bernoulli update per bucket; Platt scaling; isotonic regression; histogram binning; temperature scaling | FR9, FR10, FR11 | Post-hoc fits need held-out data and behave poorly on small samples [R33, R34]. Temperature scaling needs logits, whose availability from the LLM provider is unchecked [R15]. The Beta-Bernoulli update is exact for independent outcomes and stable at small n (design proposal, see `confidence-calibration.md`). |
| LLM access | One fixed provider; provider-agnostic interface with several providers; no LLM | FR6, FR18, NFR1 | Contributor decision of 2026-12-05: provider-agnostic, Gemini free tier as the primary live provider to avoid cost. |
| LLM providers | Gemini API free tier; Claude API; recorded responses | NFR1 | See provider facts in `technology-decisions.md`. A Claude Pro subscription does not include API access (stated by the assistant from its own knowledge, not checked against live pages). |
| Frontend | React with a build tool; server-rendered templates; Streamlit | Phase 9 | One decision-detail view is the need. React was chosen by the contributor on 2026-12-05. |
| Tests | Standard-library `unittest`; pytest | NFR5 | The repository already uses `unittest` in CI. Whether the API layer needs pytest or an HTTP test client is a Phase 3 check. |
| Configuration and secrets | Environment variables with `.env.example` | NFR2 | Required by AGENTS.md. |
