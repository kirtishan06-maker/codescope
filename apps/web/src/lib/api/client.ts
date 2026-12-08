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
}

const DEFAULT_TIMEOUT_MS = 5000;

function extractDetail(payload: unknown): string | null {
  if (typeof payload !== "object" || payload === null) {
    return null;
  }
  const detail = (payload as Record<string, unknown>).detail;
  return typeof detail === "string" && detail.trim().length > 0 ? detail.trim() : null;
}

export async function requestJson<T>(
  path: string,
  validate: (value: unknown) => value is T,
  options: RequestOptions = {},
): Promise<ApiResult<T>> {
  const baseUrl = getApiBaseUrl();
  const normalizedPath = path.startsWith("/") ? path : `/${path}`;
  const url = `${baseUrl}${normalizedPath}`;

  const timeoutController = new AbortController();
  const timeoutMs = options.timeoutMs ?? DEFAULT_TIMEOUT_MS;
  let timedOut = false;

  const timer = setTimeout(() => {
    timedOut = true;
    timeoutController.abort();
  }, timeoutMs);

  const onCallerAbort = () => {
    timeoutController.abort();
  };

  if (options.signal) {
    if (options.signal.aborted) {
      clearTimeout(timer);
      throw new DOMException("Request aborted", "AbortError");
    }
    options.signal.addEventListener("abort", onCallerAbort, { once: true });
  }

  try {
    const response = await fetch(url, {
      method: "GET",
      headers: {
        Accept: "application/json",
      },
      cache: "no-store",
      signal: timeoutController.signal,
    });

    if (!response.ok) {
      let detail: string | null = null;
      try {
        const errorBody: unknown = await response.json();
        detail = extractDetail(errorBody);
      } catch {
        // Non-JSON error bodies are expected for some proxy or server errors.
      }
      const statusLabel = response.statusText ? ` ${response.statusText}` : "";
      return {
        ok: false,
        kind: "http_error",
        status: response.status,
        message: detail ?? `Backend returned HTTP ${response.status}${statusLabel}.`,
      };
    }

    let rawPayload: unknown;
    try {
      rawPayload = await response.json();
    } catch {
      return {
        ok: false,
        kind: "malformed_response",
        status: response.status,
        message: "Backend responded with invalid JSON.",
      };
    }

    if (!validate(rawPayload)) {
      return {
        ok: false,
        kind: "malformed_response",
        status: response.status,
        message: "Backend response did not match the expected schema.",
      };
    }

    return {
      ok: true,
      status: response.status,
      data: rawPayload,
    };
  } catch (error: unknown) {
    if (options.signal?.aborted) {
      throw error;
    }
    if (timedOut) {
      return {
        ok: false,
        kind: "offline",
        message: `Backend request timed out after ${timeoutMs}ms (${baseUrl}).`,
      };
    }
    return {
      ok: false,
      kind: "offline",
      message: `Unable to reach backend at ${baseUrl}. Ensure the API server is running and CORS allows this origin.`,
    };
  } finally {
    clearTimeout(timer);
    options.signal?.removeEventListener("abort", onCallerAbort);
  }
}
