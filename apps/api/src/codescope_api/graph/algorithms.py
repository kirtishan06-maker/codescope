"""Deterministic graph algorithms; no source code is executed."""

from __future__ import annotations

from collections import deque
from collections.abc import Iterable

Adjacency = dict[str, set[str]]


def adjacency(nodes: Iterable[str], edges: Iterable[tuple[str, str]]) -> Adjacency:
    result: Adjacency = {n: set() for n in nodes}
    for a, b in edges:
        result.setdefault(a, set()).add(b)
        result.setdefault(b, set())
    return result


def reachable(
    graph: Adjacency, start: str, max_depth: int = 10, reverse: bool = False
) -> list[str]:
    if max_depth < 0:
        raise ValueError("max_depth must be >= 0")
    g = graph
    if reverse:
        g = {n: set() for n in graph}
        for a, targets in graph.items():
            for b in targets:
                g.setdefault(b, set()).add(a)
    if start not in g:
        return []
    seen = {start}
    q = deque([(start, 0)])
    order: list[str] = []
    while q:
        cur, depth = q.popleft()
        if depth >= max_depth:
            continue
        for nxt in sorted(g.get(cur, ())):
            if nxt not in seen:
                seen.add(nxt)
                order.append(nxt)
                q.append((nxt, depth + 1))
    return order


def dfs_preorder(graph: Adjacency, start: str) -> list[str]:
    if start not in graph:
        return []
    seen: set[str] = set()
    out: list[str] = []
    stack: list[str] = [start]
    while stack:
        n = stack.pop()
        if n in seen:
            continue
        seen.add(n)
        out.append(n)
        stack.extend(sorted(graph.get(n, ()), reverse=True))
    return out


def tarjan_scc(graph: Adjacency) -> list[list[str]]:
    index = 0
    stack: list[str] = []
    on_stack: set[str] = set()
    indices: dict[str, int] = {}
    low: dict[str, int] = {}
    components: list[list[str]] = []

    def visit(v: str) -> None:
        nonlocal index
        indices[v] = low[v] = index
        index += 1
        stack.append(v)
        on_stack.add(v)
        for w in sorted(graph.get(v, ())):
            if w not in indices:
                visit(w)
                low[v] = min(low[v], low[w])
            elif w in on_stack:
                low[v] = min(low[v], indices[w])
        if low[v] == indices[v]:
            comp: list[str] = []
            while True:
                w = stack.pop()
                on_stack.remove(w)
                comp.append(w)
                if w == v:
                    break
            components.append(sorted(comp))

    for v in sorted(graph):
        if v not in indices:
            visit(v)
    return sorted(components, key=lambda c: c[0])


def topological_sort(graph: Adjacency) -> tuple[list[str], list[str]]:
    """Kahn order; returns a partial order and sorted nodes remaining in cycles."""
    indegree = {n: 0 for n in graph}
    for src, targets in graph.items():
        indegree.setdefault(src, 0)
        for dst in targets:
            indegree[dst] = indegree.get(dst, 0) + 1
    ready = sorted(n for n, d in indegree.items() if d == 0)
    out = []
    while ready:
        n = ready.pop(0)
        out.append(n)
        for dst in sorted(graph.get(n, ())):
            indegree[dst] -= 1
            if indegree[dst] == 0:
                ready.append(dst)
                ready.sort()
    return out, sorted(n for n, d in indegree.items() if d > 0)


def cycle_components(graph: Adjacency) -> list[list[str]]:
    return [c for c in tarjan_scc(graph) if len(c) > 1 or (c and c[0] in graph.get(c[0], set()))]
