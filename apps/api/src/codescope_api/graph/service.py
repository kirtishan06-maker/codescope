"""Graph orchestration and analysis result assembly."""

from __future__ import annotations

from .algorithms import adjacency, cycle_components, topological_sort
from .builder import build_graph
from .models import GraphRequest, GraphResponse


def analyze_graph(request: GraphRequest) -> GraphResponse:
    nodes, edges = build_graph(request.files, request.imports, request.include_external)
    file_nodes = [n.id for n in nodes if n.kind == "file"]
    pairs = [(e.source, e.target) for e in edges if e.kind == "imports" and e.target in file_nodes]
    graph = adjacency(file_nodes, pairs)
    sccs = __import__("codescope_api.graph.algorithms", fromlist=["tarjan_scc"]).tarjan_scc(graph)
    cycles = cycle_components(graph)
    order, residual = topological_sort(graph)
    return GraphResponse(
        nodes=nodes,
        edges=edges,
        strongly_connected_components=sccs,
        cycles=cycles,
        topological_order=order,
        cyclic_residual=residual,
    )
