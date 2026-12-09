import type { Metadata } from "next";
import { RepositoryWorkbench } from "@/components/workbench/repository-workbench";
export const metadata: Metadata = { title: "Impact Analysis" };
export default function ImpactPage() { return <RepositoryWorkbench mode="impact" />; }

