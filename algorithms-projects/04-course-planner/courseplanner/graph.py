"""Directed-graph model of university courses and their prerequisites.

The graph is a DAG in the happy case. Two topological sorts are implemented
(Kahn's algorithm and a depth-first search) plus cycle detection that reports
the exact cycle instead of only saying "a cycle exists".
"""

from __future__ import annotations

import heapq
from typing import Dict, Iterable, List, Optional, Sequence, Tuple


class CycleError(ValueError):
    """Raised when the prerequisite graph contains a cycle.

    Attributes
    ----------
    cycle:
        The offending cycle as a list of course codes. The first code is
        repeated at the end so the loop is visible, e.g.
        ``["CS201", "CS301", "CS201"]``.
    """

    def __init__(self, cycle: Sequence[str]):
        self.cycle = list(cycle)
        arrow = " -> ".join(self.cycle)
        super().__init__(f"prerequisite cycle detected: {arrow}")


class CourseGraph:
    """A course catalogue as an adjacency list.

    ``edges[u]`` holds every course that depends on ``u`` (successors).
    ``prerequisites[v]`` holds every course ``v`` needs (predecessors).
    """

    def __init__(self, courses: Iterable[dict]):
        self.courses: Dict[str, dict] = {}
        self.edges: Dict[str, List[str]] = {}
        self.prerequisites: Dict[str, List[str]] = {}

        for record in courses:
            code = record["code"]
            if code in self.courses:
                raise ValueError(f"duplicate course code: {code}")
            self.courses[code] = {
                "code": code,
                "name": record.get("name", code),
                "credits": int(record.get("credits", 3)),
                "prerequisites": list(record.get("prerequisites", [])),
            }
            self.edges[code] = []
            self.prerequisites[code] = []

        for code, record in self.courses.items():
            for prereq in record["prerequisites"]:
                if prereq not in self.courses:
                    raise ValueError(
                        f"course {code} lists unknown prerequisite {prereq!r}"
                    )
                if prereq == code:
                    raise ValueError(f"course {code} is its own prerequisite")
                self.prerequisites[code].append(prereq)
                self.edges[prereq].append(code)

        for neighbours in self.edges.values():
            neighbours.sort()

    # ------------------------------------------------------------------
    # basic queries
    # ------------------------------------------------------------------
    @property
    def order(self) -> int:
        """Number of vertices, written ``V`` in the complexity analysis."""
        return len(self.courses)

    @property
    def size(self) -> int:
        """Number of prerequisite edges, written ``E``."""
        return sum(len(v) for v in self.edges.values())

    def credits(self, code: str) -> int:
        return self.courses[code]["credits"]

    def indegree(self) -> Dict[str, int]:
        """In-degree of every vertex, i.e. its number of prerequisites."""
        return {code: len(self.prerequisites[code]) for code in self.courses}

    # ------------------------------------------------------------------
    # topological sorts
    # ------------------------------------------------------------------
    def topological_sort_kahn(self) -> List[str]:
        """Kahn's algorithm: repeatedly take a vertex with in-degree zero.

        A min-heap is used as the ready set so the result is deterministic
        (alphabetical among courses that are simultaneously available).
        Raises :class:`CycleError` when the graph is not a DAG.
        """
        indegree = self.indegree()
        ready = [code for code, deg in indegree.items() if deg == 0]
        heapq.heapify(ready)

        result: List[str] = []
        while ready:
            code = heapq.heappop(ready)
            result.append(code)
            for successor in self.edges[code]:
                indegree[successor] -= 1
                if indegree[successor] == 0:
                    heapq.heappush(ready, successor)

        if len(result) != self.order:
            # Whatever never reached in-degree zero is on or behind a cycle.
            stuck = [code for code, deg in indegree.items() if deg > 0]
            raise CycleError(self._find_cycle(stuck))
        return result

    def topological_sort_dfs(self) -> List[str]:
        """Topological sort by depth-first search with colouring.

        Vertices are visited in alphabetical order and appended in
        post-order, then the list is reversed. Grey vertices are the ones on
        the current recursion stack, so meeting a grey neighbour means a
        back edge, which is exactly a cycle.
        """
        WHITE, GREY, BLACK = 0, 1, 2
        colour = {code: WHITE for code in self.courses}
        post_order: List[str] = []
        stack_path: List[str] = []

        def visit(start: str) -> None:
            # Iterative DFS: each frame is (vertex, index of next neighbour).
            frames: List[Tuple[str, int]] = [(start, 0)]
            colour[start] = GREY
            stack_path.append(start)
            while frames:
                code, index = frames[-1]
                if index < len(self.edges[code]):
                    frames[-1] = (code, index + 1)
                    nxt = self.edges[code][index]
                    if colour[nxt] == GREY:
                        cut = stack_path.index(nxt)
                        raise CycleError(stack_path[cut:] + [nxt])
                    if colour[nxt] == WHITE:
                        colour[nxt] = GREY
                        stack_path.append(nxt)
                        frames.append((nxt, 0))
                else:
                    frames.pop()
                    stack_path.pop()
                    colour[code] = BLACK
                    post_order.append(code)

        for code in sorted(self.courses):
            if colour[code] == WHITE:
                visit(code)
        post_order.reverse()
        return post_order

    def _find_cycle(self, candidates: Optional[Sequence[str]] = None) -> List[str]:
        """Return one concrete cycle, searched only inside ``candidates``.

        Used after Kahn's algorithm to turn "some vertices are stuck" into a
        readable loop. The search is a plain DFS over the induced subgraph.
        """
        allowed = set(candidates) if candidates is not None else set(self.courses)
        WHITE, GREY, BLACK = 0, 1, 2
        colour = {code: WHITE for code in allowed}
        path: List[str] = []

        def visit(start: str) -> Optional[List[str]]:
            frames: List[Tuple[str, int]] = [(start, 0)]
            colour[start] = GREY
            path.append(start)
            while frames:
                code, index = frames[-1]
                successors = [s for s in self.edges[code] if s in allowed]
                if index < len(successors):
                    frames[-1] = (code, index + 1)
                    nxt = successors[index]
                    if colour.get(nxt) == GREY:
                        cut = path.index(nxt)
                        return path[cut:] + [nxt]
                    if colour.get(nxt) == WHITE:
                        colour[nxt] = GREY
                        path.append(nxt)
                        frames.append((nxt, 0))
                else:
                    frames.pop()
                    path.pop()
                    colour[code] = BLACK
            return None

        for code in sorted(allowed):
            if colour[code] == WHITE:
                found = visit(code)
                if found:
                    return found
        return []

    def find_all_cycles(self, limit: int = 10) -> List[List[str]]:
        """Enumerate simple cycles, up to ``limit`` of them.

        Every cycle is returned in a canonical form: it starts at its
        alphabetically smallest vertex and follows prerequisite edges.
        """
        seen: set = set()
        cycles: List[List[str]] = []
        vertices = sorted(self.courses)

        def walk(start: str, current: str, path: List[str], visited: set) -> None:
            if len(cycles) >= limit:
                return
            for nxt in self.edges[current]:
                if nxt == start and len(path) >= 2:
                    cycle = path + [start]
                    key = tuple(cycle)
                    if key not in seen:
                        seen.add(key)
                        cycles.append(cycle)
                elif nxt > start and nxt not in visited:
                    visited.add(nxt)
                    path.append(nxt)
                    walk(start, nxt, path, visited)
                    path.pop()
                    visited.discard(nxt)

        for start in vertices:
            walk(start, start, [start], {start})
        return cycles

    # ------------------------------------------------------------------
    # convenience
    # ------------------------------------------------------------------
    def is_acyclic(self) -> bool:
        try:
            self.topological_sort_kahn()
        except CycleError:
            return False
        return True

    def validate(self) -> List[str]:
        """Return human-readable warnings; an empty list means the data is fine."""
        warnings: List[str] = []
        for code in sorted(self.courses):
            if not self.edges[code] and not self.prerequisites[code]:
                warnings.append(f"{code} has no prerequisites and unlocks nothing")
            if self.credits(code) <= 0:
                warnings.append(f"{code} has non-positive credits")
        if not self.is_acyclic():
            warnings.append("the graph contains a cycle and cannot be scheduled")
        return warnings
