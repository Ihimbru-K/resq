"""Models of how people tend to pick a route by eye. The AI challenger uses them to predict
which fire/blockage setups will fool a player, and the evaluation uses them as simulated players."""

import math
from collections import deque

from src.pathfinding import NO_ROUTE, Route


def route_cost(graph, path):
    """Total minutes for a path, or inf if it uses a missing or blocked road."""
    total = 0
    for a, b in zip(path, path[1:]):
        if b not in dict(graph.neighbours(a)):
            return float("inf")
        total += graph.road_weight(a, b)
    return total


def fewest_roads_route(graph, source, target):
    """'Take the route with the fewest turns.' Breadth-first search on road count; ties go to lower cost."""
    best = {source: (0, 0)}                 # node -> (hops, cost)
    previous = {}
    queue = deque([source])
    while queue:
        node = queue.popleft()
        hops, cost = best[node]
        for nb, w in sorted(graph.neighbours(node)):
            cand = (hops + 1, cost + w)
            if nb not in best or cand < best[nb]:
                best[nb] = cand
                previous[nb] = node
                queue.append(nb)
    if target not in best:
        return NO_ROUTE
    path = [target]
    while path[-1] != source:
        path.append(previous[path[-1]])
    path.reverse()
    return Route(path, best[target][1])


def straight_line_route(graph, source, target):
    """'Head towards the fire.' At each junction take the open road whose end is closest on the map
    to the fire. Can get stuck in a dead end, which returns NO_ROUTE."""
    tx, ty = graph.nodes[target]["x"], graph.nodes[target]["y"]

    def distance(n):
        return math.hypot(graph.nodes[n]["x"] - tx, graph.nodes[n]["y"] - ty)

    path, visited = [source], {source}
    while path[-1] != target:
        options = [nb for nb, _ in graph.neighbours(path[-1]) if nb not in visited]
        if not options:
            return NO_ROUTE
        nxt = min(options, key=lambda n: (distance(n), n))
        path.append(nxt)
        visited.add(nxt)
    return Route(path, route_cost(graph, path))


HEURISTICS = {
    "fewest roads": fewest_roads_route,
    "straight towards the fire": straight_line_route,
}
