# Research References

All entries were accessed on 2026-12-04. "Read" says how much was actually read. Claims listed are only what the entry was used to support.

| ID | Title | Author / organization | Date | URL | Read | Claims supported |
|---|---|---|---|---|---|---|
| R1 | NIST AI RMF 1.0 (NIST AI 100-1) | NIST | 2023 | https://nvlpubs.nist.gov/nistpubs/ai/NIST.AI.100-1.pdf | Section 3 in full (AIRC HTML); other sections not read | Definitions of transparency, explainability, interpretability; explainable systems are easier to audit |
| R2 | Explainability in AI Policies: A Critical Review of Communications, Reports, Regulations, and Standards in the EU, US, and UK | authors not recorded | arXiv 2304.11218 (date not recorded) | https://arxiv.org/pdf/2304.11218 | search extract | Critique that the NIST framework gives only a coarse overview of explainability |
| R3 | "Why Should I Trust You?": Explaining the Predictions of Any Classifier | Ribeiro, Singh, Guestrin | 2016-02-16 | https://arxiv.org/abs/1602.04938 | full text through Sec 5.1 | LIME explains predictions of any classifier |
| R4 | A Unified Approach to Interpreting Model Predictions | Lundberg, Lee | 2017-05-22 | https://arxiv.org/abs/1705.07874 | text through Sec 4 (Deep SHAP); experiments not read | SHAP, a unified attribution framework |
| R5 | Towards Faithfully Interpretable NLP Systems: How should we define and evaluate faithfulness? | Jacovi, Goldberg | 2020-04-07 (ACL 2020) | https://arxiv.org/abs/2004.03685 | full text (definitions, criteria, guidelines) | Faithfulness should be separated from other criteria and treated as graded |
| R6 | Language Models Don't Always Say What They Think: Unfaithful Explanations in Chain-of-Thought Prompting | Turpin, Michael, Perez, Bowman | 2023-05-07 | https://arxiv.org/abs/2305.04388 | text through start of Sec 5 | Chain-of-thought explanations can be unfaithful |
| R7 | Langfuse LICENSE | Langfuse / ClickHouse, Inc. | accessed 2026-12-04 | https://github.com/langfuse/langfuse/blob/main/LICENSE | full file | MIT outside `ee/` directories |
| R8 | Phoenix LICENSE | Arize AI | accessed 2026-12-04 | https://github.com/Arize-ai/phoenix/blob/main/LICENSE | LICENSE start and README start | Elastic License 2.0; tracing, evaluation, datasets |
| R9 | LangSmith pricing | LangChain | accessed 2026-12-04 | https://www.langchain.com/pricing?product=langsmith | search extract | Self-hosted only on Enterprise plan, custom pricing |
| R10 | OpenTelemetry GenAI Semantic Conventions repository | OpenTelemetry | accessed 2026-12-04 | https://github.com/open-telemetry/semantic-conventions-genai | LICENSE and first part of gen-ai-spans.md | Apache-2.0; GenAI conventions (Development status); fetch-response span attributes; content capture is opt-in |
| R11 | Langfuse self-hosting documentation | Langfuse | accessed 2026-12-04 | https://langfuse.com/self-hosting | self-hosting page in full | Self-hosting needs web, worker, PostgreSQL, Redis, ClickHouse, blob storage; Docker Compose for testing only; add-on features need a license key |
| R12 | arize-phoenix on PyPI | Arize AI | accessed 2026-12-04 | https://pypi.org/project/arize-phoenix/ | search extract | Built on OpenTelemetry; OpenInference instrumentation; evals as separate package |
| R13 | Moved: Generative AI semantic conventions | OpenTelemetry | accessed 2026-12-04 | https://opentelemetry.io/docs/specs/semconv/gen-ai/gen-ai-spans/ | full page | GenAI conventions moved out of the main semantic conventions repository |
| R14 | PROV-O: The PROV Ontology | Lebo, Sahoo, McGuinness (editors) and contributors, W3C | 2013-04-30 | https://www.w3.org/TR/2013/REC-prov-o-20130430/ | header, abstract, intro, start of Sec 2 | W3C Recommendation; OWL2 encoding of PROV-DM; Starting Point terms Entity, Activity, Agent |
| R20 | A Broad-Coverage Challenge Corpus for Sentence Understanding through Inference | Williams, Nangia, Bowman | 2017-04-18 (NAACL 2018) | https://arxiv.org/abs/1704.05426 | text through Sec 3 | Split sizes, annotator agreement, 2017 baselines |
| R15 | On Calibration of Modern Neural Networks | Guo, Pleiss, Sun, Weinberger | 2017-06-14 (ICML 2017) | https://arxiv.org/abs/1706.04599 | full text through experiments | ECE with equal-width bins (M=15), MCE, NLL, temperature scaling, histogram binning; ECE origin attributed to Naeini 2015 in the body (not opened) |
| R18 | Closing the AI Accountability Gap: Defining an End-to-End Framework for Internal Algorithmic Auditing | Raji, Smart, White, Mitchell, Gebru, Hutchinson, Smith-Loud, Theron, Barnes | 2020-01-03 (ACM FAT* 2020) | https://arxiv.org/abs/2001.00973 | text through Sec 3.4 | Internal pre-deployment audit; traceability, FMEA, design history; SMACTR stages not read |
| R22 | The Murphy Decomposition and the Calibration-Resolution Principle | Pohle | 2020-05-04 | https://arxiv.org/abs/2005.01835 | abstract, intro, start of Sec 2 | Murphy decomposition: uncertainty, resolution, miscalibration |
| R16 | Open Policy Agent LICENSE | Open Policy Agent authors | accessed 2026-12-04 | https://github.com/open-policy-agent/opa/blob/main/LICENSE | start of file | Apache License 2.0 |
| R17 | Cedar policy language repository and LICENSE | cedar-policy | accessed 2026-12-04 | https://github.com/cedar-policy/cedar | README and start of LICENSE | Apache License 2.0; authorization policy language; Rust crates including WebAssembly and CLI |
| R19 | Model Cards for Model Reporting | Mitchell, Wu, Zaldivar, Barnes, Vasserman, Hutchinson, Spitzer, Raji, Gebru | 2018-10-05 | https://arxiv.org/abs/1810.03993 | abstract, Sec 1, Sec 4 section list (partial) | Model card sections: details, intended use, factors, metrics, evaluation data |
| R23 | Open Policy Agent (OPA) project page | CNCF | accessed 2026-12-04 | https://www.cncf.io/projects/open-policy-agent-opa/ | full page | Accepted 2018-03-29, Graduated 2021-01-29 |
| R24 | Cedar project page | CNCF | accessed 2026-12-04 | https://www.cncf.io/projects/cedar/ | full page | Accepted 2025-10-08 at Sandbox level; description of Cedar |
| R25 | OpenInference LICENSE | Arize AI | accessed 2026-12-04 | https://github.com/Arize-ai/openinference/blob/main/LICENSE | license panel | Apache-2.0 |
| R26 | OPA Decision Logs | Open Policy Agent | accessed 2026-12-04 | https://www.openpolicyagent.org/docs/management-decision-logs | first half | Decision event fields: decision_id, bundle revision, input, result, redaction lists, replay data |
| R27 | Langfuse observability data model | Langfuse | accessed 2026-12-04 | https://langfuse.com/docs/observability/data-model | full page | Session, trace, observation; OpenTelemetry based; background batching and flush |
| R28 | LangSmith self-hosted docs | LangChain | accessed 2026-12-04 | https://docs.langchain.com/langsmith/self-hosted | first part | Self-hosting is an Enterprise add-on with a license key |

## Not opened
Naeini et al. 2015, Brier 1950, Murphy 1973, Platt scaling and isotonic regression sources, NIST Core functions, R2 authors and date. See `reading-notes.md`.
