import io
import json
import logging
from pathlib import Path

from src.chat_game import ChatGame
from src.game_state import load_game_config, load_levels
from src.graph import RoadGraph
from src.map_render import render_round_png

logging.disable(logging.WARNING)
ROOT = Path(__file__).resolve().parent.parent
CFG = load_game_config(ROOT / "config" / "game.json")
LEVELS = load_levels(ROOT / "config" / "levels.json")
MAP = RoadGraph.from_json(ROOT / "config" / "bamenda_map.json")


def game():
    return ChatGame(MAP, LEVELS, CFG, seed=1)


def numbers(g, path):
    return " ".join(str(g.number[n]) for n in path[1:])


def test_start_sends_help_legend_and_a_mission_with_map():
    g = game()
    replies = g.handle(42, "/start")
    assert "ResQ" in replies[0].text
    assert "Fire Station" in replies[1].text
    assert "NEW EMERGENCY" in replies[-1].text and replies[-1].map_round is not None


def test_best_route_wins_and_scores():
    g = game()
    g.handle(1, "/mission")
    best = g.players[1].round.challenge.optimal.path
    replies = g.handle(1, numbers(g, best))
    assert "MISSION SUCCESS" in replies[0].text
    assert g.players[1].total_score > 0


def test_station_number_in_answer_is_accepted():
    g = game()
    g.handle(1, "/mission")
    best = g.players[1].round.challenge.optimal.path
    assert "MISSION SUCCESS" in g.handle(1, "0 " + numbers(g, best))[0].text


def test_slower_route_loses_and_shows_best_route():
    g = game()
    g.handle(1, "/help")
    g.players[1].unlocked = 3
    g.handle(1, "/level 3")                  # hard level: the AI sets traps
    trap = None
    for _ in range(40):                      # find a mission with a trap
        g.handle(1, "/mission")
        ch = g.players[1].round.challenge
        trap = ch.traps["fewest roads"]
        if trap.found and trap.cost > ch.optimal.cost:
            break
    assert trap.found and trap.cost > ch.optimal.cost
    replies = g.handle(1, numbers(g, trap.path))
    assert "TOO SLOW" in replies[0].text and "Best route" in replies[0].text


def test_invalid_answers_do_not_end_the_mission():
    g = game()
    g.handle(1, "/mission")
    assert "don't know" in g.handle(1, "99")[0].text
    assert "must end at the fire" in g.handle(1, "1")[0].text or "doesn't exist" in g.handle(1, "1")[0].text
    assert g.players[1].round.result is None


def test_level_lock_and_unlock():
    g = game()
    assert "locked" in g.handle(1, "/level 2")[0].text
    for _ in range(LEVELS[1]["rounds"]):
        g.handle(1, "/mission")
        g.handle(1, numbers(g, g.players[1].round.challenge.optimal.path))
    assert g.players[1].unlocked == 2 and g.players[1].level_id == 2


def test_each_chat_has_its_own_progress():
    g = game()
    g.handle(1, "/mission")
    g.handle(2, "/mission")
    g.handle(1, numbers(g, g.players[1].round.challenge.optimal.path))
    assert len(g.players[1].history) == 1 and len(g.players[2].history) == 0


def test_map_png_renders():
    g = game()
    g.handle(1, "/mission")
    png = render_round_png(g.players[1].round, g.number)
    assert png[:8] == b"\x89PNG\r\n\x1a\n" and len(png) > 10_000


def test_telegram_adapter_with_fake_server():
    import telegram_bot
    sent = []

    class FakeResp(io.BytesIO):
        def __enter__(self):
            return self

        def __exit__(self, *a):
            pass

    def opener(req, timeout=0):
        method = req.full_url.rsplit("/", 1)[-1]
        sent.append(method)
        if method == "getUpdates" and sent.count("getUpdates") == 1:
            result = [{"update_id": 5, "message": {"chat": {"id": 7}, "text": "/start"}}]
        else:
            result = [] if method == "getUpdates" else {"message_id": 1}
        return FakeResp(json.dumps({"ok": True, "result": result}).encode())

    api = telegram_bot.TelegramAPI("TEST", opener=opener)
    telegram_bot.run(api, game(), poll_timeout=0, max_loops=2)
    assert sent.count("sendMessage") == 2 and sent.count("sendPhoto") == 1
