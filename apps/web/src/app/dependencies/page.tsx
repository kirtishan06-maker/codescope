import type { Metadata } from "next";
import { PlaceholderSection } from "@/components/ui/placeholder-section";

export const metadata: Metadata = {
  title: "Dependency Analysis",
};

export default function DependenciesPage() {
  return (
    <PlaceholderSection
      title="Dependency Analysis"
      milestoneLabel="Upcoming Milestone"
      summary="Inspect syntax-aware symbols, typed dependency edges, cycles, and topological ordering."
      capabilities={[
        "Tree-sitter symbol extraction across modules, classes, and functions.",
        "Strongly connected components (SCC) and dependency cycle detection.",
        "Topological ordering and structural fan-in/fan-out inspection.",
      ]}
    />
  );
}
