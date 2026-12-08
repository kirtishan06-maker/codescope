import Link from "next/link";
import { Badge } from "@/components/ui/badge";
import { Card, CardBody, CardHeader } from "@/components/ui/card";

interface PlaceholderSectionProps {
  title: string;
  milestoneLabel: string;
  summary: string;
  capabilities: string[];
}

export function PlaceholderSection({
  title,
  milestoneLabel,
  summary,
  capabilities,
}: PlaceholderSectionProps) {
  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight text-slate-900">{title}</h1>
          <p className="mt-1 text-sm text-slate-600">{summary}</p>
        </div>
        <Badge tone="neutral">{milestoneLabel}</Badge>
      </div>

      <Card>
        <CardHeader
          title="No repository data available yet"
          description="This workspace view is reserved for an upcoming deterministic analysis milestone."
        />
        <CardBody className="space-y-4">
          <p className="text-sm text-slate-700">
            CodeScope does not display synthetic graphs, sample metrics, or placeholder scan
            results. Once repository ingestion and static analysis are enabled, this page will
            surface verified findings:
          </p>
          <ul className="list-disc space-y-1.5 pl-5 text-sm text-slate-600">
            {capabilities.map((item) => (
              <li key={item}>{item}</li>
            ))}
          </ul>
          <div className="pt-2">
            <Link
              href="/"
              className="inline-flex items-center rounded-lg border border-slate-300 bg-white px-3.5 py-2 text-sm font-medium text-slate-700 transition hover:bg-slate-50 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-sky-600"
            >
              Return to Overview
            </Link>
          </div>
        </CardBody>
      </Card>
    </div>
  );
}
