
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

/**
 * M13 symbol-search API types.
 *
 * Metadata fields are optional because parser implementations may
 * provide different subsets of symbol details.
 */
export interface RepositorySymbol {
  name: string;
  qualified_name?: string | null;
  kind?: string;
  language?: string;
  relative_path?: string;
  start_line?: number;
  end_line?: number;
  is_exported?: boolean;
  [key: string]: unknown;
}

export interface SymbolSearchRequest {
  path: string;
  query: string;
  exact?: boolean;
  kind?: string | null;
  language?: string | null;
  file_path?: string | null;
  limit?: number;
}

export interface SymbolSearchResponse {
  repository: string;
  query: string;
  total_matches: number;
  results: RepositorySymbol[];
}

/**
 * M15 repository symbol browsing API types.
 */
export interface SymbolBrowseRequest {
  path: string;
  query?: string | null;
  kind?: string | null;
  language?: string | null;
  file_path?: string | null;
  page?: number;
  page_size?: number;
}

export interface SymbolBrowseResponse {
  repository: string;
  total: number;
  page: number;
  page_size: number;
  total_pages: number;
  results: RepositorySymbol[];
}

const object = (v: unknown): v is Record<string, unknown> =>
  typeof v === "object" && v !== null && !Array.isArray(v);

const string = (v: unknown): v is string => typeof v === "string";

const number = (v: unknown): v is number =>
  typeof v === "number" && Number.isFinite(v);

const boolean = (v: unknown): v is boolean => typeof v === "boolean";

const stringArray = (v: unknown): v is string[] =>
  Array.isArray(v) && v.every(string);

const numericRecord = (v: unknown): v is Record<string, number> =>
  object(v) && Object.values(v).every(number);

function isParsedImport(v: unknown): v is ParsedImport {
  return (
    object(v) &&
    string(v.module) &&
    stringArray(v.names) &&
    (v.alias === null || string(v.alias)) &&
    string(v.kind) &&
    string(v.language) &&
    string(v.relative_path) &&
    number(v.start_line) &&
    number(v.end_line) &&
    boolean(v.is_relative) &&
    boolean(v.is_type_only)
  );
}

function isParsedFile(v: unknown): v is ParsedFile {
  return (
    object(v) &&
    string(v.relative_path) &&
    string(v.language) &&
    number(v.size_bytes) &&
    Array.isArray(v.symbols) &&
    Array.isArray(v.imports) &&
    v.imports.every(isParsedImport) &&
    Array.isArray(v.diagnostics) &&
    boolean(v.parse_ok) &&
    boolean(v.has_syntax_errors)
  );
}

export function isRepositoryAnalysis(
  v: unknown,
): v is RepositoryAnalysis {
  if (
    !object(v) ||
    !string(v.root_name) ||
    !Array.isArray(v.files) ||
    !v.files.every(isParsedFile) ||
    !object(v.summary) ||
    !Array.isArray(v.diagnostics)
  ) {
    return false;
  }

  const s = v.summary;

  return (
    [
      "total_files",
      "analyzed_files",
      "skipped_files",
      "total_symbols",
      "total_imports",
      "total_diagnostics",
      "files_with_syntax_errors",
    ].every((k) => number(s[k])) &&
    numericRecord(s.languages) &&
    numericRecord(s.symbol_kinds)
  );
}

function isGraphNode(v: unknown): boolean {
  return (
    object(v) &&
    string(v.id) &&
    string(v.kind) &&
    string(v.label) &&
    (v.path === undefined || v.path === null || string(v.path))
  );
}

function isGraphEdge(v: unknown): boolean {
  return (
    object(v) &&
    string(v.source) &&
    string(v.target) &&
    string(v.kind) &&
    string(v.confidence)
  );
}

function stringMatrix(v: unknown): v is string[][] {
  return Array.isArray(v) && v.every(stringArray);
}

