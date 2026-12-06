import { api } from "../api/client";
import type { Evidence } from "../api/types";
import { Loaded, useLoad } from "../useLoad";

/** All evidence text is untrusted. It is rendered as React text children only, never as HTML. */
function EvidenceItem({ ev }: { ev: Evidence }) {
  return (
    <li>
      <strong>
        #{ev.id} {ev.doc_type}
      </strong>{" "}
      [{ev.status}] source: {ev.source_name} (reliability {ev.reliability.toFixed(2)}; {ev.reliability_basis}), dated {ev.source_timestamp}
      {ev.injection_flag && <strong role="note"> Flagged: contains instruction-like text. Treated as data only.</strong>}
      <pre aria-label={`Content of evidence ${ev.id}`}>{JSON.stringify(ev.content, null, 2)}</pre>
      {ev.free_text && <blockquote aria-label={`Text of evidence ${ev.id}`}>{ev.free_text}</blockquote>}
      {ev.interpretations.map((i) => (
        <p key={i.id}>
          Model reading ({i.provider}, {i.model}, prompt {i.prompt_version}
          {i.fell_back ? ", recorded fallback" : ""}): {JSON.stringify(i.fields)}
        </p>
      ))}
    </li>
  );
}

/** Evidence nodes with provenance and the edges between them, for one application. */
export default function EvidenceGraph({ applicationId }: { applicationId: number }) {
  const state = useLoad(() => api.graph(applicationId), `graph-${applicationId}`);
  return (
    <section aria-label="Evidence graph">
      <h3>Evidence and provenance</h3>
      <Loaded state={state} what="the evidence graph">
        {(g) => (
          <>
            {g.evidence.length === 0 ? <p>No evidence stored.</p> : (
              <ul aria-label="Evidence">
                {g.evidence.map((ev) => (
                  <EvidenceItem key={ev.id} ev={ev} />
                ))}
              </ul>
            )}
            <h4>Edges</h4>
            {g.edges.length === 0 ? <p>No edges.</p> : (
              <ul aria-label="Edges">
                {g.edges.map((e) => (
                  <li key={e.id} data-relation={e.relation}>
                    #{e.from_evidence_id} {e.relation === "contradicts" ? "CONTRADICTS" : e.relation} #{e.to_evidence_id} (by {e.created_by})
                  </li>
                ))}
              </ul>
            )}
          </>
        )}
      </Loaded>
    </section>
  );
}
