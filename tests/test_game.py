import logging
from pathlib import Path

from src.challenger import AdaptiveChallenger, RandomChallenger, build_challenge
from src.game_state import LevelSession, Round, load_game_config, load_levels
from src.graph import RoadGraph
from src.heuristics import fewest_roads_route, route_cost, straight_line_route

logging.disable(logging.WARNING)
ROOT = Path(__file__).resolve().parent.parent
CFG = load_game_config(ROOT / "config" / "game.json")
LEVELS = load_levels(ROOT / "config" / "levels.json")
MAP = RoadGraph.from_json(ROOT / "config" / "bamenda_map.json")


def trap_graph():
    """
    S --10-- F         direct road is slow (traffic)
    S --2-- A --2-- F  detour is fast
    """
    g = RoadGraph()
    g.add_node("S", x=0, y=0); g.add_node("A", x=50, y=100); g.add_node("F", x=100, y=0)
    g.add_road("S", "F", 10)
    g.add_road("S", "A", 2)
    g.add_road("A", "F", 2)
    g.station = "S"
    return g


def round_on(graph, fire="F", time_limit=10):
    return Round(build_challenge(graph, fire, [], CFG), time_limit, CFG["scoring"])


# ---------- heuristics ----------
def test_fewest_roads_falls_for_the_slow_direct_road():
    assert fewest_roads_route(trap_graph(), "S", "F").path == ["S", "F"]


def test_straight_line_heads_for_the_fire():
    assert straight_line_route(trap_graph(), "S", "F").path == ["S", "F"]


def test_route_cost_rejects_blocked_road():
    g = trap_graph()
    g.block_road("A", "F")
    assert route_cost(g, ["S", "A", "F"]) == float("inf")


# ---------- round rules ----------
def test_matching_dijkstra_wins():
    r = round_on(trap_graph())
    r.choose("A"); r.choose("F")
    assert r.result.won and r.result.player_cost == 4 and r.result.points > 0


def test_slower_route_loses():
    r = round_on(trap_graph())
    r.choose("F")
    assert not r.result.won and r.result.player_cost == 10 and r.result.optimal_cost == 4


def test_timeout_loses():
    r = round_on(trap_graph(), time_limit=5)
    r.choose("A")
    r.tick(5)
    assert r.result and not r.result.won and "Time ran out" in r.result.reason


def test_cannot_jump_to_non_adjacent_or_blocked_junction():
    g = trap_graph()
    ch = build_challenge(g, "F", [("A", "F")], CFG)
    r = Round(ch, 10, CFG["scoring"])
    r.choose("A")
    assert not r.choose("F")            # road A-F is blocked
    assert r.path == ["S", "A"]


def test_rewind_by_clicking_earlier_junction_and_undo():
    r = round_on(trap_graph())
    r.choose("A")
    r.choose("S")
    assert r.path == ["S"]
    r.choose("A"); r.undo()
    assert r.path == ["S"]


def test_faster_answer_scores_more():
    fast, slow = round_on(trap_graph()), round_on(trap_graph())
    slow.tick(6)
    for r in (fast, slow):
        r.choose("A"); r.choose("F")
    assert fast.result.points > slow.result.points


# ---------- AI challenger ----------
def test_challenge_detects_trap():
    ch = build_challenge(trap_graph(), "F", [], CFG)
    assert ch.optimal.cost == 4 and "fewest roads" in ch.fooled_by()


def test_unreachable_setup_is_rejected():
    assert build_challenge(trap_graph(), "F", [("S", "F"), ("S", "A")], CFG) is None


def test_challenges_always_reachable_and_use_level_blockages():
    ai = AdaptiveChallenger(MAP, LEVELS[3], CFG, seed=1)
    for _ in range(10):
        ch = ai.next_challenge()
        assert ch.optimal.found and len(ch.blocked) == LEVELS[3]["blockages"]
        assert ch.fire != MAP.station


def test_difficulty_rises_after_win_and_falls_after_loss():
    ai = AdaptiveChallenger(MAP, LEVELS[2], CFG, seed=1)
    start = ai.model.target
    ch = ai.next_challenge()
    ai.record_result(ch, ch.optimal.path, won=True)
    assert ai.model.target > start
    ai.record_result(ch, ch.optimal.path, won=False)
    ai.record_result(ch, ch.optimal.path, won=False)
    assert ai.model.target < start


def test_ai_learns_which_habit_fools_the_player():
    ai = AdaptiveChallenger(MAP, LEVELS[2], CFG, seed=2)
    for _ in range(20):
        ch = ai.next_challenge()
        if "fewest roads" in ch.fooled_by():
            ai.record_result(ch, ch.traps["fewest roads"].path, won=False)
            break
    assert ai.model.mistakes["fewest roads"] == 1
    assert "fewest roads" in ai.next_challenge().reason


def test_ai_sets_more_traps_than_random():
    level = LEVELS[2]
    ai, rnd = AdaptiveChallenger(MAP, level, CFG, seed=3), RandomChallenger(MAP, level, CFG, seed=3)
    ai_traps = rnd_traps = 0
    for _ in range(30):
        a, b = ai.next_challenge(), rnd.next_challenge()
        ai.record_result(a, a.optimal.path, won=True)     # a strong player keeps winning
        ai_traps += bool(a.fooled_by())
        rnd_traps += bool(b.fooled_by())
    assert ai_traps > rnd_traps


# ---------- level progression ----------
def test_level_passes_only_with_enough_wins():
    level = dict(LEVELS[1], rounds=3, rounds_to_pass=2)
    session = LevelSession(level, AdaptiveChallenger(MAP, level, CFG, seed=4), CFG["scoring"])
    outcomes = [True, False, True]
    for win in outcomes:
        r = session.start_round()
        for node in (r.challenge.optimal.path[1:] if win else []):
            r.choose(node)
        if not r.result:
            r.tick(level["time_limit"])
        session.finish_round()
    assert session.finished and session.wins == 2 and session.passed
