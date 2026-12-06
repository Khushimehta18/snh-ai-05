// Runs only when VITE_E2E_SEED (JSON printed by scripts/seed_demo.py) and VITE_API_BASE point at a real backend.
// Run: VITE_API_BASE=http://127.0.0.1:8769 VITE_E2E_SEED="$(cat seed.json)" npm test -- e2e
import { render, screen, within } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { api } from "../api/client";
import AuditTrail from "../pages/AuditTrail";
import DecisionDetail from "../pages/DecisionDetail";
import EvidenceGraph from "../pages/EvidenceGraph";
import OutcomePanel from "../pages/OutcomePanel";

type Seed = Record<string, { application_id: number; decision_id: number; label: string }>;
const seed: Seed | null = import.meta.env.VITE_E2E_SEED ? (JSON.parse(import.meta.env.VITE_E2E_SEED as string) as Seed) : null;

async function renderRecord(key: string) {
  const s = seed![key];
  const decision = await api.decision(s.application_id);
  render(
    <>
      <DecisionDetail decision={decision} />
      <EvidenceGraph applicationId={s.application_id} />
      <AuditTrail decisionId={decision.id} />
      <OutcomePanel decisionId={decision.id} />
    </>,
  );
  return { decision, s };
}

describe.skipIf(!seed)("demo scenarios against a real backend", { timeout: 40000 }, () => {
  it.each([
    ["S1", "APPROVE"],
    ["S2", "REFER"],
    ["S3", "REFER"],
    ["S4", "APPROVE"],
    ["S5", "APPROVE"],
  ])("%s renders a full record with label %s", async (key, label) => {
    const { decision } = await renderRecord(key);
    expect(decision.label).toBe(label);
    const detail = screen.getByRole("region", { name: "Decision detail" });
    expect(within(detail).getByRole("heading", { name: new RegExp(`${label}`) })).toBeInTheDocument();
    expect(await screen.findByRole("list", { name: "Evidence" }, { timeout: 10000 })).toBeInTheDocument();
    expect(await screen.findByRole("list", { name: "Audit events" }, { timeout: 10000 })).toBeInTheDocument();
    expect(await screen.findByRole("status", {}, { timeout: 10000 })).toHaveTextContent("Chain verified");
    expect(await screen.findByRole("list", { name: "Policy results" })).toBeInTheDocument();
    expect(await screen.findByText(/Feedback summary/, {}, { timeout: 10000 })).toBeInTheDocument();
  });

  it("S2 shows a contradicts edge and a finding", async () => {
    await renderRecord("S2");
    expect(await screen.findByRole("list", { name: "Edges" }, { timeout: 10000 })).toHaveTextContent("CONTRADICTS");
    expect(await screen.findByRole("list", { name: "Findings" }, { timeout: 10000 })).toHaveTextContent("income_mismatch");
  });

  it("S3 lists the missing document", async () => {
    await renderRecord("S3");
    expect(screen.getByRole("list", { name: "Missing information" })).toHaveTextContent("bank_statement");
  });

  it("S4 flags the injected text and shows it as text", async () => {
    const { container } = (await renderRecord("S4"), { container: document.body });
    expect(await screen.findByRole("note", {}, { timeout: 10000 })).toHaveTextContent("Flagged");
    expect(container.querySelector("script")).toBeNull();
  });

  it("S1 right and S5 wrong outcomes are shown, S5 with its cause", async () => {
    await renderRecord("S1");
    expect(await screen.findByText(/decision was right/, {}, { timeout: 10000 })).toBeInTheDocument();
  });

  it("S5 shows the attributed cause", async () => {
    await renderRecord("S5");
    expect(await screen.findByText(/Attributed cause/, {}, { timeout: 10000 })).toBeInTheDocument();
    expect(screen.getByText(/decision was wrong/)).toBeInTheDocument();
  });
});
