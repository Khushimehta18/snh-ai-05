import { render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import type { Decision } from "../api/types";
import DecisionDetail from "./DecisionDetail";

afterEach(() => vi.unstubAllGlobals());

const base: Decision = {
  id: 7, application_id: 1, label: "REFER", reason_code: "missing_evidence", reason: "A required document is missing.",
  rules_version: "rules-v2", as_of: "2026-12-01", snapshot: { missing_documents: ["bank_statement"] }, created_at: "t",
  rule_results: [{ rule_id: "completeness", rule_version: "1", outcome: "fail", inputs: {}, explanation: "bank_statement missing" }],
  confidence: {
    id: 1, decision_id: 7, evidence_confidence: 0.5, decision_confidence: 0.4, bucket: "0.3-0.5", formula_version: "f1", calibrator_version: "c1",
    components: { reliability: 0.9, coverage: 0.5, freshness: 1, consistency: 1 }, prior_alpha: 1, prior_beta: 1, bucket_correct: 0, bucket_total: 0, calibrated: false, created_at: "t",
  },
};

const stubFindings = (body: unknown, status = 200) =>
  vi.stubGlobal("fetch", vi.fn(async () => ({ ok: status < 400, status, json: async () => body })));

describe("DecisionDetail", () => {
  it("shows label, confidence parts, rules, missing information and findings", async () => {
    stubFindings([{ id: 1, kind: "income_mismatch", severity: "high", evidence_ids: [2, 3], details: { gap: 0.4 } }]);
    render(<DecisionDetail decision={base} />);
    expect(screen.getByRole("heading", { name: /Decision 7: REFER/ })).toBeInTheDocument();
    expect(screen.getByText(/Not calibrated yet/)).toBeInTheDocument();
    expect(screen.getByRole("list", { name: "Confidence components" })).toHaveTextContent("coverage: 50%");
    expect(screen.getByRole("list", { name: "Policy results" })).toHaveTextContent("completeness fail");
    expect(screen.getByRole("list", { name: "Missing information" })).toHaveTextContent("bank_statement");
    expect(await screen.findByRole("list", { name: "Findings" })).toHaveTextContent("income_mismatch (high) on evidence 2, 3");
  });

  it("renders APPROVE with nothing missing and no findings", async () => {
    stubFindings([]);
    render(<DecisionDetail decision={{ ...base, label: "APPROVE", snapshot: {}, confidence: null }} />);
    expect(screen.getByRole("heading", { name: /APPROVE/ })).toBeInTheDocument();
    expect(screen.getByText("No required document is missing.")).toBeInTheDocument();
    expect(screen.getByText(/No confidence record/)).toBeInTheDocument();
    expect(await screen.findByText("No conflicts or findings.")).toBeInTheDocument();
  });

  it("shows an error when findings cannot be loaded", async () => {
    stubFindings({ error: { code: "storage_error", message: "boom" } }, 500);
    render(<DecisionDetail decision={base} />);
    expect(await screen.findByRole("alert")).toHaveTextContent("boom");
  });
});
