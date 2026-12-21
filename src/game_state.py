"""Round and level rules, independent of graphics.

A round: the player builds a route from the station to the fire one junction at a time.
The round is WON only if the route reaches the fire within the time limit AND costs exactly as
little as Dijkstra's shortest route."""

import json
import logging
from dataclasses import dataclass
from pathlib import Path

from src.heuristics import route_cost

logger = logging.getLogger(__name__)


def load_levels(path):
    return {lvl["id"]: lvl for lvl in json.loads(Path(path).read_text(encoding="utf-8"))["levels"]}


def load_game_config(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


@dataclass
class RoundResult:
    won: bool
    player_cost: float
    optimal_cost: float
    seconds_left: float
    points: int
    reason: str


class Round:
    def __init__(self, challenge, time_limit, scoring):
        self.challenge = challenge
        self.graph = challenge.graph
        self.time_left = float(time_limit)
        self.scoring = scoring
        self.path = [self.graph.station]
        self.result = None

    # ---------- player actions ----------
    def next_options(self):
        """Junctions the player may click next: open roads from the route's end, no revisits."""
        if self.result:
            return []
        return [nb for nb, _ in self.graph.neighbours(self.path[-1]) if nb not in self.path]

    def choose(self, node):
        """Extend (or rewind) the route. Returns True if the click did something."""
        if self.result:
            return False
        if node in self.path[:-1]:
            self.path = self.path[: self.path.index(node) + 1]      # click back to rewind
            return True
        if node not in self.next_options():
            return False
        self.path.append(node)
        if node == self.challenge.fire:
            self.submit()
        return True

    def undo(self):
        if not self.result and len(self.path) > 1:
            self.path.pop()

    def cost_so_far(self):
        return route_cost(self.graph, self.path)

    # ---------- time ----------
    def tick(self, seconds):
        if self.result:
            return
        self.time_left = max(0.0, self.time_left - seconds)
        if self.time_left == 0:
            self.submit(timed_out=True)

    # ---------- outcome ----------
    def submit(self, timed_out=False):
        optimal = self.challenge.optimal.cost
        reached = self.path[-1] == self.challenge.fire
        cost = self.cost_so_far() if reached else float("inf")
        if timed_out and not reached:
            won, reason = False, "Time ran out before your truck reached the fire."
        elif not reached:
            won, reason = False, "Your route does not reach the fire."
        elif cost == optimal:
            won, reason = True, f"Perfect! {cost} min, the same as Dijkstra's shortest route."
        else:
            won, reason = False, f"Your route takes {cost} min. The shortest takes {optimal} min ({cost - optimal} min slower)."
        points = 0
        if won:
            points = self.scoring["round_won"] + round(self.time_left) * self.scoring["points_per_second_left"]
        self.result = RoundResult(won, cost, optimal, self.time_left, points, reason)
        logger.info("Round at %s: path=%s cost=%s optimal=%s won=%s",
                    self.challenge.fire, self.path, cost, optimal, won)
        return self.result


class LevelSession:
    def __init__(self, level, challenger, scoring):
        self.level = level
        self.challenger = challenger
        self.scoring = scoring
        self.results = []
        self.round = None

    @property
    def round_number(self):
        return len(self.results) + (1 if self.round and not self.round.result else 0)

    def start_round(self):
        self.round = Round(self.challenger.next_challenge(), self.level["time_limit"], self.scoring)
        return self.round

    def finish_round(self):
        """Call after the round has a result; feeds the result back to the AI challenger."""
        r = self.round
        self.results.append(r.result)
        self.challenger.record_result(r.challenge, r.path, r.result.won)

    @property
    def finished(self):
        return len(self.results) >= self.level["rounds"]

    @property
    def wins(self):
        return sum(r.won for r in self.results)

    @property
    def score(self):
        return sum(r.points for r in self.results)

    @property
    def passed(self):
        return self.wins >= self.level["rounds_to_pass"]
