import Link from "next/link";
import { Card, CardBody, CardHeader } from "@/components/ui/card";

export function OnboardingEmptyState() {
  return (
    <Card>
      <CardHeader
        title="No repository has been analyzed yet"
        description="Connect a source repository to begin deterministic symbol extraction and dependency mapping."
      />
      <CardBody className="space-y-5">
        <div className="rounded-lg border border-dashed border-slate-300 bg-slate-50/70 p-5">
          <h3 className="text-sm font-semibold text-slate-900">
            Ready for repository onboarding
          </h3>
          <p className="mt-1.5 max-w-2xl text-sm leading-6 text-slate-600">
            CodeScope analyzes repositories as read-only snapshots—never executing arbitrary
            repository code. Once repository ingestion is enabled in the upcoming milestone, you
            will be able to register a repository, extract symbols with Tree-sitter, inspect typed
            dependency graphs, and rank change-impact paths.
          </p>

          <div className="mt-4 flex flex-wrap items-center gap-3">
            <Link
              href="/repositories"
              className="inline-flex items-center rounded-lg bg-slate-900 px-4 py-2 text-sm font-medium text-white shadow-xs transition hover:bg-slate-800 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-sky-600"
            >
              Onboard a repository
            </Link>
            <Link
              href="/settings"
              className="inline-flex items-center rounded-lg border border-slate-300 bg-white px-4 py-2 text-sm font-medium text-slate-700 transition hover:bg-slate-50 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-sky-600"
            >
              Review API settings
            </Link>
          </div>
        </div>
      </CardBody>
    </Card>
  );
}
