# AI Observability Frameworks

Phase 1 research for Issue #6. Sources accessed 2026-12-04. "Not verified" marks facts the sources did not settle.

## Question
Should the audit trail be built on an existing observability platform, or built inside the application?

## Candidates

| | Langfuse | Arize Phoenix | LangSmith | OpenTelemetry GenAI conventions |
|---|---|---|---|---|
| Purpose | LLM tracing, evaluation, prompt management, datasets | AI observability, experimentation, evaluation | LLM observability and evaluation platform (LangChain) | Vendor-neutral naming for GenAI spans, metrics and events |
| License | MIT for code outside `ee/` directories; `ee/` directories under a separate license [R7] | Elastic License 2.0: may not offer the software to third parties as a hosted or managed service [R8] | Commercial SaaS; self-hosted only on the Enterprise plan with unpublished price [R9] | Open specification, Apache-2.0 (verified) [R10] |
| Architecture | Self-hostable; needs web, worker, PostgreSQL, Redis, ClickHouse and blob storage; Docker Compose is for testing only; some features need a license key [R11] | Built on OpenTelemetry; auto-instrumentation from the separate OpenInference project (Apache-2.0, verified) [R25, R12] | Self-hosting is an Enterprise add-on needing a license key [R9, R28] | Spec only, no backend [R10] |
| Limitations | Enterprise features (for example audit logging, SCIM, retention) need a commercial license when self-hosted [R11] | Source-available rather than permissive | Self-hosting needs an enterprise agreement | Marked Development status, not stable; GenAI conventions moved to their own repository [R10, R13] |
| Integration effort | Run a ClickHouse-based stack plus SDK calls | Python package plus instrumentation | SDK plus account | Emit spans with an OTel SDK; needs a collector or backend |
| Suitability | Possible optional sink | Possible optional sink; license limits future hosting | Poor fit: cost and no free self-host | Possible export format for traces |

## Analysis
These tools record what an LLM application did (spans, token counts, latency, scores). TrustChain AI additionally needs decision-level records: evidence references with provenance, conflicts, policy evaluation results, confidence components, outcomes and error attribution. None of the sources describe those as built-in concepts, so the domain schema has to be built in the application database either way. This is a design judgment, not a sourced claim.

Operating a ClickHouse stack or an extra service also adds setup risk with a deadline of 2026-12-06 and a single contributor.

## Recommendation (for Phase 2 review)
1. Build the audit trail as application-owned tables, with an optional hash chain for integrity (Phase 7).
2. Name span-like fields after the OpenTelemetry GenAI attributes where they fit (model, operation, token counts) so an export is possible later. Treat the conventions as unstable.
3. Do not integrate Langfuse, Phoenix or LangSmith in the MVP. Revisit Langfuse as an optional trace viewer if time allows.

## Added from full reading (Issue #25)
- Langfuse data model: session, trace, observation, built on OpenTelemetry; traces are batched in the background and short-lived processes must call flush or lose data [R27]. Our decision runs are short-lived, so the audit trail writes synchronously.
- OPA decision logs record decision_id, bundle revision, input, result, timestamp, masked and erased field lists and non-deterministic builtin results "for decision replay" [R26]. We copy this shape: decision id, ruleset and model versions, input hash, result, redaction list and recorded non-deterministic inputs.
- OTel GenAI: prompt and output content are opt-in attributes [R10]; storing raw content is an explicit choice for us.
- Phoenix is Elastic License 2.0 (source-available, not OSI open source) [R8].

- OTel Recording Errors (Development status): an operation fails if it throws or returns an error; errors that are retried or handled should not be recorded. On failure instrumentation SHOULD set span status Error and `error.type`, may add a status description without sensitive details, and leaves status unset on success [R32]. Metrics: the operation-duration metric should carry `error.type` only on failure, one metric covers successes and failures, and span and metric should agree. Exceptions: record once, as a log record, not when handled by the library. [R32, read in full] Our trace records failed model calls with `error.type` and does not log handled retries as failures.

