import { afterEach, describe, expect, it, vi } from "vitest";
import { api, ApiError, exportPath } from "./client";

const reply = (body: unknown, status = 200) =>
  vi.fn().mockResolvedValue({ ok: status < 400, status, json: async () => body }) as unknown as typeof fetch;

const decision = { id: 3, application_id: 1, label: "APPROVE", reason_code: "ok", reason: "r", rules_version: "rules-v2", as_of: "2026-12-01", rule_results: [] };

afterEach(() => vi.unstubAllGlobals());

describe("api client", () => {
  it("shares one call between identical requests that are in flight", async () => {
    const fetchMock = vi.fn(async () => ({ ok: true, status: 200, json: async () => ({ ok: true, chain: {}, anchor: {} }) }));
    vi.stubGlobal("fetch", fetchMock);
    const [a, b] = await Promise.all([api.verifyAudit(), api.verifyAudit()]);
    expect(a).toEqual(b);
    expect(fetchMock).toHaveBeenCalledTimes(1);
    await api.verifyAudit();
    expect(fetchMock).toHaveBeenCalledTimes(2);
  });

  it("returns a typed decision", async () => {
    const fetchFn = reply(decision);
    const result = await api.decision(1, { fetchFn, baseUrl: "http://x" });
    expect(result.label).toBe("APPROVE");
    expect(fetchFn).toHaveBeenCalledWith("http://x/applications/1/decision", expect.anything());
  });

  it("returns a list of decisions", async () => {
    expect(await api.decisions(1, { fetchFn: reply([decision]) })).toHaveLength(1);
  });

  it("maps a backend error body to an ApiError with its code", async () => {
    const fetchFn = reply({ error: { code: "not_found", message: "application 9 not found", details: null } }, 404);
    await expect(api.application(9, { fetchFn })).rejects.toMatchObject({ status: 404, code: "not_found", message: "application 9 not found" });
  });

  it("falls back to the status when the error body is not JSON", async () => {
    const fetchFn = vi.fn().mockResolvedValue({ ok: false, status: 502, json: async () => Promise.reject(new Error("x")) }) as unknown as typeof fetch;
    await expect(api.feedbackSummary({ fetchFn })).rejects.toMatchObject({ status: 502, message: "Backend returned 502" });
  });

  it("maps a network failure to an ApiError with status 0", async () => {
    const fetchFn = vi.fn().mockRejectedValue(new Error("down")) as unknown as typeof fetch;
    const error = await api.verifyAudit({ fetchFn }).catch((e: unknown) => e);
    expect(error).toBeInstanceOf(ApiError);
    expect(error).toMatchObject({ status: 0, code: "network_error" });
  });

  it("rejects a response with a missing key", async () => {
    await expect(api.decision(1, { fetchFn: reply({ id: 3 }) })).rejects.toMatchObject({ code: "invalid_response" });
  });

  it("rejects a list that is not a list and an object that is not an object", async () => {
    await expect(api.decisions(1, { fetchFn: reply({}) })).rejects.toMatchObject({ code: "invalid_response" });
    await expect(api.graph(1, { fetchFn: reply([]) })).rejects.toMatchObject({ code: "invalid_response" });
  });

  it("rejects a successful response whose body is not JSON", async () => {
    const fetchFn = vi.fn().mockResolvedValue({ ok: true, status: 200, json: async () => Promise.reject(new Error("x")) }) as unknown as typeof fetch;
    await expect(api.verifyAudit({ fetchFn })).rejects.toMatchObject({ code: "invalid_response" });
  });

  it("builds the export path", () => {
    expect(exportPath(4)).toMatch(/\/decisions\/4\/audit\/export$/);
  });
});