export function isGraphResult(v: unknown): v is GraphResult {
  return (
    object(v) &&
    Array.isArray(v.nodes) &&
    v.nodes.every(isGraphNode) &&
    Array.isArray(v.edges) &&
    v.edges.every(isGraphEdge) &&
    stringMatrix(v.strongly_connected_components) &&
    stringMatrix(v.cycles) &&
    stringArray(v.topological_order) &&
    stringArray(v.cyclic_residual)
  );
}

function isImpactedFile(v: unknown): boolean {
  return (
    object(v) &&
    string(v.path) &&
    number(v.distance) &&
    boolean(v.direct)
  );
}

export function isImpactResult(v: unknown): v is ImpactResult {
  return (
    object(v) &&
    stringArray(v.changed_files) &&
    Array.isArray(v.impacted_files) &&
    v.impacted_files.every(isImpactedFile) &&
    [
      "direct_count",
      "transitive_count",
      "total_impacted",
      "max_depth_reached",
      "risk_score",
    ].every((k) => number(v[k])) &&
    string(v.risk_level) &&
    stringArray(v.risk_factors) &&
    boolean(v.truncated)
  );
}

/**
 * M13 symbol validators.
 */
function isRepositorySymbol(v: unknown): v is RepositorySymbol {
  if (!object(v) || !string(v.name)) {
    return false;
  }

  if (
    v.qualified_name !== undefined &&
    v.qualified_name !== null &&
    !string(v.qualified_name)
  ) {
    return false;
  }

  if (v.kind !== undefined && !string(v.kind)) return false;
  if (v.language !== undefined && !string(v.language)) return false;
  if (v.relative_path !== undefined && !string(v.relative_path)) return false;
  if (v.start_line !== undefined && !number(v.start_line)) return false;
  if (v.end_line !== undefined && !number(v.end_line)) return false;
  if (v.is_exported !== undefined && !boolean(v.is_exported)) return false;

  return true;
}

export function isSymbolSearchResponse(
  v: unknown,
): v is SymbolSearchResponse {
  return (
    object(v) &&
    string(v.repository) &&
    string(v.query) &&
    number(v.total_matches) &&
    Array.isArray(v.results) &&
    v.results.every(isRepositorySymbol)
  );
}

/**
 * M15 paginated symbol-browse response validator.
 */
export function isSymbolBrowseResponse(
  v: unknown,
): v is SymbolBrowseResponse {
  return (
    object(v) &&
    string(v.repository) &&
    number(v.total) &&
    number(v.page) &&
    number(v.page_size) &&
    number(v.total_pages) &&
    Array.isArray(v.results) &&
    v.results.every(isRepositorySymbol)
  );
}

export function analyzeRepository(
  path: string,
  options?: RequestOptions,
): Promise<ApiResult<RepositoryAnalysis>> {
  return requestJson("/api/v1/repositories/analyze", isRepositoryAnalysis, {
    ...options,
    method: "POST",
    body: { path },
    timeoutMs: options?.timeoutMs ?? 120000,
  });
}

/**
 * Search repository symbols using the M13 backend endpoint.
 */
export function searchRepositorySymbols(
  payload: SymbolSearchRequest,
  options?: RequestOptions,
): Promise<ApiResult<SymbolSearchResponse>> {
  return requestJson(
    "/api/v1/repositories/search-symbols",
    isSymbolSearchResponse,
    {
      ...options,
      method: "POST",
      body: payload,
      timeoutMs: options?.timeoutMs ?? 120000,
    },
  );
}

/**
 * Browse repository symbols using the M15 endpoint.
 *
 * Supports optional filters and bounded pagination.
 */
export function browseRepositorySymbols(
  payload: SymbolBrowseRequest,
  options?: RequestOptions,
): Promise<ApiResult<SymbolBrowseResponse>> {
  const page = Number.isFinite(payload.page)
    ? Math.max(1, Math.trunc(payload.page ?? 1))
    : 1;

  const pageSize = Number.isFinite(payload.page_size)
    ? Math.min(200, Math.max(1, Math.trunc(payload.page_size ?? 50)))
    : 50;

  return requestJson(
    "/api/v1/repositories/symbols",
    isSymbolBrowseResponse,
    {
      ...options,
      method: "POST",
      body: {
        ...payload,
        page,
        page_size: pageSize,
      },
      timeoutMs: options?.timeoutMs ?? 120000,
    },
  );
}

