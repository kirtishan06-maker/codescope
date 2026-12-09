"""Deterministic reverse-dependency impact analysis."""

from __future__ import annotations

from collections import deque

from codescope_api.graph.builder import build_graph
from codescope_api.graph.models import GraphRequest

from .models import ImpactedFile, ImpactRequest, ImpactResponse


def _normalize(path: str) -> str:
    return path.replace("\\", "/").removeprefix("./").strip("/")


def analyze_impact(request: ImpactRequest) -> ImpactResponse:
    """Return direct and transitive dependents of one or more changed files.

    Graph edges point importer -> dependency. Impact therefore traverses the
    reverse graph: dependency -> files that import it. Changed files themselves
    are excluded from the impacted list.
    """
    if request.max_depth < 1 or request.max_depth > 100:
        raise ValueError("max_depth must be between 1 and 100")

    known = {_normalize(path) for path in request.files}
    changed = sorted({_normalize(path) for path in request.changed_files})
    if any(not path for path in changed):
        raise ValueError("changed_files must contain non-empty repository paths")

    unknown = [path for path in changed if path not in known]
    if unknown:
        message = "changed file(s) not present in repository inventory: " + ", ".join(unknown)
        raise ValueError(message)

    graph_request = GraphRequest(
        files=request.files,
        imports=request.imports,
        include_external=request.include_external,
    )
    nodes, edges = build_graph(
        graph_request.files,
        graph_request.imports,
        graph_request.include_external,
    )

    adjacency: dict[str, set[str]] = {node.id: set() for node in nodes}
    for edge in edges:
        if getattr(edge, "kind", "imports") != "imports":
            continue
        source = _normalize(edge.source)
        target = _normalize(edge.target)
        adjacency.setdefault(target, set()).add(source)
        adjacency.setdefault(source, set())

    # Multi-source BFS gives the nearest impact distance for each file.
    distances: dict[str, int] = {}
    queue: deque[tuple[str, int]] = deque((path, 0) for path in changed)
    visited = set(changed)
    while queue:
        current, depth = queue.popleft()
        if depth >= request.max_depth:
            continue
        for dependent in sorted(adjacency.get(current, ())):
            if dependent in visited:
                continue
            visited.add(dependent)
            distances[dependent] = depth + 1
            queue.append((dependent, depth + 1))

    impacted = [
        ImpactedFile(path=path, distance=distance, direct=distance == 1)
        for path, distance in sorted(distances.items(), key=lambda item: (item[1], item[0]))
    ]
    direct_count = sum(item.direct for item in impacted)
    transitive_count = len(impacted) - direct_count
    max_reached = max((item.distance for item in impacted), default=0)

    # Explainable heuristic, not a security or production-risk prediction.
    score = min(100, direct_count * 15 + transitive_count * 5 + max_reached * 3)
    if score >= 60:
        level = "high"
    elif score >= 25:
        level = "medium"
    else:
        level = "low"

    factors: list[str] = []
    if direct_count:
        factors.append(f"{direct_count} direct dependent file(s)")
    if transitive_count:
        factors.append(f"{transitive_count} transitive dependent file(s)")
    if max_reached:
        factors.append(f"impact reaches {max_reached} dependency hop(s)")
    if not factors:
        factors.append("no dependents found in the supplied graph")

    # A depth-limit boundary with further unseen dependents signals truncation.
    truncated = False
    if max_reached == request.max_depth:
        boundary = [path for path, depth in distances.items() if depth == request.max_depth]
        truncated = any(adjacency.get(path) for path in boundary)

    return ImpactResponse(
        changed_files=changed,
        impacted_files=impacted,
        direct_count=direct_count,
        transitive_count=transitive_count,
        total_impacted=len(impacted),
        max_depth_reached=max_reached,
        risk_score=score,
        risk_level=level,
        risk_factors=factors,
        truncated=truncated,
    )
