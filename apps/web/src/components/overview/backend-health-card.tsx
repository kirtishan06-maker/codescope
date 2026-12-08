"use client";

import { useEffect, useRef, useState } from "react";
import { Badge } from "@/components/ui/badge";
import { Card, CardBody, CardHeader } from "@/components/ui/card";
import { fetchBackendHealth, type HealthResponse } from "@/lib/api/health";
import { getApiBaseUrl } from "@/lib/config";

type HealthState =
  | { status: "loading" }
  | { status: "success"; data: HealthResponse }
  | { status: "offline"; message: string }
  | { status: "http_error"; httpStatus: number; message: string }
  | { status: "malformed_response"; httpStatus: number; message: string };

function formatTimestamp(isoTimestamp: string): string {
  const parsed = new Date(isoTimestamp);
  if (Number.isNaN(parsed.getTime())) {
    return isoTimestamp;
  }
  return parsed.toLocaleString();
}

async function resolveHealthState(apiBaseUrl: string, signal: AbortSignal): Promise<HealthState> {
  try {
    const result = await fetchBackendHealth({ signal });
    if (result.ok) {
      return { status: "success", data: result.data };
    }
    if (result.kind === "offline") {
      return { status: "offline", message: result.message };
    }
    if (result.kind === "http_error") {
      return {
        status: "http_error",
        httpStatus: result.status,
        message: result.message,
      };
    }
    return {
      status: "malformed_response",
      httpStatus: result.status,
      message: result.message,
    };
  } catch (error: unknown) {
    if (error instanceof DOMException && error.name === "AbortError") {
      return { status: "loading" };
    }
    return {
      status: "offline",
      message: `Unexpected error while contacting ${apiBaseUrl}.`,
    };
  }
}

export function BackendHealthCard() {
  const apiBaseUrl = getApiBaseUrl();
  const [healthState, setHealthState] = useState<HealthState>({ status: "loading" });
  const activeControllerRef = useRef<AbortController | null>(null);

  useEffect(() => {
    const controller = new AbortController();
    activeControllerRef.current = controller;

    void resolveHealthState(apiBaseUrl, controller.signal).then((nextState) => {
      if (!controller.signal.aborted) {
        setHealthState(nextState);
      }
    });

    return () => {
      controller.abort();
      if (activeControllerRef.current === controller) {
        activeControllerRef.current = null;
      }
    };
  }, [apiBaseUrl]);

  const handleRecheck = () => {
    activeControllerRef.current?.abort();
    const controller = new AbortController();
    activeControllerRef.current = controller;
    setHealthState({ status: "loading" });

    void resolveHealthState(apiBaseUrl, controller.signal).then((nextState) => {
      if (!controller.signal.aborted) {
        setHealthState(nextState);
      }
    });
  };

  const badge = (() => {
    switch (healthState.status) {
      case "loading":
        return <Badge tone="info">Checking</Badge>;
      case "success":
        return <Badge tone="success">Connected</Badge>;
      case "offline":
        return <Badge tone="warning">Offline</Badge>;
      case "http_error":
        return <Badge tone="danger">HTTP {healthState.httpStatus}</Badge>;
      case "malformed_response":
        return <Badge tone="danger">Invalid Payload</Badge>;
    }
  })();

  return (
    <Card>
      <CardHeader
        title="Backend API Connection"
        description={`Health check via GET ${apiBaseUrl}/api/v1/health`}
        action={
          <div className="flex items-center gap-2">
            {badge}
            <button
              type="button"
              onClick={handleRecheck}
              disabled={healthState.status === "loading"}
              className="inline-flex items-center rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-xs font-medium text-slate-700 transition hover:bg-slate-50 disabled:cursor-not-allowed disabled:opacity-60 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-sky-600"
            >
              {healthState.status === "loading" ? "Checking..." : "Re-check"}
            </button>
          </div>
        }
      />

      <CardBody>
        <div aria-live="polite" className="space-y-3">
          {healthState.status === "loading" ? (
            <p className="text-sm text-slate-600">
              Querying the FastAPI health endpoint at{" "}
              <code className="rounded bg-slate-100 px-1.5 py-0.5 font-mono text-xs text-slate-800">
                {apiBaseUrl}
              </code>
              ...
            </p>
          ) : null}

          {healthState.status === "success" ? (
            <dl className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-4">
              <div className="rounded-lg border border-slate-100 bg-slate-50 p-3">
                <dt className="text-xs font-medium text-slate-500">Service</dt>
                <dd className="mt-1 font-mono text-sm font-semibold text-slate-900">
                  {healthState.data.service}
                </dd>
              </div>
              <div className="rounded-lg border border-slate-100 bg-slate-50 p-3">
                <dt className="text-xs font-medium text-slate-500">Environment</dt>
                <dd className="mt-1 font-mono text-sm font-semibold text-slate-900">
                  {healthState.data.environment}
                </dd>
              </div>
              <div className="rounded-lg border border-slate-100 bg-slate-50 p-3">
                <dt className="text-xs font-medium text-slate-500">API Version</dt>
                <dd className="mt-1 font-mono text-sm font-semibold text-slate-900">
                  {healthState.data.version}
                </dd>
              </div>
              <div className="rounded-lg border border-slate-100 bg-slate-50 p-3">
                <dt className="text-xs font-medium text-slate-500">Last Reported</dt>
                <dd className="mt-1 text-sm font-medium text-slate-900">
                  {formatTimestamp(healthState.data.timestamp)}
                </dd>
              </div>
            </dl>
          ) : null}

          {healthState.status === "offline" ? (
            <div className="rounded-lg border border-amber-200 bg-amber-50/70 p-3.5 text-sm text-amber-900">
              <p className="font-medium">Backend unreachable</p>
              <p className="mt-1 text-amber-800">{healthState.message}</p>
            </div>
          ) : null}

          {healthState.status === "http_error" ? (
            <div className="rounded-lg border border-rose-200 bg-rose-50/70 p-3.5 text-sm text-rose-900">
              <p className="font-medium">Backend returned HTTP {healthState.httpStatus}</p>
              <p className="mt-1 text-rose-800">{healthState.message}</p>
            </div>
          ) : null}

          {healthState.status === "malformed_response" ? (
            <div className="rounded-lg border border-rose-200 bg-rose-50/70 p-3.5 text-sm text-rose-900">
              <p className="font-medium">Malformed health response</p>
              <p className="mt-1 text-rose-800">{healthState.message}</p>
            </div>
          ) : null}
        </div>
      </CardBody>
    </Card>
  );
}
