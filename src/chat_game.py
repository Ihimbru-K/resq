"""ResQ as a chat game: text in, text (+ map image) out. Transport-agnostic, so a
Telegram adapter (telegram_bot.py) or a future WhatsApp adapter can use it unchanged.

Flow per chat:
  /start or /mission  -> AI challenger designs a mission; we send the map and instructions
  "3 7 9"             -> the player's route as junction numbers; we grade it with Dijkstra
  /level 2            -> switch level (only if unlocked)
  /score              -> progress so far
"""

import logging
import re
from dataclasses import dataclass, field

from src.challenger import AdaptiveChallenger
from src.game_state import LevelSession, Round
from src.heuristics import route_cost

logger = logging.getLogger(__name__)

HELP = ("ResQ - Fire Rescue Bamenda\n"
        "Find the fastest road from the FIRE STATION to the FIRE.\n"
        "Send your route as junction numbers, e.g.  3 7 9\n"
        "(don't include the station; end at the fire).\n\n"
        "/mission  new mission\n/level 2  change level\n/score  your progress\n/help  this message")


@dataclass
class Reply:
    text: str
    map_round: object = None          # a Round to draw, or None
    show_best: bool = False


@dataclass
class Player:
    level_id: int = 1
    unlocked: int = 1
    session: LevelSession = None
    round: Round = None
    total_score: int = 0
    history: list = field(default_factory=list)


