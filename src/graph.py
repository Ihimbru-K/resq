"""Road network model: intersections/landmarks are nodes, roads are weighted undirected edges."""

import json
import logging
from pathlib import Path

logger = logging.getLogger(__name__)


class RoadGraph:
    def __init__(self):
        self.nodes = {}          # node_id -> {"label": str, "x": int, "y": int}
        self._adjacency = {}     # node_id -> {neighbour_id: weight}
        self._blocked = set()    # frozenset({a, b}) for each blocked road
        self.station = None

    # ---------- construction ----------
    def add_node(self, node_id, label=None, x=0, y=0):
        if node_id in self.nodes:
            raise ValueError(f"Duplicate node: {node_id}")
        self.nodes[node_id] = {"label": label or node_id, "x": x, "y": y}
        self._adjacency[node_id] = {}

    def add_road(self, a, b, weight):
        for node in (a, b):
            if node not in self.nodes:
                raise KeyError(f"Unknown node in road {a}-{b}: {node}")
        if a == b:
            raise ValueError(f"Self-loop not allowed: {a}")
        if weight < 0:
            raise ValueError(f"Negative weight on road {a}-{b}: {weight} (Dijkstra requires >= 0)")
        self._adjacency[a][b] = weight
        self._adjacency[b][a] = weight

    @classmethod
    def from_json(cls, path):
        data = json.loads(Path(path).read_text(encoding="utf-8"))
        graph = cls()
        for node_id, info in data["nodes"].items():
            graph.add_node(node_id, info.get("label"), info.get("x", 0), info.get("y", 0))
        for a, b, weight in data["roads"]:
            graph.add_road(a, b, weight)
        station = data["station"]
        if station not in graph.nodes:
            raise KeyError(f"Station node not in map: {station}")
        graph.station = station
        logger.info("Loaded map %s: %d nodes, %d roads", path, len(graph.nodes), len(data["roads"]))
        return graph

    # ---------- road conditions ----------
    def block_road(self, a, b):
        self._require_road(a, b)
        self._blocked.add(frozenset((a, b)))
        logger.debug("Road blocked: %s - %s", a, b)

    def unblock_road(self, a, b):
        self._blocked.discard(frozenset((a, b)))
        logger.debug("Road reopened: %s - %s", a, b)

    def is_blocked(self, a, b):
        return frozenset((a, b)) in self._blocked

    # ---------- queries ----------
    def neighbours(self, node_id):
        """Yield (neighbour, weight) for every open road leaving node_id."""
        if node_id not in self._adjacency:
            raise KeyError(f"Unknown node: {node_id}")
        for neighbour, weight in self._adjacency[node_id].items():
            if not self.is_blocked(node_id, neighbour):
                yield neighbour, weight

    def road_weight(self, a, b):
        self._require_road(a, b)
        return self._adjacency[a][b]

    def roads(self):
        """All roads once each as (a, b, weight, blocked)."""
        seen = set()
        for a, edges in self._adjacency.items():
            for b, weight in edges.items():
                key = frozenset((a, b))
                if key not in seen:
                    seen.add(key)
                    yield a, b, weight, key in self._blocked

    def label(self, node_id):
        return self.nodes[node_id]["label"]

    def _require_road(self, a, b):
        if b not in self._adjacency.get(a, {}):
            raise KeyError(f"No road between {a} and {b}")
