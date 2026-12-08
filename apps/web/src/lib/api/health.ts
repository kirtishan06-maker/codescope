import { requestJson, type ApiResult, type RequestOptions } from "@/lib/api/client";

export interface HealthResponse {
  status: "ok";
  service: string;
  version: string;
  environment: string;
  timestamp: string;
}

function isNonEmptyString(value: unknown): value is string {
  return typeof value === "string" && value.trim().length > 0;
}

export function isHealthResponse(value: unknown): value is HealthResponse {
  if (typeof value !== "object" || value === null || Array.isArray(value)) {
    return false;
  }

  const candidate = value as Record<string, unknown>;
  if (candidate.status !== "ok") {
    return false;
  }

  if (
    !isNonEmptyString(candidate.service) ||
    !isNonEmptyString(candidate.version) ||
    !isNonEmptyString(candidate.environment) ||
    !isNonEmptyString(candidate.timestamp)
  ) {
    return false;
  }

  return !Number.isNaN(Date.parse(candidate.timestamp));
}

export async function fetchBackendHealth(
  options?: RequestOptions,
): Promise<ApiResult<HealthResponse>> {
  return requestJson<HealthResponse>("/api/v1/health", isHealthResponse, options);
}
