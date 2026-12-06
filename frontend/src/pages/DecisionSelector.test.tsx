import { fireEvent, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import DecisionSelector from "./DecisionSelector";

afterEach(() => vi.unstubAllGlobals());

const decision = { id: 7, application_id: 1, label: "REFER", reason_code: "c", reason: "r", rules_version: "rules-v2", as_of: "2026-12-01", rule_results: [] };
const application = { id: 1, stated_income: 1, requested_amount: 1, evidence_count: 2 };

function stub(routes: Record<string, { status?: number; body: unknown }>) {
  vi.stubGlobal("fetch", vi.fn(async (url: string) => {
    const r = routes[url];
    if (!r) return { ok: false, status: 404, json: async () => ({ error: { code: "not_found", message: "not found" } }) };
    const status = r.status ?? 200;
    return { ok: status < 400, status, json: async () => r.body };
  }));
}

const search = (id: string) => {
  fireEvent.change(screen.getByLabelText(/Application id/), { target: { value: id } });
  fireEvent.click(screen.getByRole("button", { name: "Find decisions" }));
};

describe("DecisionSelector", () => {
  it("lists decisions and selects one", async () => {
    stub({ "/applications/1": { body: application }, "/applications/1/decisions": { body: [decision] } });
    const onSelect = vi.fn();
    render(<DecisionSelector onSelect={onSelect} />);
    search("1");
    fireEvent.click(await screen.findByRole("button", { name: /Decision 7: REFER/ }));
    expect(onSelect).toHaveBeenCalledWith(1, expect.objectContaining({ id: 7 }));
  });

  it("shows an empty state", async () => {
    stub({ "/applications/1": { body: application }, "/applications/1/decisions": { body: [] } });
    render(<DecisionSelector onSelect={vi.fn()} />);
    search("1");
    expect(await screen.findByText(/has no decision yet/)).toBeInTheDocument();
  });

  it("shows an error for an unknown application", async () => {
    stub({ "/applications/9": { status: 404, body: { error: { code: "not_found", message: "application 9 not found" } } } });
    render(<DecisionSelector onSelect={vi.fn()} />);
    search("9");
    expect(await screen.findByRole("alert")).toHaveTextContent("application 9 not found");
  });

  it("disables the search for an invalid id", () => {
    render(<DecisionSelector onSelect={vi.fn()} />);
    fireEvent.change(screen.getByLabelText(/Application id/), { target: { value: "abc" } });
    expect(screen.getByRole("button", { name: "Find decisions" })).toBeDisabled();
  });
});
