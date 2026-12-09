"""Build a stable file-level graph from parser/inventory records."""

from __future__ import annotations

from .models import GraphEdge, GraphNode, ImportRecord
from .resolution import normalize_repo_path


def build_graph(
    files: list[str],
    imports: list[ImportRecord],
    include_external: bool = True,
) -> tuple[list[GraphNode], list[GraphEdge]]:
    normalized = sorted({normalize_repo_path(p) for p in files})
    nodes = {
        p: GraphNode(id=p, kind="file", label=p.rsplit("/", 1)[-1], path=p) for p in normalized
    }
    edges: list[GraphEdge] = []
    for record in imports:
        src = normalize_repo_path(record.source)
        if src not in nodes:
            nodes[src] = GraphNode(id=src, kind="file", label=src.rsplit("/", 1)[-1], path=src)
        cands = sorted({normalize_repo_path(c) for c in record.candidates})
        if len(cands) == 1:
            edges.append(GraphEdge(source=src, target=cands[0], kind="imports", confidence="exact"))
        elif len(cands) > 1:
            for c in cands:
                nodes.setdefault(
                    c, GraphNode(id=c, kind="file", label=c.rsplit("/", 1)[-1], path=c)
                )
                edges.append(
                    GraphEdge(source=src, target=c, kind="imports", confidence="ambiguous")
                )
        elif record.external and include_external:
            ext_id = "external:" + record.module
            nodes.setdefault(ext_id, GraphNode(id=ext_id, kind="external", label=record.module))
            edges.append(
                GraphEdge(source=src, target=ext_id, kind="imports", confidence="external")
            )
        else:
            uid = f"unresolved:{src}:{record.module}"
            nodes.setdefault(
                uid, GraphNode(id=uid, kind="unresolved", label=record.module, path=src)
            )
            edges.append(GraphEdge(source=src, target=uid, kind="imports", confidence="unresolved"))
    # Deduplicate while preserving deterministic ordering.
    unique = {(e.source, e.target, e.kind, e.confidence): e for e in edges}
    return sorted(nodes.values(), key=lambda n: n.id), sorted(
        unique.values(), key=lambda e: (e.source, e.target, e.kind, e.confidence)
    )