## Added from full reading (Issue #31)
- OpenInference specification [R36, README, traces, span kinds, feedback, data masking and decision spans read]: adds no new signal or wire format; every trace is a valid OTLP trace. `openinference.span.kind` is required on every span (LLM, CHAIN, TOOL, RETRIEVER, RERANKER, EMBEDDING, AGENT, GUARDRAIL, EVALUATOR, PROMPT, DECISION). Ended spans are immutable, so later feedback is written as a new carrier span with exactly one span link to the target span; feedback objects have name, score, label, explanation, annotator kind (HUMAN, LLM or CODE), identifier and metadata, and follow the same masking as other content. Masked content is replaced by the constant `__REDACTED__` so hidden is distinguishable from empty. For us this is the pattern for Outcome Feedback: append a new record linked to the decision record, never edit the decision. The DECISION span kind describes vendor decision models; the page itself claims calibrated probabilities and we have not verified that.
- Phoenix architecture [R37]: a containerised app (web UI, trace collector, SQL database); SQLite by default for single-user development, PostgreSQL 14 or later for production; one instance is one tenant; scales by running several instances on one database. The page says it is free to self-host with no feature limits. This does not change the licence finding (Elastic License 2.0).
- LangSmith self-hosted architecture [R28, full page]: frontend, backend, queue, ingest queue, platform backend, playground and code-execution services, with ClickHouse for traces and feedback, PostgreSQL, Redis or Valkey and blob storage (required from v0.18). Self-hosting is an Enterprise add-on with a license key. Too heavy for the MVP. Of interest only: traces and feedback are separate stored kinds, ingested asynchronously with retries.
- NIST Playbook [R35]: Measure 2.8 suggests instrumenting the system with histories and audit logs and keeping statistics on overrides, errors and complaints; Measure 2.5 suggests logging input data and configuration whenever the system is used beyond its validity range; Manage 4.3 suggests a database of reported errors and near-misses and a database of system changes with version history.

## Added from remaining pages (Issue #33)
- Phoenix self-hosting [R37]: authentication is off by default and, once on, blocks trace ingestion until an API key exists; roles are admin, member and viewer; API keys cannot create further keys; passwords are PBKDF2-hashed and provider credentials Fernet-encrypted from `PHOENIX_SECRET`; basic UI analytics are on by default and can be disabled; the Playground can reach arbitrary URLs, so egress control is advised. Weight for us: a self-hosted viewer is heavier than an append-only audit file with a hash chain, and would add an auth surface we would have to secure. Not adopted for the MVP.
- OpenInference attribute tables [R36]: decision attributes name the model, provider and token counts of a vendor decision API and define no confidence field.

## Added from remaining pages (Issue #35)
- Phoenix operations [R37]: migrations run at major versions and do not roll back; deployment templates default to open ingress or plain HTTP and say to harden them; provisioning uses an admin secret and admin list; code evaluators run in sandbox backends with an allow-list. Heavy for a hackathon MVP.
- LangSmith operations [R28]: trace retention in tiers (14 and 400 days by default) with matching blob lifecycle rules; blob storage required from v0.18; license and usage reporting to the vendor cannot be disabled without an offline licence; Postgres 14, Redis 6.2 or Valkey 8 minimums. Our audit trail should copy only the retention-tier idea, with a deletion record kept when a payload expires.

## Added from remaining pages (Issue #39)
- LangSmith configuration and datastores [R28, R9]: operational telemetry is on by default and limited to counts, sizes and durations; usage snapshots include security-contact emails that the page itself calls not anonymous; managed ClickHouse keeps inputs, outputs and errors in the customer's object storage, while all feedback stays in ClickHouse and so must not carry sensitive text; a missing blob lifecycle rule means data is never deleted; upgrades can drop traces during downtime and cannot be rolled back. Weight for us: our audit trail separates sensitive payloads from the decision record, records deletions, and states which fields leave the system. Not adopted beyond that.
- Automation-rule metrics [R28]: attempts are labelled success, skipped or error, and errors carry a fault label (user or system), with retries counted separately. We take the idea of recording who is at fault for a failed step in our error attribution; nothing else.

## Added from accountability papers (Issue #41)
- Kroll [R38] and Cobbe, Lee and Singh [R39]: both argue that useful accountability comes from records of the whole decision process, not from explanations of a model. Cobbe and others ask for targeted records that are relevant, accurate, proportionate and comprehensible, kept for what actually happened, protected by access control and integrity checks, with reads of the records also logged. Kroll notes that no accepted standard says what evidence a decision system should produce. Weight for us: supports a small, purpose-tied, append-only audit trail with logged reads; neither paper gives an implementation or measurements.

## Added from page tails (Issue #43)
- LangSmith [R28, R9]: Engine and the gateways add vendor-hosted or beta services and more egress; a custom CA bundle can silently break migrations; changing the API key salt invalidates all keys. Weight for us: confirms that a self-hosted viewer brings an operations and security surface we do not want for the MVP. Nothing adopted.

## Added from hidden page content (Issue #45)
- LangSmith blob storage [R28]: one supported store (Neon) accepts lifecycle rules but does not run them, so data outlives the TTL set in LangSmith unless a separate cleanup job runs. Weight for us: a retention rule is only a claim until deletion is checked, so our audit trail should record each deletion. Nothing adopted.

## Not verified
Tab examples of the LLM gateway page and hidden tabs on pages read in earlier rounds; the vendor "12x faster" SmithDB claim and vendor FIPS and signing claims. Third-party LangSmith price estimates are unofficial and not used.
