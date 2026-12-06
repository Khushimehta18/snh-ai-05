import type {
  Application,
  Attribution,
  AuditTrail,
  Decision,
  Finding,
  FeedbackSummary,
  Graph,
  OutcomeView,
  VerifyResult,
} from "./types";

/** An error from the backend or the network. `status` is 0 when no response arrived; `code` is the backend error code. */
export class ApiError extends Error {
  constructor(
    message: string,
    readonly status: number,
    readonly code: string,
  ) {
    super(message);
    this.name = "ApiError";
  }
}

type Json = Record<string, unknown>;
type Check<T> = (value: unknown) => T;

const isObject = (v: unknown): v is Json => typeof v === "object" && v !== null && !Array.isArray(v);

function bad(path: string, what: string): never {
  throw new ApiError(`Unexpected response from ${path}: ${what}`, 200, "invalid_response");
}

/** Accepts a JSON object that has every key listed; the type is then trusted by the caller. */
export const object = <T>(path: string, keys: string[]): Check<T> => (value) => {
  if (!isObject(value)) return bad(path, "expected an object");
  const missing = keys.filter((k) => !(k in value));
  if (missing.length) return bad(path, `missing ${missing.join(", ")}`);
  return value as T;
};

/** Accepts a JSON array whose items are objects that have every key listed. */
export const list = <T>(path: string, keys: string[]): Check<T[]> => (value) => {
  if (!Array.isArray(value)) return bad(path, "expected a list");
  const item = object<T>(path, keys);
  return value.map((v) => item(v));
};

export type Options = { fetchFn?: typeof fetch; baseUrl?: string; timeoutMs?: number };

const DEFAULT_TIMEOUT_MS = 10_000;

function baseUrl(options: Options): string {
  return options.baseUrl ?? (import.meta.env.VITE_API_BASE as string | undefined) ?? "";
}

const inFlight = new Map<string, Promise<unknown>>();

/** GET a path, map failures to ApiError and reject a body that does not have the expected shape. */
export function getJson<T>(path: string, check: Check<T>, options: Options = {}): Promise<T> {
  if (options.fetchFn) return request(path, check, options);
  // Identical requests that are already in flight share one call. Audit reads each add an event to the chain.
  const key = `${baseUrl(options)}${path}`;
  const running = inFlight.get(key);
  if (running) return (running as Promise<unknown>).then(check);
  const promise = request(path, (v) => v, options);
  inFlight.set(key, promise);
  const clear = () => inFlight.delete(key);
  promise.then(clear, clear);
  return promise.then(check);
}

async function request<T>(path: string, check: Check<T>, options: Options): Promise<T> {
  const fetchFn = options.fetchFn ?? fetch;
  let response: Response;
  try {
    response = await fetchFn(`${baseUrl(options)}${path}`, { signal: AbortSignal.timeout(options.timeoutMs ?? DEFAULT_TIMEOUT_MS) });
  } catch (e) {
    const timedOut = e instanceof DOMException && e.name === "TimeoutError";
    throw new ApiError(timedOut ? `Request to ${path} timed out` : `Backend not reachable: ${(e as Error).message}`, 0, "network_error");
  }
  let body: unknown = null;
  try {
    body = await response.json();
  } catch {
    if (response.ok) return bad(path, "body is not JSON");
  }
  if (!response.ok) {
    const err = isObject(body) && isObject(body.error) ? body.error : {};
    const message = typeof err.message === "string" ? err.message : `Backend returned ${response.status}`;
    throw new ApiError(message, response.status, typeof err.code === "string" ? err.code : "http_error");
  }
  return check(body);
}

const decisionKeys = ["id", "application_id", "label", "reason_code", "reason", "rules_version", "as_of", "rule_results"];

export const api = {
  application: (id: number, o?: Options) =>
    getJson<Application>(`/applications/${id}`, object("/applications/{id}", ["id", "stated_income", "requested_amount", "evidence_count"]), o),
  decisions: (applicationId: number, o?: Options) =>
    getJson<Decision[]>(`/applications/${applicationId}/decisions`, list("/applications/{id}/decisions", decisionKeys), o),
  decision: (applicationId: number, o?: Options) =>
    getJson<Decision>(`/applications/${applicationId}/decision`, object("/applications/{id}/decision", decisionKeys), o),
  findings: (applicationId: number, o?: Options) =>
    getJson<Finding[]>(`/applications/${applicationId}/findings`, list("/applications/{id}/findings", ["id", "kind", "severity", "evidence_ids", "details"]), o),
  graph: (applicationId: number, o?: Options) =>
    getJson<Graph>(`/applications/${applicationId}/graph`, object("/applications/{id}/graph", ["application", "evidence", "edges"]), o),
  audit: (decisionId: number, o?: Options) =>
    getJson<AuditTrail>(`/decisions/${decisionId}/audit`, object("/decisions/{id}/audit", ["decision_id", "events"]), o),
  verifyAudit: (o?: Options) =>
    getJson<VerifyResult>("/audit/verify", object("/audit/verify", ["ok", "chain", "anchor"]), o),
  outcome: (decisionId: number, o?: Options) =>
    getJson<OutcomeView>(`/decisions/${decisionId}/outcome`, object("/decisions/{id}/outcome", ["outcome", "correct", "history"]), o),
  attribution: (decisionId: number, o?: Options) =>
    getJson<Attribution>(`/decisions/${decisionId}/attribution`, object("/decisions/{id}/attribution", ["primary_cause", "evidence"]), o),
  feedbackSummary: (o?: Options) =>
    getJson<FeedbackSummary>("/feedback/summary", object("/feedback/summary", ["decisions", "with_outcome", "pending", "by_label"]), o),
};

/** The path of the JSON export, for a download link. */
export const exportPath = (decisionId: number): string => `${baseUrl({})}/decisions/${decisionId}/audit/export`;
