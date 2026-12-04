import { useEffect, useState } from "react";
import { fetchHealth, type Health } from "./health";

type State = { kind: "loading" } | { kind: "ok"; health: Health } | { kind: "error"; message: string };

export default function App() {
  const [state, setState] = useState<State>({ kind: "loading" });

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
    <main>
      <h1>TrustChain AI</h1>
      {state.kind === "loading" && <p>Checking backend...</p>}
      {state.kind === "ok" && (
        <p>
          Backend status: {state.health.status} (LLM provider: {state.health.llm_provider})
        </p>
      )}
      {state.kind === "error" && <p role="alert">Backend not reachable: {state.message}</p>}
    </main>
  );
}
