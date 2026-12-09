import type { Metadata } from "next";
import { RepositoryWorkbench } from "@/components/workbench/repository-workbench";
export const metadata: Metadata = { title: "Repositories" };
export default function RepositoriesPage() { return <RepositoryWorkbench mode="repositories" />; }

