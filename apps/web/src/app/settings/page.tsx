import type { Metadata } from "next";
import { BackendHealthCard } from "@/components/overview/backend-health-card";
import { Card, CardBody, CardHeader } from "@/components/ui/card";
import { DEFAULT_API_BASE_URL, getApiBaseUrl } from "@/lib/config";

export const metadata: Metadata = {
  title: "Settings",
};

export default function SettingsPage() {
  const apiBaseUrl = getApiBaseUrl();

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-semibold tracking-tight text-slate-900">Settings</h1>
        <p className="mt-1 text-sm text-slate-600">
          Frontend runtime configuration and backend connectivity diagnostics.
        </p>
      </div>

      <Card>
        <CardHeader
          title="API Configuration"
          description="Configured at build/runtime via NEXT_PUBLIC_API_BASE_URL."
        />
        <CardBody>
          <dl className="grid grid-cols-1 gap-4 sm:grid-cols-2">
            <div className="rounded-lg border border-slate-100 bg-slate-50 p-3.5">
              <dt className="text-xs font-medium text-slate-500">Active API Base URL</dt>
              <dd className="mt-1 break-all font-mono text-sm font-medium text-slate-900">
                {apiBaseUrl}
              </dd>
            </div>
            <div className="rounded-lg border border-slate-100 bg-slate-50 p-3.5">
              <dt className="text-xs font-medium text-slate-500">Local Development Default</dt>
              <dd className="mt-1 break-all font-mono text-sm font-medium text-slate-900">
                {DEFAULT_API_BASE_URL}
              </dd>
            </div>
          </dl>
        </CardBody>
      </Card>

      <BackendHealthCard />
    </div>
  );
}