function normalizePath(path: string): string {
  const stack: string[] = [];

  for (const part of path.replace(/\\/g, "/").split("/")) {
    if (!part || part === ".") continue;

    if (part === "..") {
      // Do not pop beyond the normalized root.
      if (stack.length > 0) {
        stack.pop();
      }
    } else {
      stack.push(part);
    }
  }

  return stack.join("/");
}

function importCandidates(
  file: ParsedFile,
  imp: ParsedImport,
  known: Set<string>,
): string[] {
  const modulePath = imp.module.replace(/\\/g, "/");

  const sourceDir = file.relative_path.includes("/")
    ? file.relative_path.slice(0, file.relative_path.lastIndexOf("/"))
    : "";

  let base: string;

  if (
    imp.language.toLowerCase() === "python" &&
    modulePath.startsWith(".")
  ) {
    const dots = modulePath.match(/^\.+/)?.[0].length ?? 1;
    const rest = modulePath.slice(dots).replace(/\./g, "/");

    const parent =
      dots > 1
        ? sourceDir
            .split("/")
            .slice(
              0,
              Math.max(
                0,
                sourceDir.split("/").length - (dots - 1),
              ),
            )
            .join("/")
        : sourceDir;

    base = normalizePath([parent, rest].filter(Boolean).join("/"));
  } else {
    if (modulePath.startsWith(".")) {
      base = normalizePath(
        [sourceDir, modulePath].filter(Boolean).join("/"),
      );
    } else {
      base = normalizePath(modulePath.replace(/\./g, "/"));
    }
  }

  const variants = new Set<string>([base]);

  const extensions = [
    ".py",
    ".js",
    ".jsx",
    ".ts",
    ".tsx",
    ".mjs",
    ".cjs",
    ".java",
    ".go",
    ".rs",
  ];

  for (const ext of extensions) {
    variants.add(`${base}${ext}`);
  }

  for (const ext of extensions) {
    variants.add(`${base}/index${ext}`);
  }

  variants.add(`${base}/__init__.py`);

  if (
    base.endsWith(".py") ||
    extensions.some((ext) => base.endsWith(ext))
  ) {
    variants.add(base);
  }

  return [...variants].filter((candidate) => known.has(candidate));
}

export function toImportRecords(
  analysis: RepositoryAnalysis,
): ImportRecord[] {
  const known = new Set(
    analysis.files.map((f) => f.relative_path.replace(/\\/g, "/")),
  );

  return analysis.files.flatMap((file) =>
    file.imports.map((imp) => {
      const candidates = importCandidates(file, imp, known);

      return {
        source: imp.relative_path,
        module: imp.module,
        candidates,
        external: candidates.length === 0 && !imp.is_relative,
      };
    }),
  );
}

export function analyzeGraph(
  analysis: RepositoryAnalysis,
  options?: RequestOptions,
): Promise<ApiResult<GraphResult>> {
  return requestJson("/api/v1/graph/analyze", isGraphResult, {
    ...options,
    method: "POST",
    body: {
      files: analysis.files.map((f) => f.relative_path),
      imports: toImportRecords(analysis),
      include_external: true,
    },
    timeoutMs: options?.timeoutMs ?? 60000,
  });
}

export function analyzeImpact(
  analysis: RepositoryAnalysis,
  changedFiles: string[],
  options?: RequestOptions,
): Promise<ApiResult<ImpactResult>> {
  return requestJson("/api/v1/impact/analyze", isImpactResult, {
    ...options,
    method: "POST",
    body: {
      files: analysis.files.map((f) => f.relative_path),
      imports: toImportRecords(analysis),
      changed_files: changedFiles,
      max_depth: 10,
      include_external: false,
    },
    timeoutMs: options?.timeoutMs ?? 60000,
  });
}

export interface AnalysisJob {
  id: string;
  repository_name: string;
  status: "queued" | "running" | "completed" | "failed";
  analysis_data: Record<string, unknown>;
  created_at: string;
}

