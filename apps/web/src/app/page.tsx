import type { Metadata } from "next";
import { BackendHealthCard } from "@/components/overview/backend-health-card";
import { OnboardingEmptyState } from "@/components/overview/onboarding-empty-state";
import { Badge } from "@/components/ui/badge";
import { Card, CardBody } from "@/components/ui/card";

export const metadata: Metadata = {
  title: "Overview",
};

export default function OverviewPage() {
  return (
    <div className="space-y-6">
      <Card>
        <CardBody className="space-y-3 py-6">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <Badge tone="info">CodeScope Platform</Badge>
            <span className="text-xs font-medium text-slate-500">
              Deterministic analysis first
            </span>
          </div>
          <h1 className="text-2xl font-semibold tracking-tight text-slate-900 sm:text-3xl">
            Repository Intelligence &amp; Change-Impact Analysis
          </h1>
          <p className="max-w-3xl text-sm leading-6 text-slate-600">
            CodeScope inspects source repositories using syntax-aware parsing, constructs typed
            dependency graphs, computes reachability and change-impact paths, and calculates
            explainable complexity and coupling metrics before layering evidence-grounded AI
            explanations.
          </p>
        </CardBody>
      </Card>

      <BackendHealthCard />

      <OnboardingEmptyState />
    </div>
  );
}
