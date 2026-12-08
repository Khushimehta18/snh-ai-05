import { api } from "../api/client";
import type { Evidence, Graph } from "../api/types";
import { Loaded, useLoad } from "../useLoad";

/** All evidence text is untrusted. It is rendered as React text children only, never as HTML. */
function EvidenceItem({ ev }: { ev: Evidence }) {
  return (
    <li>
      <p>
      <strong>
        #{ev.id} {ev.doc_type}
      </strong>{" "}
      [{ev.status}] source: {ev.source_name} (reliability {ev.reliability.toFixed(2)}; {ev.reliability_basis}), dated {ev.source_timestamp}
      </p>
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

/** Picture of the lists below it, so it is hidden from assistive technology. Labels are SVG text, never HTML. */
function Picture({ evidence, edges }: Pick<Graph, "evidence" | "edges">) {
  const row = new Map(evidence.map((ev, i) => [ev.id, i * 64 + 28]));
  return (
    <svg className="graph" viewBox={`0 0 360 ${evidence.length * 64}`} aria-hidden="true">
      {edges.map((e, i) => {
        const a = row.get(e.from_evidence_id);
        const b = row.get(e.to_evidence_id);
        if (a === undefined || b === undefined) return null;
        const bend = 200 + (i % 4) * 28;
        return (
          <g key={e.id} data-relation={e.relation}>
            <path d={`M150 ${a} C${bend} ${a} ${bend} ${b} 150 ${b}`} />
            <text x={bend * 0.75 + 42} y={(a + b) / 2 + 4}>
              {e.relation}
            </text>
          </g>
        );
      })}
      {evidence.map((ev) => (
        <g key={ev.id} transform={`translate(2 ${row.get(ev.id)! - 22})`}>
          <rect width="148" height="44" data-flagged={ev.injection_flag} />
          <text x="10" y="18">#{ev.id}</text>
          <text x="10" y="35">{ev.doc_type}</text>
        </g>
      ))}
    </svg>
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
            <div className="evidence">
            <div>
            {g.evidence.length === 0 ? <p>No evidence stored.</p> : (
              <ul aria-label="Evidence">
                {g.evidence.map((ev) => (
                  <EvidenceItem key={ev.id} ev={ev} />
                ))}
              </ul>
            )}
            </div>
            <div>
            {g.evidence.length > 0 && <Picture evidence={g.evidence} edges={g.edges} />}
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
            </div>
            </div>
          </>
        )}
      </Loaded>
    </section>
  );
}
