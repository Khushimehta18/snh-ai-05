import { render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import AuditTrail from "./AuditTrail";

afterEach(() => vi.unstubAllGlobals());

const hash = "a".repeat(64);
const event = (id: number, sequence: number, stage: string) => ({
  id, sequence, stage, payload: { n: sequence }, application_id: 1, decision_id: 5, payload_hash: hash, previous_hash: hash, record_hash: hash, created_at: "2026-12-01T10:00:00",
});
const verified = { ok: true, chain: { ok: true, checked: 12, first_broken_sequence: null, reason: null }, anchor: { ok: true, status: "match", database_sequence: 12, anchor_sequence: 12 } };
const broken = { ok: false, chain: { ok: false, checked: 12, first_broken_sequence: 4, reason: "hash_mismatch" }, anchor: { ok: true, status: "match", database_sequence: 12, anchor_sequence: 12 } };

function stub(verify: unknown, events: unknown[]) {
  vi.stubGlobal("fetch", vi.fn(async (url: string) => ({
    ok: true, status: 200,
    json: async () => (url === "/audit/verify" ? verify : { decision_id: 5, application_id: 1, events }),
  })));
}

describe("AuditTrail", () => {
  it("lists events in sequence order and shows a verified chain", async () => {
    stub(verified, [event(2, 8, "decision"), event(1, 3, "rules")]);
    render(<AuditTrail decisionId={5} />);
    const items = await screen.findAllByRole("listitem");
    expect(items[0]).toHaveTextContent("3. rules");
    expect(items[1]).toHaveTextContent("8. decision");
    expect(await screen.findByRole("status")).toHaveTextContent("Chain verified: 12 events checked");
    expect(screen.getByRole("link", { name: "Download JSON export" })).toHaveAttribute("href", "/decisions/5/audit/export");
  });

  it("shows a distinct failed state", async () => {
    stub(broken, [event(1, 3, "rules")]);
    render(<AuditTrail decisionId={5} />);
    expect(await screen.findByRole("alert")).toHaveTextContent("Chain verification FAILED at event 4 (hash_mismatch)");
    expect(screen.queryByRole("status")).toBeNull();
  });

  it("shows an empty state", async () => {
    stub(verified, []);
    render(<AuditTrail decisionId={5} />);
    expect(await screen.findByText("No audit events for this decision.")).toBeInTheDocument();
  });
});