export interface AnalysisJobAccepted {
  id: string;
  repository_name: string;
  status: "queued";
  created_at: string;
  status_url: string;
}

export interface AnalysisHistory {
  id: string;
  repository_name: string;
  status: string;
  analysis_data: Record<string, unknown>;
  created_at: string;
}

function isJobAccepted(v: unknown): v is AnalysisJobAccepted {
  return (
    object(v) &&
    string(v.id) &&
    string(v.repository_name) &&
    v.status === "queued" &&
    string(v.created_at) &&
    string(v.status_url)
  );
}

function isAnalysisJob(v: unknown): v is AnalysisJob {
  return (
    object(v) &&
    string(v.id) &&
    string(v.repository_name) &&
    ["queued", "running", "completed", "failed"].includes(
      String(v.status),
    ) &&
    object(v.analysis_data) &&
    string(v.created_at)
  );
}

function isHistoryEntry(v: unknown): v is AnalysisHistory {
  return (
    object(v) &&
    string(v.id) &&
    string(v.repository_name) &&
    string(v.status) &&
    object(v.analysis_data) &&
    string(v.created_at)
  );
}

function isHistoryList(v: unknown): v is AnalysisHistory[] {
  return Array.isArray(v) && v.every(isHistoryEntry);
}

export function submitAnalysisJob(
  path: string,
  options?: RequestOptions,
): Promise<ApiResult<AnalysisJobAccepted>> {
  return requestJson("/api/v1/jobs", isJobAccepted, {
    ...options,
    method: "POST",
    body: { path },
    timeoutMs: options?.timeoutMs ?? 30000,
  });
}

export function getAnalysisJob(
  id: string,
  options?: RequestOptions,
): Promise<ApiResult<AnalysisJob>> {
  return requestJson(
    `/api/v1/jobs/${encodeURIComponent(id)}`,
    isAnalysisJob,
    options,
  );
}

export function listAnalysisHistory(
  limit = 20,
  options?: RequestOptions,
): Promise<ApiResult<AnalysisHistory[]>> {
  const safeLimit = Number.isFinite(limit)
    ? Math.min(100, Math.max(1, Math.trunc(limit)))
    : 20;

  return requestJson(
    `/api/v1/history?limit=${safeLimit}`,
    isHistoryList,
    options,
  );
}

export function getAnalysisHistory(
  id: string,
  options?: RequestOptions,
): Promise<ApiResult<AnalysisHistory>> {
  return requestJson(
    `/api/v1/history/${encodeURIComponent(id)}`,
    isHistoryEntry,
    options,
  );
}

/**
 * M14 lexical symbol-reference search result.
 *
 * These are textual identifier occurrences, not guaranteed semantic
 * references resolved by a language compiler.
 */
export interface SymbolReference {
  relative_path: string;
  line: number;
  column: number;
  context: string;
}

export interface SymbolReferenceResponse {
  query: string;
  total_matches: number;
  truncated: boolean;
  references: SymbolReference[];
}

function isSymbolReference(v: unknown): v is SymbolReference {
  return (
    object(v) &&
    string(v.relative_path) &&
    number(v.line) &&
    number(v.column) &&
    string(v.context)
  );
}

function isSymbolReferenceResponse(
  v: unknown,
): v is SymbolReferenceResponse {
  return (
    object(v) &&
    string(v.query) &&
    number(v.total_matches) &&
    boolean(v.truncated) &&
    Array.isArray(v.references) &&
    v.references.every(isSymbolReference)
  );
}

export function searchSymbolReferences(
  path: string,
  query: string,
  limit = 100,
  options?: RequestOptions,
): Promise<ApiResult<SymbolReferenceResponse>> {
  const safeLimit = Number.isFinite(limit)
    ? Math.min(500, Math.max(1, Math.trunc(limit)))
    : 100;

  return requestJson(
    "/api/v1/repositories/search-references",
    isSymbolReferenceResponse,
    {
      ...options,
      method: "POST",
      body: { path, query, limit: safeLimit },
      timeoutMs: options?.timeoutMs ?? 60000,
    },
  );
}
