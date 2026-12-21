"""AI challenger: an adaptive agent that designs each emergency.

Each round it samples many candidate setups (fire location + blocked roads). For every candidate it
runs Dijkstra for the true shortest route, then runs the human-like heuristics from heuristics.py to
predict whether a player reasoning 'by eye' would be fooled. That gives a predicted difficulty.
It then picks the candidate closest to its target difficulty for this player.

Adaptation:
  * target difficulty goes up after a win and down after a loss (keeps the player challenged);
  * when the player's wrong route matches a heuristic, that heuristic's trap gets more weight
    (the AI learns which mistake this player makes and trains them on it).
The baseline (RandomChallenger) picks fire and blockages at random.
"""

import copy
import random
from dataclasses import dataclass, field

from src.heuristics import HEURISTICS
from src.pathfinding import shortest_route

INF = float("inf")


@dataclass
class Challenge:
    fire: str
    blocked: list                 # [(a, b), ...]
    graph: object                 # copy of the map with the blockages applied
    optimal: object               # Dijkstra Route
    traps: dict                   # heuristic name -> Route the heuristic would take
    difficulty: float
    reason: str = ""

    def fooled_by(self):
        return [h for h, r in self.traps.items() if r.cost > self.optimal.cost]


@dataclass
class PlayerModel:
    target: float
    mistakes: dict = field(default_factory=lambda: {h: 0 for h in HEURISTICS})
    wins: int = 0
    losses: int = 0


def build_challenge(graph, fire, blocked, cfg, mistakes=None):
    """Analyse one candidate setup. Returns None if the fire cannot be reached."""
    g = copy.deepcopy(graph)
    for a, b in blocked:
        g.block_road(a, b)
    optimal = shortest_route(g, g.station, fire)
    if not optimal.found or len(optimal.path) < 2:
        return None
    traps = {name: h(g, g.station, fire) for name, h in HEURISTICS.items()}

    mistakes = mistakes or {h: 0 for h in HEURISTICS}
    weights = {h: 1 + mistakes[h] for h in HEURISTICS}
    trap_score = 0.0
    for name, route in traps.items():
        if route.cost > optimal.cost:
            extra = 1.0 if route.cost == INF else min(1.0, (route.cost - optimal.cost) / optimal.cost * 3)
            trap_score += weights[name] * (0.5 + 0.5 * extra)
    trap_score /= sum(weights.values())
    length_score = min(1.0, (len(optimal.path) - 2) / 3)     # 1 road = 0, 4+ roads = 1
    c = cfg["challenger"]
    difficulty = c["weight_traps"] * trap_score + c["weight_route_length"] * length_score
    return Challenge(fire, list(blocked), g, optimal, traps, round(difficulty, 3))


def _candidate_roads(graph):
    return [(a, b) for a, b, _, _ in graph.roads()]


class AdaptiveChallenger:
    name = "AI challenger"

    def __init__(self, graph, level, cfg, seed=None):
        self.graph, self.level, self.cfg = graph, level, cfg
        self.rng = random.Random(seed)
        self.model = PlayerModel(target=level["start_difficulty"])
        self.last_fire = None

    def next_challenge(self):
        zones = self.level["fire_zones"] or [n for n in self.graph.nodes if n != self.graph.station]
        roads = _candidate_roads(self.graph)
        best, best_gap = None, INF
        for _ in range(self.cfg["challenger"]["candidates_per_round"]):
            fire = self.rng.choice(zones)
            if fire == self.last_fire:
                continue
            blocked = self.rng.sample(roads, self.level["blockages"])
            ch = build_challenge(self.graph, fire, blocked, self.cfg, self.model.mistakes)
            if ch is None:
                continue
            gap = abs(ch.difficulty - self.model.target)
            if gap < best_gap:
                best, best_gap = ch, gap
        best.reason = self._explain(best)
        self.last_fire = best.fire
        return best

    def record_result(self, challenge, player_path, won):
        step = self.cfg["challenger"]["difficulty_step"]
        if won:
            self.model.wins += 1
            self.model.target = min(1.0, self.model.target + step)
        else:
            self.model.losses += 1
            self.model.target = max(0.0, self.model.target - step)
            for name, route in challenge.traps.items():
                if route.found and route.path == list(player_path):
                    self.model.mistakes[name] += 1

    def _explain(self, ch):
        g = self.graph
        lines = [f"AI set this fire at {g.label(ch.fire)}"
                 + (" and blocked " + ", ".join(f"{g.label(a)}-{g.label(b)}" for a, b in ch.blocked) if ch.blocked else "")
                 + "."]
        lines.append(f"Predicted difficulty {ch.difficulty:.2f}, aiming for {self.model.target:.2f}.")
        if self.model.wins + self.model.losses:
            lines.append(f"Your record so far: {self.model.wins} won, {self.model.losses} lost.")
        worst = max(self.model.mistakes, key=self.model.mistakes.get)
        if self.model.mistakes[worst]:
            lines.append(f"You were caught by the '{worst}' trap {self.model.mistakes[worst]}x, so it tests that more.")
        return "\n".join(lines)


class RandomChallenger:
    """Baseline: random fire, random blockages."""
    name = "Random"

    def __init__(self, graph, level, cfg, seed=None):
        self.graph, self.level, self.cfg = graph, level, cfg
        self.rng = random.Random(seed)

    def next_challenge(self):
        zones = self.level["fire_zones"] or [n for n in self.graph.nodes if n != self.graph.station]
        roads = _candidate_roads(self.graph)
        while True:
            ch = build_challenge(self.graph, self.rng.choice(zones),
                                 self.rng.sample(roads, self.level["blockages"]), self.cfg)
            if ch is not None:
                ch.reason = "Random fire location and blockages."
                return ch

    def record_result(self, challenge, player_path, won):
        pass
