import { api, exportPath } from "../api/client";
import { Loaded, useLoad } from "../useLoad";

/** Ordered audit events of one decision and the result of the chain check. */
export default function AuditTrail({ decisionId }: { decisionId: number }) {
  const trail = useLoad(() => api.audit(decisionId), `audit-${decisionId}`);
  const verify = useLoad(() => api.verifyAudit(), `verify-${decisionId}`);

  return (
    <section aria-label="Audit trail">
      <h3>Audit trail</h3>
      <Loaded state={verify} what="the chain check">
        {(v) =>
          v.ok ? (
            <p role="status">
              Chain verified: {v.chain.checked} events checked; anchor {v.anchor.status}. This shows the record was not altered, not that the decision was right.
            </p>
          ) : (
            <p role="alert">
              Chain verification FAILED
              {v.chain.first_broken_sequence !== null ? ` at event ${v.chain.first_broken_sequence}` : ""}
              {v.chain.reason ? ` (${v.chain.reason})` : ""}; anchor {v.anchor.status}. Do not rely on this record.
            </p>
          )
        }
      </Loaded>
      <p>
        <a href={exportPath(decisionId)} download>
          Download JSON export
        </a>
      </p>
      <Loaded state={trail} what="the audit trail">
        {(t) =>
          t.events.length === 0 ? (
            <p>No audit events for this decision.</p>
          ) : (
            <ol aria-label="Audit events">
              {[...t.events]
                .sort((a, b) => a.sequence - b.sequence)
                .map((e) => (
                  <li key={e.id}>
                    <strong>
                      {e.sequence}. {e.stage}
                    </strong>{" "}
                    <time>{e.created_at}</time> <small>hash {e.record_hash.slice(0, 12)}</small>
                    <pre>{JSON.stringify(e.payload, null, 2)}</pre>
                  </li>
                ))}
            </ol>
          )
        }
      </Loaded>
    </section>
  );
}
