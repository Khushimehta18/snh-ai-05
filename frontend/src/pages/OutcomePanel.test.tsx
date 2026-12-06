import { render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import OutcomePanel from "./OutcomePanel";

afterEach(() => vi.unstubAllGlobals());

const summary = { decisions: 10, with_outcome: 8, pending: 2, by_label: { APPROVE: { right: 5, wrong: 2 }, REFER: { right: 1, wrong: 0 } }, by_primary_cause: { evidence_wrong_or_stale: 2 }, by_secondary_cause: {} };
const outcome = { id: 1, decision_id: 5, observed: "defaulted", reported_by: "simulated", reported_at: "2026-12-02", simulated: true, source_note: "", created_at: "t" };
const attribution = { id: 1, decision_id: 5, outcome_id: 1, primary_cause: "evidence_wrong_or_stale", secondary_cause: null, method_version: "attr-v1", evidence: {}, created_at: "t" };

function stub(outcomeReply: { status: number; body: unknown }) {
  vi.stubGlobal("fetch", vi.fn(async (url: string) => {
    const r = url === "/feedback/summary" ? { status: 200, body: summary } : outcomeReply;
    return { ok: r.status < 400, status: r.status, json: async () => r.body };
  }));
}

describe("OutcomePanel", () => {
  it("shows a wrong decision with its simulated outcome and cause", async () => {
    stub({ status: 200, body: { outcome, decision_label: "APPROVE", correct: false, supersedes_outcome_id: null, attribution, history: [outcome] } });
    render(<OutcomePanel decisionId={5} />);
    expect(await screen.findByText(/SIMULATED outcome/)).toBeInTheDocument();
    expect(screen.getByText(/APPROVE decision was wrong/)).toBeInTheDocument();
    expect(screen.getByText("evidence_wrong_or_stale", { selector: "strong" })).toBeInTheDocument();
    expect(await screen.findByRole("list", { name: "Right and wrong by label" })).toHaveTextContent("APPROVE: 5 right, 2 wrong");
    expect(screen.getByText(/8 with an outcome, 2 pending/)).toBeInTheDocument();
  });

  it("shows a right decision without an attribution", async () => {
    stub({ status: 200, body: { outcome: { ...outcome, observed: "repaid" }, decision_label: "APPROVE", correct: true, supersedes_outcome_id: null, attribution: null, history: [outcome] } });
    render(<OutcomePanel decisionId={5} />);
    expect(await screen.findByText(/decision was right/)).toBeInTheDocument();
    expect(screen.queryByText(/Attributed cause/)).toBeNull();
  });

  it("shows a pending state", async () => {
    stub({ status: 404, body: { error: { code: "pending", message: "decision 5 has no outcome yet" } } });
    render(<OutcomePanel decisionId={5} />);
    expect(await screen.findByText(/Pending: no outcome/)).toBeInTheDocument();
  });

  it("shows other errors", async () => {
    stub({ status: 500, body: { error: { code: "storage_error", message: "boom" } } });
    render(<OutcomePanel decisionId={5} />);
    expect(await screen.findByRole("alert")).toHaveTextContent("boom");
  });
});
