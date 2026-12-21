"""Dijkstra's shortest-path algorithm, implemented from scratch (no NetworkX).

How it works, in one paragraph for the jury:
We keep a priority queue of (cost so far, node). We always expand the cheapest
unexplored node; because every road weight is >= 0, the first time a node is
popped its cost is final. For each open road out of it we check whether going
through it gives the neighbour a cheaper cost; if so we record the cost and the
'previous' node. Following 'previous' backwards from the target gives the route.
"""

import heapq
import logging
from dataclasses import dataclass

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class Route:
    path: list          # node ids from source to target, inclusive
    cost: float         # total travel minutes

    @property
    def found(self):
        return bool(self.path)


NO_ROUTE = Route(path=[], cost=float("inf"))


def dijkstra(graph, source):
    """Return (distances, previous) for every node reachable from source."""
    if source not in graph.nodes:
        raise KeyError(f"Unknown source node: {source}")

    distances = {source: 0}
    previous = {}
    settled = set()
    queue = [(0, source)]

    while queue:
        cost, node = heapq.heappop(queue)
        if node in settled:
            continue                      # stale queue entry
        settled.add(node)
        for neighbour, weight in graph.neighbours(node):
            new_cost = cost + weight
            if new_cost < distances.get(neighbour, float("inf")):
                distances[neighbour] = new_cost
                previous[neighbour] = node
                heapq.heappush(queue, (new_cost, neighbour))

    return distances, previous


def shortest_route(graph, source, target):
    """Cheapest Route from source to target, or NO_ROUTE if target is unreachable."""
    if target not in graph.nodes:
        raise KeyError(f"Unknown target node: {target}")
    distances, previous = dijkstra(graph, source)
    if target not in distances:
        logger.warning("No open route from %s to %s", source, target)
        return NO_ROUTE

    path = [target]
    while path[-1] != source:
        path.append(previous[path[-1]])
    path.reverse()
    return Route(path=path, cost=distances[target])


def explain_route(graph, route):
    """Human-readable explanation shown in-game."""
    if not route.found:
        return "No route available: every road to this location is blocked."
    stops = " -> ".join(graph.label(n) for n in route.path)
    legs = [f"{graph.road_weight(a, b)}" for a, b in zip(route.path, route.path[1:])]
    return f"Route: {stops}  |  {' + '.join(legs)} = {route.cost} min (cheapest of all open routes)"
