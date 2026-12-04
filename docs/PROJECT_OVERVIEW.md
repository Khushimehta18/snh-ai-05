# Project Overview

TrustChain AI produces auditable decisions. For each request it should record the evidence used and its provenance, conflicts, missing information, policy results, the decision (`APPROVE`, `REJECT`, `NEEDS_REVIEW`), confidence, and later the actual outcome, then attribute errors and recalibrate confidence.

| Component | Purpose | First phase |
|---|---|---|
| Evidence Graph | Evidence, sources, relationships | 4 |
| Decision Engine | Hybrid LLM and deterministic decisions | 5 |
| Confidence Mechanism | Transparent confidence, conflicts | 6 |
| Audit Trail | Machine-readable decision traces | 7 |
| Outcome Feedback | Compare prediction with outcome, recalibrate | 8 |
| Error Attribution | Assign errors to evidence, policy or model stage | 8 |

Principle: this is an auditable decision system, not a chatbot. Generated explanations are not proof of correctness; traces record real system events.

Nothing above is implemented yet.
