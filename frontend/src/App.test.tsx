import { render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import App from "./App";
import { fetchHealth } from "./health";

afterEach(() => vi.unstubAllGlobals());

describe("health", () => {
  it("shows backend status", async () => {
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue({ ok: true, json: async () => ({ status: "ok", llm_provider: "recorded" }) }));
    render(<App />);
    expect(await screen.findByText(/Backend status: ok/)).toBeInTheDocument();
  });

  it("shows an error when the backend answers with a failure", async () => {
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue({ ok: false, status: 500 }));
    render(<App />);
    expect(await screen.findByRole("alert")).toHaveTextContent("Backend returned 500");
  });

  it("shows an error when the backend is unreachable", async () => {
    vi.stubGlobal("fetch", vi.fn().mockRejectedValue(new Error("network down")));
    render(<App />);
    expect(await screen.findByRole("alert")).toHaveTextContent("network down");
  });

  it("fetchHealth rejects on a non-ok response", async () => {
    await expect(fetchHealth(vi.fn().mockResolvedValue({ ok: false, status: 503 }) as unknown as typeof fetch)).rejects.toThrow("503");
  });
});
