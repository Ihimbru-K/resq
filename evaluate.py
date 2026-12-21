"""Compare the adaptive AI challenger with the random baseline, using simulated players.

A simulated player finds the true shortest route with probability `skill`; otherwise they fall
back on a by-eye habit (one of the heuristics). Each simulated player plays sessions of 10 rounds.

What we measure:
  * trap rate: share of challenges where a by-eye habit gives a longer route than Dijkstra
    (higher = more learning moments);
  * player win rate: a good challenger keeps weak AND strong players near a balanced ~50-60%,
    instead of boring strong players and crushing weak ones.

Usage:  python evaluate.py [--sessions 60]
"""

import argparse
import logging
import random
from pathlib import Path
from statistics import mean

from src.challenger import AdaptiveChallenger, RandomChallenger
from src.game_state import load_game_config, load_levels
from src.graph import RoadGraph

ROOT = Path(__file__).resolve().parent
PLAYERS = {
    "Weak player (finds best route 30%)": (0.30, "fewest roads"),
    "Average player (60%)": (0.60, "straight towards the fire"),
    "Strong player (90%)": (0.90, "fewest roads"),
}
ROUNDS_PER_SESSION = 10


def simulated_choice(challenge, skill, habit, rng):
    if rng.random() < skill:
        return challenge.optimal
    return challenge.traps[habit]


def run(graph, level, cfg, challenger_cls, skill, habit, sessions):
    wins, traps = [], []
    for s in range(sessions):
        rng = random.Random(1000 + s)
        challenger = challenger_cls(graph, level, cfg, seed=s)
        for _ in range(ROUNDS_PER_SESSION):
            ch = challenger.next_challenge()
            route = simulated_choice(ch, skill, habit, rng)
            won = route.found and route.cost == ch.optimal.cost
            challenger.record_result(ch, route.path, won)
            wins.append(won)
            traps.append(bool(ch.fooled_by()))
    return 100 * mean(wins), 100 * mean(traps)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--sessions", type=int, default=60)
    args = parser.parse_args()
    logging.basicConfig(level=logging.ERROR)

    graph = RoadGraph.from_json(ROOT / "config" / "bamenda_map.json")
    levels = load_levels(ROOT / "config" / "levels.json")
    cfg = load_game_config(ROOT / "config" / "game.json")
    level = levels[2]

    rows = []
    for pname, (skill, habit) in PLAYERS.items():
        for cls in (RandomChallenger, AdaptiveChallenger):
            win, trap = run(graph, level, cfg, cls, skill, habit, args.sessions)
            rows.append((pname, cls.name, win, trap))

    table = "| Player | Challenger | Player win rate | Trap rate |\n|---|---|---|---|\n" + "\n".join(
        f"| {p} | {c} | {w:.0f}% | {t:.0f}% |" for p, c, w, t in rows)
    print(table)
    out = ROOT / "docs" / "evaluation.md"
    out.parent.mkdir(exist_ok=True)
    out.write_text(f"# Evaluation (Level 2 settings, {args.sessions} sessions x {ROUNDS_PER_SESSION} rounds)\n\n"
                   f"{table}\n", encoding="utf-8")
    print(f"\nSaved to {out}")


if __name__ == "__main__":
    main()
