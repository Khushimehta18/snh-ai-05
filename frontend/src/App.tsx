import { useEffect, useState } from "react";
import type { Decision } from "./api/types";
import { fetchHealth, type Health } from "./health";
import DecisionDetail from "./pages/DecisionDetail";
import EvidenceGraph from "./pages/EvidenceGraph";
import AuditTrail from "./pages/AuditTrail";
import OutcomePanel from "./pages/OutcomePanel";
import DecisionSelector from "./pages/DecisionSelector";

type State = { kind: "loading" } | { kind: "ok"; health: Health } | { kind: "error"; message: string };

export default function App() {
  const [state, setState] = useState<State>({ kind: "loading" });
  const [selected, setSelected] = useState<Decision | null>(null);

  useEffect(() => {
    let cancelled = false;
    fetchHealth()
      .then((health) => !cancelled && setState({ kind: "ok", health }))
      .catch((e: Error) => !cancelled && setState({ kind: "error", message: e.message }));
    return () => {
      cancelled = true;
    };
  }, []);

  return (
    <main data-open={selected !== null}>
      <header className="masthead">
        <h1>TrustChain AI</h1>
      {state.kind === "loading" && <p>Checking backend...</p>}
      {state.kind === "ok" && (
        <p>
          Backend status: {state.health.status} (LLM provider: {state.health.llm_provider})
        </p>
      )}
      {state.kind === "error" && <p role="alert">Backend not reachable: {state.message}</p>}
      </header>
      <div className="intro">
        <p className="headline">Every decision keeps its receipts.</p>
        <p>Open a credit application to see the verdict, the evidence behind it, where that evidence disagrees, the audit chain and what happened next.</p>
      </div>
      <DecisionSelector onSelect={(_, decision) => setSelected(decision)} />
      {selected && (
        <>
          <DecisionDetail key={selected.id} decision={selected} />
          <EvidenceGraph applicationId={selected.application_id} />
          <AuditTrail decisionId={selected.id} />
          <OutcomePanel decisionId={selected.id} />
        </>
      )}
    </main>
  );
}
