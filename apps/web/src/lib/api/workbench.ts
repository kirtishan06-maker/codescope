import { requestJson, type ApiResult, type RequestOptions } from "@/lib/api/client";

export interface ParsedImport {
  module: string;
  names: string[];
  alias: string | null;
  kind: string;
  language: string;
  relative_path: string;
  start_line: number;
  end_line: number;
  is_relative: boolean;
  is_type_only: boolean;
}
export interface ParsedFile {
  relative_path: string;
  language: string;
  size_bytes: number;
  symbols: unknown[];
  imports: ParsedImport[];
  diagnostics: unknown[];
  parse_ok: boolean;
  has_syntax_errors: boolean;
}
export interface RepositoryAnalysis {
  root_name: string;
  files: ParsedFile[];
  summary: {
    total_files: number;
    analyzed_files: number;
    skipped_files: number;
    total_symbols: number;
    total_imports: number;
    total_diagnostics: number;
    files_with_syntax_errors: number;
    languages: Record<string, number>;
    symbol_kinds: Record<string, number>;
  };
  diagnostics: unknown[];
}
export interface ImportRecord {
  source: string;
  module: string;
  candidates: string[];
  external: boolean;
}
export interface GraphResult {
  nodes: { id: string; kind: string; label: string; path?: string | null }[];
  edges: { source: string; target: string; kind: string; confidence: string }[];
  strongly_connected_components: string[][];
  cycles: string[][];
  topological_order: string[];
  cyclic_residual: string[];
}
export interface ImpactResult {
  changed_files: string[];
  impacted_files: { path: string; distance: number; direct: boolean }[];
  direct_count: number;
  transitive_count: number;
  total_impacted: number;
  max_depth_reached: number;
  risk_score: number;
  risk_level: string;
  risk_factors: string[];
  truncated: boolean;
}

const object = (v: unknown): v is Record<string, unknown> => typeof v === "object" && v !== null && !Array.isArray(v);
const string = (v: unknown): v is string => typeof v === "string";
const stringArray = (v: unknown): v is string[] => Array.isArray(v) && v.every(string);

export function isRepositoryAnalysis(v: unknown): v is RepositoryAnalysis {
  if (!object(v) || !string(v.root_name) || !Array.isArray(v.files) || !object(v.summary)) return false;
  const s = v.summary;
  return ["total_files", "analyzed_files", "skipped_files", "total_symbols", "total_imports", "total_diagnostics", "files_with_syntax_errors"].every(k => typeof s[k] === "number")
    && v.files.every(f => object(f) && string(f.relative_path) && string(f.language) && Array.isArray(f.imports));
}
export function isGraphResult(v: unknown): v is GraphResult {
  return object(v) && Array.isArray(v.nodes) && Array.isArray(v.edges)
    && Array.isArray(v.strongly_connected_components) && Array.isArray(v.cycles)
    && stringArray(v.topological_order) && stringArray(v.cyclic_residual);
}
export function isImpactResult(v: unknown): v is ImpactResult {
  return object(v) && stringArray(v.changed_files) && Array.isArray(v.impacted_files)
    && ["direct_count", "transitive_count", "total_impacted", "max_depth_reached", "risk_score"].every(k => typeof v[k] === "number")
    && string(v.risk_level) && stringArray(v.risk_factors) && typeof v.truncated === "boolean";
}

export function analyzeRepository(path: string, options?: RequestOptions): Promise<ApiResult<RepositoryAnalysis>> {
  return requestJson("/api/v1/repositories/analyze", isRepositoryAnalysis, {
    ...options, method: "POST", body: { path },
    timeoutMs: options?.timeoutMs ?? 120000,
  });
}

function normalizePath(path: string): string {
  const stack: string[] = [];
  for (const part of path.replace(/\\/g, "/").split("/")) {
    if (!part || part === ".") continue;
    if (part === "..") stack.pop();
    else stack.push(part);
  }
  return stack.join("/");
}

function importCandidates(file: ParsedFile, imp: ParsedImport, known: Set<string>): string[] {
  let modulePath = imp.module.replace(/\\/g, "/");
  const sourceDir = file.relative_path.includes("/") ? file.relative_path.slice(0, file.relative_path.lastIndexOf("/")) : "";
  let base: string;
  if (imp.language.toLowerCase() === "python" && /^\.*/.test(modulePath) && modulePath.startsWith(".")) {
    const dots = modulePath.match(/^\.+/)?.[0].length ?? 1;
    const rest = modulePath.slice(dots).replace(/\./g, "/");
    const parent = dots > 1 ? sourceDir.split("/").slice(0, Math.max(0, sourceDir.split("/").length - (dots - 1))).join("/") : sourceDir;
    base = normalizePath([parent, rest].filter(Boolean).join("/"));
  } else {
    if (modulePath.startsWith(".")) base = normalizePath([sourceDir, modulePath].filter(Boolean).join("/"));
    else base = normalizePath(modulePath.replace(/\./g, "/"));
  }

  const variants = new Set<string>([base]);
  const extensions = [".py", ".js", ".jsx", ".ts", ".tsx", ".mjs", ".cjs", ".java", ".go", ".rs"];
  for (const ext of extensions) variants.add(`${base}${ext}`);
  for (const ext of extensions) variants.add(`${base}/index${ext}`);
  variants.add(`${base}/__init__.py`);
  if (base.endsWith(".py") || extensions.some(ext => base.endsWith(ext))) variants.add(base);
  return [...variants].filter(candidate => known.has(candidate));
}

export function toImportRecords(analysis: RepositoryAnalysis): ImportRecord[] {
  const known = new Set(analysis.files.map(f => f.relative_path.replace(/\\/g, "/")));
  return analysis.files.flatMap(file => file.imports.map(imp => {
    const candidates = importCandidates(file, imp, known);
    return {
      source: imp.relative_path,
      module: imp.module,
      candidates,
      external: candidates.length === 0 && !imp.is_relative,
    };
  }));
}

export function analyzeGraph(analysis: RepositoryAnalysis, options?: RequestOptions): Promise<ApiResult<GraphResult>> {
  return requestJson("/api/v1/graph/analyze", isGraphResult, {
    ...options,
    method: "POST",
    body: { files: analysis.files.map(f => f.relative_path), imports: toImportRecords(analysis), include_external: true },
    timeoutMs: options?.timeoutMs ?? 60000,
  });
}

export function analyzeImpact(analysis: RepositoryAnalysis, changedFiles: string[], options?: RequestOptions): Promise<ApiResult<ImpactResult>> {
  return requestJson("/api/v1/impact/analyze", isImpactResult, {
    ...options,
    method: "POST",
    body: {
      files: analysis.files.map(f => f.relative_path),
      imports: toImportRecords(analysis),
      changed_files: changedFiles,
      max_depth: 10,
      include_external: false,
    },
    timeoutMs: options?.timeoutMs ?? 60000,
  });
}

