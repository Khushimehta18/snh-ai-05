# Project Overview

TrustChain AI produces auditable decisions. For each request it should record the evidence used and its provenance, conflicts, missing information, policy results, the decision (`APPROVE`, `REJECT`, `REFER`), confidence, and later the actual outcome, then attribute errors and recalibrate confidence.

| Component | Purpose | First phase |
|---|---|---|
| Evidence Graph | Evidence, sources, relationships | 4 |
| Decision Engine | Deterministic rules decide; a model may only extract and explain | 5 |
| Confidence Mechanism | Transparent confidence, conflicts | 6 |
| Audit Trail | Machine-readable decision traces | 7 |
| Outcome Feedback | Compare prediction with outcome, recalibrate | 8 |
| Error Attribution | Assign errors to evidence, policy or model stage | 8 |

Principle: this is an auditable decision system, not a chatbot. Generated explanations are not proof of correctness; traces record real system events.

All six components are implemented as a prototype on synthetic data and simulated outcomes. The model steps are not called by the running API yet. See Limitations in `README.md`.
