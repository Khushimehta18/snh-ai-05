import { useEffect, useState } from "react";

export type Load<T> = { kind: "loading" } | { kind: "ok"; data: T } | { kind: "error"; error: Error };

/** Run a loader when `key` changes and expose loading, ok and error states. */
export function useLoad<T>(load: () => Promise<T>, key: string): Load<T> {
  const [result, setResult] = useState<{ key: string; state: Load<T> } | null>(null);
  useEffect(() => {
    let cancelled = false;
    load().then(
      (data) => !cancelled && setResult({ key, state: { kind: "ok", data } }),
      (error: Error) => !cancelled && setResult({ key, state: { kind: "error", error } }),
    );
    return () => {
      cancelled = true;
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [key]);
  return result !== null && result.key === key ? result.state : { kind: "loading" };
}

/** Renders loading and error states, and `children(data)` when loaded. */
export function Loaded<T>({ state, what, children }: { state: Load<T>; what: string; children: (data: T) => React.ReactNode }) {
  if (state.kind === "loading") return <p className="loading">Loading {what}...</p>;
  if (state.kind === "error") return <p role="alert">Could not load {what}: {state.error.message}</p>;
  return <>{children(state.data)}</>;
}
