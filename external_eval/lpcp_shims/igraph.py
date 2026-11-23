"""The part of python-igraph that two LP/CP 2022 checkers use (Hashi, Slant), for a judge image
without python-igraph: an undirected graph with named vertices, is_connected(), clusters() and
girth(return_shortest_circle=True). As in igraph, girth ignores loops and multiple edges and
returns [] for a graph without a cycle; the shortest cycle is found by a breadth-first search
from every vertex."""
from collections import deque


class _Vertex(dict):
    def __init__(self, index, name):
        super().__init__(name=name)
        self.index = index


class _VertexSeq:
    def __init__(self, graph):
        self._graph = graph

    def find(self, key=None, name=None):
        if name is None and isinstance(key, str):
            name = key
        index = self._graph._index[name] if name is not None else key
        return _Vertex(index, self._graph._names[index])

    def __len__(self):
        return len(self._graph._names)


class Graph:
    def __init__(self):
        self._names, self._index, self._adjacent = [], {}, []

    @property
    def vs(self):
        return _VertexSeq(self)

    def vcount(self):
        return len(self._names)

    def add_vertex(self, name):
        self._index[name] = len(self._names)
        self._names.append(name)
        self._adjacent.append(set())

    def _vertex(self, key):
        return self._index[key] if isinstance(key, str) else key

    def add_edge(self, source, target):
        a, b = self._vertex(source), self._vertex(target)
        if a != b:  # a loop is no cycle for girth; it does not connect anything either
            self._adjacent[a].add(b)
            self._adjacent[b].add(a)

    def _component(self, start, seen):
        part, queue = [start], deque([start])
        seen.add(start)
        while queue:
            for nxt in self._adjacent[queue.popleft()]:
                if nxt not in seen:
                    seen.add(nxt)
                    part.append(nxt)
                    queue.append(nxt)
        return sorted(part)

    def clusters(self):
        seen, parts = set(), []
        for vertex in range(self.vcount()):
            if vertex not in seen:
                parts.append(self._component(vertex, seen))
        return parts

    connected_components = clusters

    def is_connected(self):
        return len(self.clusters()) <= 1

    def girth(self, return_shortest_circle=False):
        best = None
        for root in range(self.vcount()):
            parent, depth, queue = {root: None}, {root: 0}, deque([root])
            while queue:
                u = queue.popleft()
                for v in self._adjacent[u]:
                    if v not in depth:
                        parent[v], depth[v] = u, depth[u] + 1
                        queue.append(v)
                    elif parent[u] != v:  # a non-tree edge closes a cycle through the root's tree
                        length = depth[u] + depth[v] + 1
                        if best is None or length < len(best):
                            best = self._cycle(parent, u, v)
        if return_shortest_circle:
            return best or []
        return len(best) if best else 0

    @staticmethod
    def _cycle(parent, u, v):
        left, right = [u], [v]
        while left[-1] is not None:
            left.append(parent[left[-1]])
        while right[-1] is not None:
            right.append(parent[right[-1]])
        left, right = left[:-1], right[:-1]
        common = set(left) & set(right)
        left = left[:next(i for i, x in enumerate(left) if x in common) + 1]
        right = right[:next(i for i, x in enumerate(right) if x in common)]
        return left + right[::-1]
