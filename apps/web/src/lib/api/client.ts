import { getApiBaseUrl } from "@/lib/config";

export type ApiErrorKind = "offline" | "http_error" | "malformed_response";
export type ApiResult<T> =
  | { ok: true; status: number; data: T }
  | { ok: false; kind: "offline"; message: string }
  | { ok: false; kind: "http_error"; status: number; message: string }
  | { ok: false; kind: "malformed_response"; status: number; message: string };

export interface RequestOptions {
  signal?: AbortSignal;
  timeoutMs?: number;
  method?: "GET" | "POST";
  body?: unknown;
}

const DEFAULT_TIMEOUT_MS = 15000;

function extractDetail(payload: unknown): string | null {
  if (typeof payload !== "object" || payload === null) return null;
  const detail = (payload as Record<string, unknown>).detail;
  return typeof detail === "string" && detail.trim() ? detail.trim() : null;
}

export async function requestJson<T>(
  path: string,
  validate: (value: unknown) => value is T,
  options: RequestOptions = {},
): Promise<ApiResult<T>> {
  const baseUrl = getApiBaseUrl();
  const normalizedPath = path.startsWith("/") ? path : `/${path}`;
  const timeoutController = new AbortController();
  const timeoutMs = options.timeoutMs ?? DEFAULT_TIMEOUT_MS;
  let timedOut = false;
  const timer = setTimeout(() => {
    timedOut = true;
    timeoutController.abort();
  }, timeoutMs);
  const onCallerAbort = () => timeoutController.abort();

  if (options.signal) {
    if (options.signal.aborted) {
      clearTimeout(timer);
      throw new DOMException("Request aborted", "AbortError");
    }
    options.signal.addEventListener("abort", onCallerAbort, { once: true });
  }

  try {
    const method = options.method ?? "GET";
    const response = await fetch(`${baseUrl}${normalizedPath}`, {
      method,
      headers: {
        Accept: "application/json",
        ...(options.body !== undefined ? { "Content-Type": "application/json" } : {}),
      },
      ...(options.body !== undefined ? { body: JSON.stringify(options.body) } : {}),
      cache: "no-store",
      signal: timeoutController.signal,
    });

    if (!response.ok) {
      let detail: string | null = null;
      try {
        detail = extractDetail(await response.json());
      } catch {
        // Non-JSON error bodies are possible for proxies and server errors.
      }
      return {
        ok: false,
        kind: "http_error",
        status: response.status,
        message: detail ?? `Backend returned HTTP ${response.status}${response.statusText ? ` ${response.statusText}` : ""}.`,
      };
    }

    let payload: unknown;
    try {
      payload = await response.json();
    } catch {
      return { ok: false, kind: "malformed_response", status: response.status, message: "Backend responded with invalid JSON." };
    }
    if (!validate(payload)) {
      return { ok: false, kind: "malformed_response", status: response.status, message: "Backend response did not match the expected schema." };
    }
    return { ok: true, status: response.status, data: payload };
  } catch {
    if (options.signal?.aborted) throw new DOMException("Request aborted", "AbortError");
    return {
      ok: false,
      kind: "offline",
      message: timedOut
        ? `Backend request timed out after ${timeoutMs}ms (${baseUrl}).`
        : `Unable to reach backend at ${baseUrl}. Check that the API is running and CORS permits this origin.`,
    };
  } finally {
    clearTimeout(timer);
    options.signal?.removeEventListener("abort", onCallerAbort);
  }
}

