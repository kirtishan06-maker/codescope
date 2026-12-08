import type { Metadata } from "next";
import { PlaceholderSection } from "@/components/ui/placeholder-section";

export const metadata: Metadata = {
  title: "Impact Analysis",
};

export default function ImpactPage() {
  return (
    <PlaceholderSection
      title="Impact Analysis"
      milestoneLabel="Upcoming Milestone"
      summary="Trace downstream reachability, blast radius, and affected-test rankings for code changes."
      capabilities={[
        "Deterministic BFS/DFS reachability from modified symbols or files.",
        "Ranked change-impact paths explaining why downstream targets are affected.",
        "Prioritized test selection based on dependency proximity.",
      ]}
    />
  );
}
