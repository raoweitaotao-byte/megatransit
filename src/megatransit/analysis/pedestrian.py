"""Pedestrian network and transfer-time optimisation.

A six-node topology is enough to answer the question that actually drives the
plan: *is the interchange inside the five-minute budget?*  Dijkstra is
implemented directly (no dependencies) and the level-of-service grading follows
Fruin's walkway scale, which is the scale used by GB/T 51328 for 换乘评价.
"""

from __future__ import annotations

import heapq
import math
from dataclasses import dataclass, field

from ..params import ProjectParams

#: Fruin walkway LOS, lower bound of area per person (m2/p).
LOS_BANDS: tuple[tuple[str, float], ...] = (
    ("A", 3.24), ("B", 2.32), ("C", 1.39), ("D", 0.93), ("E", 0.46), ("F", 0.0),
)


def los_grade(area_per_person: float) -> str:
    for grade, lower in LOS_BANDS:
        if area_per_person >= lower:
            return grade
    return "F"


@dataclass
class Node:
    key: str
    name: str
    x: float
    y: float
    z: float
    kind: str = "space"


@dataclass
class Edge:
    a: str
    b: str
    length_m: float
    speed_mps: float
    width_m: float = 4.0

    @property
    def travel_s(self) -> float:
        return self.length_m / self.speed_mps


@dataclass
class Network:
    nodes: dict[str, Node] = field(default_factory=dict)
    edges: list[Edge] = field(default_factory=list)

    def add_node(self, node: Node) -> Node:
        self.nodes[node.key] = node
        return node

    def add_edge(self, edge: Edge) -> Edge:
        if edge.a not in self.nodes or edge.b not in self.nodes:
            raise KeyError(f"edge references unknown node: {edge.a}->{edge.b}")
        self.edges.append(edge)
        return edge

    def adjacency(self) -> dict[str, list[tuple[str, Edge]]]:
        adj: dict[str, list[tuple[str, Edge]]] = {k: [] for k in self.nodes}
        for edge in self.edges:
            adj[edge.a].append((edge.b, edge))
            adj[edge.b].append((edge.a, edge))
        return adj

    def dijkstra(self, source: str) -> dict[str, float]:
        adj = self.adjacency()
        dist = {k: math.inf for k in self.nodes}
        dist[source] = 0.0
        heap = [(0.0, source)]
        while heap:
            d, node = heapq.heappop(heap)
            if d > dist[node] + 1e-12:
                continue
            for neighbour, edge in adj[node]:
                nd = d + edge.travel_s
                if nd < dist[neighbour] - 1e-12:
                    dist[neighbour] = nd
                    heapq.heappush(heap, (nd, neighbour))
        return dist

    def path(self, source: str, target: str) -> list[str]:
        adj = self.adjacency()
        dist = {k: math.inf for k in self.nodes}
        prev: dict[str, str | None] = {k: None for k in self.nodes}
        dist[source] = 0.0
        heap = [(0.0, source)]
        while heap:
            d, node = heapq.heappop(heap)
            if d > dist[node] + 1e-12:
                continue
            for neighbour, edge in adj[node]:
                nd = d + edge.travel_s
                if nd < dist[neighbour] - 1e-12:
                    dist[neighbour] = nd
                    prev[neighbour] = node
                    heapq.heappush(heap, (nd, neighbour))
        if math.isinf(dist[target]):
            return []
        route: list[str] = []
        cursor: str | None = target
        while cursor is not None:
            route.append(cursor)
            cursor = prev[cursor]
        return list(reversed(route))


def build_network(params: ProjectParams) -> Network:
    """Interchange network: 4 platforms -> concourse -> cores -> street."""
    t, lv = params.transit, params.levels
    net = Network()
    centres = [-42_000.0, -14_000.0, 14_000.0, 42_000.0]
    for i, cy in enumerate(centres, start=1):
        net.add_node(Node(f"P{i}", f"{i} 号站台", 0.0, cy, t.platform_height_mm, "platform"))
    net.add_node(Node("H", "换乘大厅中心", 0.0, 0.0, lv.concourse, "concourse"))
    for i, (sx, sy) in enumerate(((-1, -1), (-1, 1), (1, -1), (1, 1)), start=1):
        net.add_node(Node(f"C{i}", f"核心筒 {i}", sx * 118_000.0, sy * 48_000.0,
                          lv.concourse, "core"))
    net.add_node(Node("S1", "西入口", -132_000.0, 0.0, lv.platform, "street"))
    net.add_node(Node("S2", "东入口", 132_000.0, 0.0, lv.platform, "street"))

    for i, _cy in enumerate(centres, start=1):
        # escalator: 42 m run from the platform centre line to the hall spine,
        # 7.75 m rise, 0.5 m/s (GB 16899 nominal speed)
        length = math.hypot(42.0, (lv.concourse - t.platform_height_mm) / 1000.0)
        net.add_edge(Edge(f"P{i}", "H", length, 0.5, 1.6))
    for i, (sx, _sy) in enumerate(((-1, -1), (-1, 1), (1, -1), (1, 1)), start=1):
        dist = math.hypot(118.0, 48.0)
        net.add_edge(Edge(f"C{i}", "H", dist, t.walking_speed_mps, 6.0))
        net.add_edge(Edge(f"C{i}", "S1" if sx < 0 else "S2",
                          math.hypot(14.0, 48.0), 0.65, 1.2))
    net.add_edge(Edge("S1", "H", 132.0, t.walking_speed_mps, 8.0))
    net.add_edge(Edge("S2", "H", 132.0, t.walking_speed_mps, 8.0))
    return net


def run(params: ProjectParams) -> dict[str, object]:
    net = build_network(params)
    platforms = [k for k, n in net.nodes.items() if n.kind == "platform"]
    matrix: dict[str, dict[str, float]] = {}
    for source in platforms:
        dist = net.dijkstra(source)
        matrix[source] = {
            target: round(dist[target] / 60.0, 2) for target in platforms
        }
    transfer_pairs = [
        (a, b) for i, a in enumerate(platforms) for b in platforms[i + 1:]
    ]
    worst = max(transfer_pairs, key=lambda ab: matrix[ab[0]][ab[1]])
    worst_minutes = matrix[worst[0]][worst[1]]
    route = net.path(worst[0], worst[1])

    # walkway density on the busiest concourse spine edge (escalators and stairs
    # are bottlenecks by design and are checked in transit_capacity)
    busiest = max((e for e in net.edges if e.width_m >= 3.0),
                  key=lambda e: 1.0 / e.width_m)
    flow_pph = params.transit.transfer_pph
    people_per_min = flow_pph / 60.0
    density = people_per_min / (busiest.width_m * params.transit.walking_speed_mps * 60.0)

    return {
        "nodes": len(net.nodes),
        "edges": len(net.edges),
        "transfer_matrix_min": matrix,
        "worst_pair": list(worst),
        "worst_transfer_min": worst_minutes,
        "worst_route": route,
        "transfer_budget_min": 5.0,
        "pass": worst_minutes <= 5.0,
        "concourse_los": los_grade(1.0 / max(density, 1e-9)),
        "concourse_density_p_m2": round(density, 3),
    }
