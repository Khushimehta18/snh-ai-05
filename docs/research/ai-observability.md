# AI Observability Frameworks

Phase 1 research for Issue #6. Sources accessed 2026-12-04. "Not verified" marks facts the sources did not settle.

## Question
Should the audit trail be built on an existing observability platform, or built inside the application?

## Candidates

| | Langfuse | Arize Phoenix | LangSmith | OpenTelemetry GenAI conventions |
|---|---|---|---|---|
| Purpose | LLM tracing, evaluation, prompt management, datasets | AI observability, experimentation, evaluation | LLM observability and evaluation platform (LangChain) | Vendor-neutral naming for GenAI spans, metrics and events |
| License | MIT for code outside `ee/` directories; `ee/` directories under a separate license [R7] | Elastic License 2.0: may not offer the software to third parties as a hosted or managed service [R8] | Commercial SaaS; self-hosted only on the Enterprise plan with unpublished price [R9] | Open specification (license not verified) [R10] |
| Architecture | Self-hostable; ClickHouse stores high-volume trace data (per Langfuse docs, not independently checked) [R11] | Built on OpenTelemetry; auto-instrumentation from the separate OpenInference project (license not verified) [R12] | Cloud, hybrid, or fully self-managed per the pricing page [R9] | Spec only, no backend [R10] |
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

## Not verified
OpenTelemetry and OpenInference licenses, LangSmith architecture details beyond hosting options, Phoenix architecture beyond OpenTelemetry basis, exact OTel error-status rules. Third-party price estimates for LangSmith self-hosting were found but are unofficial and are not used.
