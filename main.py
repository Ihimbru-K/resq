"""ResQ (Fire Rescue Bamenda) - start the game.

    python main.py                 normal play: Level 1 first, each level unlocks the next
    python main.py --seed 10       same fires every time (use for the live demo)
    python main.py --unlock-all    open all levels (demo / testing only)
"""

import argparse
import logging
from pathlib import Path

from src.game_state import load_game_config, load_levels
from src.game_ui import Game
from src.graph import RoadGraph

ROOT = Path(__file__).resolve().parent


def main():
    parser = argparse.ArgumentParser(description="ResQ - Fire Rescue Bamenda")
    parser.add_argument("--seed", type=int, default=None, help="fix the AI's random choices (repeatable demo)")
    parser.add_argument("--unlock-all", action="store_true", help="open all levels without passing them")
    args = parser.parse_args()

    (ROOT / "logs").mkdir(exist_ok=True)
    logging.basicConfig(filename=ROOT / "logs" / "game.log", level=logging.INFO,
                        format="%(asctime)s %(levelname)s %(name)s: %(message)s")

    graph = RoadGraph.from_json(ROOT / "config" / "bamenda_map.json")
    levels = load_levels(ROOT / "config" / "levels.json")
    cfg = load_game_config(ROOT / "config" / "game.json")
    Game(graph, levels, cfg, seed=args.seed, unlock_all=args.unlock_all).run()


if __name__ == "__main__":
    main()
