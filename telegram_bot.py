"""ResQ on Telegram (S5: interface to another system).

Setup (2 minutes):
  1. In Telegram, message @BotFather, send /newbot, and copy the token it gives you.
  2. Set it as an environment variable (never put it in the code or on GitHub):
       Windows PowerShell:  $env:TELEGRAM_BOT_TOKEN="123456:ABC..."
       macOS/Linux:         export TELEGRAM_BOT_TOKEN="123456:ABC..."
  3. python telegram_bot.py
  4. Open your bot in Telegram and send /start

Uses only the Python standard library (urllib) to call the Telegram Bot API with long polling,
so no extra package is needed. All game logic comes from src/chat_game.py.
"""

import json
import logging
import os
import sys
import time
import urllib.parse
import urllib.request
import uuid
from pathlib import Path

from src.chat_game import ChatGame
from src.game_state import load_game_config, load_levels
from src.graph import RoadGraph
from src.map_render import render_round_png

ROOT = Path(__file__).resolve().parent
logger = logging.getLogger("telegram_bot")


class TelegramAPI:
    def __init__(self, token, opener=urllib.request.urlopen):
        self.base = f"https://api.telegram.org/bot{token}/"
        self.opener = opener

    def call(self, method, params=None, timeout=40):
        data = urllib.parse.urlencode(params or {}).encode()
        with self.opener(urllib.request.Request(self.base + method, data=data), timeout=timeout) as resp:
            payload = json.loads(resp.read().decode())
        if not payload.get("ok"):
            raise RuntimeError(f"Telegram error on {method}: {payload}")
        return payload["result"]

    def send_message(self, chat_id, text):
        return self.call("sendMessage", {"chat_id": chat_id, "text": text})

    def send_photo(self, chat_id, png_bytes, caption=""):
        boundary = uuid.uuid4().hex
        parts = []
        for name, value in (("chat_id", str(chat_id)), ("caption", caption)):
            parts.append(f'--{boundary}\r\nContent-Disposition: form-data; name="{name}"\r\n\r\n{value}\r\n'.encode())
        parts.append(f'--{boundary}\r\nContent-Disposition: form-data; name="photo"; filename="map.png"\r\n'
                     f"Content-Type: image/png\r\n\r\n".encode() + png_bytes + b"\r\n")
        parts.append(f"--{boundary}--\r\n".encode())
        req = urllib.request.Request(self.base + "sendPhoto", data=b"".join(parts),
                                     headers={"Content-Type": f"multipart/form-data; boundary={boundary}"})
        with self.opener(req, timeout=60) as resp:
            return json.loads(resp.read().decode())


def deliver(api, game, chat_id, replies):
    for reply in replies:
        if reply.map_round is not None:
            png = render_round_png(reply.map_round, game.number, show_best=reply.show_best)
            api.send_photo(chat_id, png, caption=reply.text[:1000])
        else:
            api.send_message(chat_id, reply.text)


def run(api, game, poll_timeout=30, max_loops=None):
    offset, loops = None, 0
    logger.info("ResQ bot started")
    while max_loops is None or loops < max_loops:
        loops += 1
        try:
            params = {"timeout": poll_timeout}
            if offset is not None:
                params["offset"] = offset
            updates = api.call("getUpdates", params, timeout=poll_timeout + 10)
        except Exception as exc:                          # network hiccup: wait and retry
            logger.warning("getUpdates failed: %s", exc)
            time.sleep(3)
            continue
        for upd in updates:
            offset = upd["update_id"] + 1
            msg = upd.get("message") or {}
            chat_id, text = msg.get("chat", {}).get("id"), msg.get("text")
            if chat_id is None or text is None:
                continue
            try:
                deliver(api, game, chat_id, game.handle(chat_id, text))
            except Exception:
                logger.exception("Failed to handle message from %s", chat_id)


def main():
    token = os.environ.get("TELEGRAM_BOT_TOKEN")
    if not token:
        sys.exit("Set TELEGRAM_BOT_TOKEN first (see the instructions at the top of telegram_bot.py).")
    (ROOT / "logs").mkdir(exist_ok=True)
    logging.basicConfig(filename=ROOT / "logs" / "telegram.log", level=logging.INFO,
                        format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    logging.getLogger().addHandler(logging.StreamHandler())
    graph = RoadGraph.from_json(ROOT / "config" / "bamenda_map.json")
    game = ChatGame(graph, load_levels(ROOT / "config" / "levels.json"), load_game_config(ROOT / "config" / "game.json"))
    print("ResQ Telegram bot running. Open your bot in Telegram and send /start. Ctrl+C to stop.")
    run(TelegramAPI(token), game)


if __name__ == "__main__":
    main()
