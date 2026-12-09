import type { Metadata } from "next";
import { RepositoryWorkbench } from "@/components/workbench/repository-workbench";
export const metadata: Metadata = { title: "Dependency Analysis" };
export default function DependenciesPage() { return <RepositoryWorkbench mode="dependencies" />; }

