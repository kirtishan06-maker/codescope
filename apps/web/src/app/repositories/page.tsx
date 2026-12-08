import type { Metadata } from "next";
import { PlaceholderSection } from "@/components/ui/placeholder-section";

export const metadata: Metadata = {
  title: "Repositories",
};

export default function RepositoriesPage() {
  return (
    <PlaceholderSection
      title="Repositories"
      milestoneLabel="Upcoming Milestone"
      summary="Register, validate, and manage source repositories for read-only static analysis."
      capabilities={[
        "Secure repository ingestion with path-traversal and size guardrails.",
        "Content-hash caching for incremental re-analysis.",
        "Background job tracking with retry and idempotency status.",
      ]}
    />
  );
}
