import { api } from "../api/client";
import type { Decision } from "../api/types";
import { Loaded, useLoad } from "../useLoad";

const pct = (v: number) => `${(v * 100).toFixed(0)}%`;
const strings = (v: unknown): string[] => (Array.isArray(v) ? v.map(String) : []);

/** One decision: label, reason, confidence with its parts, policy results, conflicts and missing information. */
export default function DecisionDetail({ decision }: { decision: Decision }) {
  const findings = useLoad(() => api.findings(decision.application_id), `findings-${decision.application_id}`);
  const missing = strings(decision.snapshot?.missing_documents);
  const c = decision.confidence;

  return (
    <section aria-label="Decision detail">
      <h2 className="verdict">
        Decision {decision.id}: <span data-label={decision.label}>{decision.label}</span>
      </h2>
      <p>
        {decision.reason} <small>({decision.reason_code}; {decision.rules_version}; as of {decision.as_of})</small>
      </p>

      <div className="columns">
      <div>
      <h3>Confidence</h3>
      {c ? (
        <>
          <p>
            Decision confidence {pct(c.decision_confidence)}, evidence confidence {pct(c.evidence_confidence)}, bucket {c.bucket}.{" "}
            {c.calibrated ? `Calibrated from ${c.bucket_correct} of ${c.bucket_total} outcomes.` : "Not calibrated yet: the value is the prior."}{" "}
            <small>(formula {c.formula_version}, calibrator {c.calibrator_version})</small>
          </p>
          <ul aria-label="Confidence components">
            {Object.entries(c.components).map(([name, value]) => (
              <li key={name}>
                {name}: {pct(value)}
                <svg className="bar" viewBox="0 0 100 8" preserveAspectRatio="none" aria-hidden="true">
                  <rect width={value * 100} height="8" />
                </svg>
              </li>
            ))}
          </ul>
        </>
      ) : (
        <p>No confidence record (decision made before Phase 6).</p>
      )}

      </div>
      <div>
      <h3>Policy results</h3>
      <ul aria-label="Policy results">
        {decision.rule_results.map((r) => (
          <li key={r.rule_id} data-outcome={r.outcome}>
            <strong>{r.rule_id}</strong> {r.outcome}: {r.explanation}
          </li>
        ))}
      </ul>

      <h3>Missing information</h3>
      {missing.length ? (
        <ul aria-label="Missing information">
          {missing.map((m) => (
            <li key={m}>{m}</li>
          ))}
        </ul>
      ) : (
        <p>No required document is missing.</p>
      )}

      <h3>Conflicts and findings</h3>
      <Loaded state={findings} what="findings">
        {(list) =>
          list.length ? (
            <ul aria-label="Findings">
              {list.map((f) => (
                <li key={f.id} data-severity={f.severity}>
                  {f.kind} ({f.severity}) on evidence {f.evidence_ids.join(", ")}: {JSON.stringify(f.details)}
                </li>
              ))}
            </ul>
          ) : (
            <p>No conflicts or findings.</p>
          )
        }
      </Loaded>
      </div>
      </div>
    </section>
  );
}