class ChatGame:
    def __init__(self, graph, levels, cfg, seed=None):
        self.graph, self.levels, self.cfg = graph, levels, cfg
        self.seed = seed
        self.players = {}
        # stable junction numbers: station is 0, the rest alphabetically by name
        others = sorted((n for n in graph.nodes if n != graph.station), key=graph.label)
        self.number = {graph.station: 0, **{n: i + 1 for i, n in enumerate(others)}}
        self.node_of = {v: k for k, v in self.number.items()}

    # ---------- public ----------
    def handle(self, chat_id, text):
        p = self.players.setdefault(chat_id, Player())
        text = (text or "").strip()
        cmd = text.split()[0].lower() if text else ""
        if cmd in ("/start", "/help"):
            replies = [Reply(HELP), Reply("Junction numbers:\n" + self.legend())]
            return replies + ([self._new_mission(p)] if cmd == "/start" else [])
        if cmd == "/mission":
            return [self._new_mission(p)]
        if cmd == "/score":
            return [Reply(self._score_text(p))]
        if cmd == "/level":
            return [self._change_level(p, text)]
        if re.fullmatch(r"[\d\s,\-]+", text) and text.strip(" ,-"):
            return self._answer(p, text)
        return [Reply("Send your route as junction numbers, e.g.  3 7 9   (or /help)")]

    def legend(self):
        return "\n".join(f"{num:>2}  {self.graph.label(node)}" for node, num in
                         sorted(self.number.items(), key=lambda kv: kv[1]))

    # ---------- internals ----------
    def _ensure_session(self, p):
        if p.session is None or p.session.finished:
            level = self.levels[p.level_id]
            challenger = AdaptiveChallenger(self.graph, level, self.cfg, seed=self.seed)
            p.session = LevelSession(level, challenger, self.cfg["scoring"])

    def _new_mission(self, p):
        self._ensure_session(p)
        p.round = p.session.start_round()
        ch = p.round.challenge
        lvl = self.levels[p.level_id]
        lines = [f"NEW EMERGENCY! (Level {p.level_id}: {lvl['name']}, mission {len(p.session.results) + 1}"
                 f" of {lvl['rounds']})",
                 f"Fire reported at {self.graph.label(ch.fire)} (junction {self.number[ch.fire]}).",
                 "Start: Fire Station (0)."]
        for a, b in ch.blocked:
            lines.append(f"Road CLOSED: {self.graph.label(a)} - {self.graph.label(b)}")
        lines.append(f"Reply with your route as junction numbers, ending with {self.number[ch.fire]}.")
        return Reply("\n".join(lines), map_round=p.round)

    def _parse(self, text):
        nums = [int(t) for t in re.split(r"[\s,\-]+", text.strip(" ,-")) if t]
        if any(n not in self.node_of for n in nums):
            return None
        path = [self.node_of[n] for n in nums]
        if path and path[0] == self.graph.station:
            path = path[1:]
        return [self.graph.station] + path

    def _answer(self, p, text):
        if p.round is None or p.round.result:
            return [Reply("No active mission. Send /mission to get one.")]
        path = self._parse(text)
        if path is None:
            return [Reply("I don't know one of those junction numbers. Check the map and try again.")]
        r = p.round
        ch = r.challenge
        if path[-1] != ch.fire:
            return [Reply(f"Your route must end at the fire: junction {self.number[ch.fire]} "
                          f"({self.graph.label(ch.fire)}). Try again.")]
        if route_cost(r.graph, path) == float("inf") or len(set(path)) != len(path):
            return [Reply("That route uses a road that doesn't exist, is closed, or visits a junction twice. "
                          "Try again.")]
        # replay the route through the same rules as the pygame game
        for node in path[1:]:
            r.choose(node)
        p.session.finish_round()
        res = r.result
        p.total_score += res.points
        p.history.append(res.won)
        logger.info("chat mission: fire=%s route=%s cost=%s best=%s won=%s",
                    ch.fire, path, res.player_cost, res.optimal_cost, res.won)

        best = " -> ".join(self.graph.label(n) for n in ch.optimal.path)
        if res.won:
            msg = [f"MISSION SUCCESS! {res.player_cost} min, the best possible time. +{res.points} points"]
        else:
            late = res.player_cost - res.optimal_cost
            msg = [f"TOO SLOW: your route takes {res.player_cost} min, the best takes {res.optimal_cost} min "
                   f"({late} min late).", f"Best route: {best}"]
            for habit, route in ch.traps.items():
                if route.found and route.path == path:
                    msg.append({"fewest roads": "Fire Chief: you picked the route with the fewest roads, "
                                                "but traffic made it slower.",
                                "straight towards the fire": "Fire Chief: you headed straight for the fire, "
                                                             "but those roads are slow."}[habit])
                    break
        replies = [Reply("\n".join(msg), map_round=r, show_best=True)]

        s = p.session
        if s.finished:
            lvl = self.levels[p.level_id]
            if s.passed:
                text_end = f"LEVEL {p.level_id} COMPLETE! {s.wins} of {lvl['rounds']} missions won."
                if p.level_id < max(self.levels):
                    p.unlocked = max(p.unlocked, p.level_id + 1)
                    p.level_id += 1
                    text_end += f" Level {p.level_id} unlocked. Send /mission to continue."
                else:
                    text_end += " You beat every level!"
            else:
                text_end = (f"Level failed: {s.wins} of {lvl['rounds']} won (need {lvl['rounds_to_pass']}). "
                            "Send /mission to try again.")
            replies.append(Reply(text_end))
        else:
            replies.append(Reply("Send /mission for the next emergency."))
        return replies

    def _change_level(self, p, text):
        parts = text.split()
        if len(parts) < 2 or not parts[1].isdigit() or int(parts[1]) not in self.levels:
            return Reply(f"Usage: /level 1 to /level {max(self.levels)}")
        lid = int(parts[1])
        if lid > p.unlocked:
            return Reply(f"Level {lid} is locked. Win Level {lid - 1} first.")
        p.level_id, p.session, p.round = lid, None, None
        return Reply(f"Level {lid}: {self.levels[lid]['name']}. Send /mission to start.")

    def _score_text(self, p):
        won = sum(p.history)
        return (f"Level {p.level_id} (unlocked up to {p.unlocked}). Missions played: {len(p.history)}, "
                f"won: {won}. Total score: {p.total_score}.")
