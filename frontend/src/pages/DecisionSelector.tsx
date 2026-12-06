import { useState } from "react";
import { api } from "../api/client";
import type { Application, Decision } from "../api/types";
import { Loaded, useLoad } from "../useLoad";

type Props = { onSelect: (applicationId: number, decision: Decision) => void };

function Decisions({ application, onSelect }: { application: Application; onSelect: Props["onSelect"] }) {
  const state = useLoad(() => api.decisions(application.id), `decisions-${application.id}`);
  return (
    <Loaded state={state} what="decisions">
      {(decisions) =>
        decisions.length === 0 ? (
          <p>Application {application.id} has no decision yet.</p>
        ) : (
          <ul aria-label="Decisions">
            {decisions.map((d) => (
              <li key={d.id}>
                <button type="button" onClick={() => onSelect(application.id, d)}>
                  Decision {d.id}: {d.label} (as of {d.as_of}, {d.rules_version})
                </button>
              </li>
            ))}
          </ul>
        )
      }
    </Loaded>
  );
}

/** The backend has no list-applications endpoint, so the reviewer enters an application id. */
export default function DecisionSelector({ onSelect }: Props) {
  const [input, setInput] = useState("");
  const [applicationId, setApplicationId] = useState<number | null>(null);
  const valid = /^[1-9][0-9]*$/.test(input.trim());

  return (
    <section aria-label="Select a decision">
      <form
        onSubmit={(e) => {
          e.preventDefault();
          if (valid) setApplicationId(Number(input.trim()));
        }}
      >
        <label>
          Application id <input value={input} onChange={(e) => setInput(e.target.value)} inputMode="numeric" />
        </label>
        <button type="submit" disabled={!valid}>
          Find decisions
        </button>
      </form>
      {applicationId !== null && <Application id={applicationId} onSelect={onSelect} />}
    </section>
  );
}

function Application({ id, onSelect }: { id: number; onSelect: Props["onSelect"] }) {
  const state = useLoad(() => api.application(id), `application-${id}`);
  return (
    <Loaded state={state} what={`application ${id}`}>
      {(application) => <Decisions application={application} onSelect={onSelect} />}
    </Loaded>
  );
}
