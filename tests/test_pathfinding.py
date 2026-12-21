from pathlib import Path

import pytest

from src.graph import RoadGraph
from src.pathfinding import NO_ROUTE, dijkstra, explain_route, shortest_route

MAP_PATH = Path(__file__).resolve().parent.parent / "config" / "bamenda_map.json"


def small_graph():
    """
    A --1-- B --1-- C
     \\             /
      ------5------
    Plus an isolated node D.
    """
    g = RoadGraph()
    for n in "ABCD":
        g.add_node(n)
    g.add_road("A", "B", 1)
    g.add_road("B", "C", 1)
    g.add_road("A", "C", 5)
    g.station = "A"
    return g


# ---------- graph construction ----------
def test_negative_weight_rejected():
    g = RoadGraph()
    g.add_node("A"); g.add_node("B")
    with pytest.raises(ValueError):
        g.add_road("A", "B", -1)


def test_unknown_node_rejected():
    g = RoadGraph()
    g.add_node("A")
    with pytest.raises(KeyError):
        g.add_road("A", "Z", 1)


def test_roads_are_undirected():
    g = small_graph()
    assert dict(g.neighbours("C"))["B"] == 1


def test_bamenda_map_loads_and_is_connected():
    g = RoadGraph.from_json(MAP_PATH)
    distances, _ = dijkstra(g, g.station)
    assert set(distances) == set(g.nodes), "every location must be reachable from the station"


# ---------- Dijkstra ----------
def test_prefers_cheaper_multi_hop_route():
    route = shortest_route(small_graph(), "A", "C")
    assert route.path == ["A", "B", "C"]
    assert route.cost == 2


def test_source_equals_target():
    route = shortest_route(small_graph(), "A", "A")
    assert route.path == ["A"] and route.cost == 0


def test_unreachable_destination():
    assert shortest_route(small_graph(), "A", "D") == NO_ROUTE


def test_blocked_road_forces_detour():
    g = small_graph()
    g.block_road("B", "C")
    route = shortest_route(g, "A", "C")
    assert route.path == ["A", "C"] and route.cost == 5


def test_all_roads_blocked_is_unreachable():
    g = small_graph()
    g.block_road("A", "B")
    g.block_road("A", "C")
    assert not shortest_route(g, "A", "C").found


def test_unblock_restores_route():
    g = small_graph()
    g.block_road("B", "C")
    g.unblock_road("B", "C")
    assert shortest_route(g, "A", "C").cost == 2


def test_matches_brute_force_on_real_map():
    """Cross-check our Dijkstra against exhaustive search of all simple paths."""
    g = RoadGraph.from_json(MAP_PATH)

    def brute_force(src, dst):
        best = float("inf")
        stack = [(src, 0, {src})]
        while stack:
            node, cost, visited = stack.pop()
            if node == dst:
                best = min(best, cost)
                continue
            for nb, w in g.neighbours(node):
                if nb not in visited:
                    stack.append((nb, cost + w, visited | {nb}))
        return best

    distances, _ = dijkstra(g, g.station)
    for target in g.nodes:
        assert distances[target] == brute_force(g.station, target), target


def test_explanation_mentions_total():
    g = small_graph()
    text = explain_route(g, shortest_route(g, "A", "C"))
    assert "2 min" in text and "A -> B -> C" in text
