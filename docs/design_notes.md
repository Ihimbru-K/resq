# Design notes

Short notes on the main decisions, and why we made them.

## 1. Rules engine separate from graphics
`game_state.py`, `challenger.py`, `pathfinding.py` and `graph.py` never import pygame. **Why:** the same engine runs the pygame game, the Telegram bot, the tests and the evaluation. A rule changes in one place only.

## 2. Our own Dijkstra, not NetworkX
**Why:** it's the core algorithm of the project and we must be able to explain it. It is about 30 lines with a priority queue (`heapq`), and a test checks it against brute-force search over every path on the real map.

## 3. Win rule: "as fast as the best route", plus a time limit
We considered allowing routes up to 10% slower. We chose an exact match because the game trains one skill: finding *the* fastest route. The time limit (30, 20, 15 s) adds pressure, like a real dispatch.

## 4. Traffic in the map weights
The first map used plain distances, so the route with the fewest roads was almost always the fastest and there were no real decisions. We added traffic (for example, Station → City Chemist takes 11 min). After that, about 60% of random missions contained a trap. The weights are estimates; see "Limits" in the README.

## 5. Why the AI is a mission designer, not a dispatcher
Dijkstra already solves "what is the fastest route", so an AI that also picks routes would add nothing. The open question is *which mission to give this player next*. So the AI searches over candidate missions and uses models of human habits to predict which ones will teach something.

## 6. Two simple habit models instead of machine learning
We had no real player data on the day, so we hand-wrote two explainable habits ("fewest roads", "straight towards the fire"). The game logs every mission (`logs/game.log`), so the habits can later be learned from real players.

## 7. Configuration and data outside the code
The map, levels, scoring and AI settings are in `config/*.json`. **Why:** a non-programmer, such as a fire-service trainer, can change travel times or level difficulty without touching code.

## 8. Logging
`main.py` writes `logs/game.log`, with one line per mission: the fire, the player's route, its cost, the best cost, and the result. Road closures that the AI tests internally are logged at DEBUG level, so the log isn't flooded with the 80 candidates it tries every mission.

## 9. Chat interface (Telegram), WhatsApp-ready
`chat_game.py` turns the engine into text in and text out. The player replies with junction numbers, for example `3 7 9`. `telegram_bot.py` is a thin adapter that uses the Telegram Bot API through the Python standard library, so it adds no extra dependency. A WhatsApp adapter would reuse the same `chat_game.py`. We didn't build it today because the WhatsApp Business API needs a verified Meta business account and a public webhook server.

## 10. Plain language for players, technical view for judges
Players see words like "best route", "travel time" and "Fire Chief". The **i** button (or `J`) opens the technical view, which shows Dijkstra's sum, the traps and the AI's difficulty numbers. The timer pauses while it is open.
