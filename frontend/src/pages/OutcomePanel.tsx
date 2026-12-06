import { api, ApiError } from "../api/client";
import type { OutcomeView } from "../api/types";
import { Loaded, useLoad } from "../useLoad";

/** The newest outcome, or null while the decision is pending (the backend answers 404 with code "pending"). */
async function loadOutcome(decisionId: number): Promise<OutcomeView | null> {
  try {
    return await api.outcome(decisionId);
  } catch (e) {
    if (e instanceof ApiError && e.code === "pending") return null;
    throw e;
  }
}

function Summary() {
  const state = useLoad(() => api.feedbackSummary(), "feedback-summary");
  return (
    <Loaded state={state} what="the feedback summary">
      {(s) => (
        <>
          <h4>Feedback summary (all decisions, simulated outcomes)</h4>
          <p>
            {s.decisions} decisions: {s.with_outcome} with an outcome, {s.pending} pending. Pending decisions are not counted as right or wrong.
          </p>
          <ul aria-label="Right and wrong by label">
            {Object.entries(s.by_label).map(([label, c]) => (
              <li key={label}>
                {label}: {c.right} right, {c.wrong} wrong
              </li>
            ))}
          </ul>
          <ul aria-label="Wrong decisions by primary cause">
            {Object.entries(s.by_primary_cause).map(([cause, n]) => (
              <li key={cause}>
                {cause}: {n}
              </li>
            ))}
          </ul>
        </>
      )}
    </Loaded>
  );
}

/** The observed outcome of one decision, its error attribution when it was wrong, and the overall summary. */
export default function OutcomePanel({ decisionId }: { decisionId: number }) {
  const state = useLoad(() => loadOutcome(decisionId), `outcome-${decisionId}`);
  return (
    <section aria-label="Outcome and attribution">
      <h3>Outcome and attribution</h3>
      <Loaded state={state} what="the outcome">
        {(view) =>
          view === null ? (
            <p>Pending: no outcome has been reported for this decision yet.</p>
          ) : (
            <>
              <p>
                Observed: {view.outcome.observed}, reported by {view.outcome.reported_by} on {view.outcome.reported_at}.{" "}
                {view.outcome.simulated && <strong>SIMULATED outcome. </strong>}
                The {view.decision_label} decision was {view.correct ? "right" : "wrong"}.
                {view.history.length > 1 && ` ${view.history.length} reports; the newest counts.`}
              </p>
              {view.attribution ? (
                <p>
                  Attributed cause: <strong>{view.attribution.primary_cause}</strong>
                  {view.attribution.secondary_cause && `, then ${view.attribution.secondary_cause}`} (method {view.attribution.method_version}). Found by replaying the
                  deterministic stages with corrected inputs.
                </p>
              ) : (
                !view.correct && <p>No attribution stored.</p>
              )}
            </>
          )
        }
      </Loaded>
      <Summary />
    </section>
  );
}
