import type { Metadata } from "next";
import { PlaceholderSection } from "@/components/ui/placeholder-section";

export const metadata: Metadata = {
  title: "Metrics",
};

export default function MetricsPage() {
  return (
    <PlaceholderSection
      title="Metrics"
      milestoneLabel="Upcoming Milestone"
      summary="Review explainable complexity, coupling, and architectural hotspot indicators."
      capabilities={[
        "Per-symbol and per-module complexity measurements derived from AST structure.",
        "Afferent/efferent coupling and instability indicators.",
        "Deterministic hotspot scoring grounded in graph centrality and complexity.",
      ]}
    />
  );
}
