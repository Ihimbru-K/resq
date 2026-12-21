# ResQ

**Fire trucks in Bamenda (North West Region, Cameroon) lose precious minutes when drivers take the route that *looks* shortest through busy central roads; ResQ trains players to find the truly fastest route to a fire.**

Team **Py Pioneers**: Ihimbru Kanyimi, Djotio Souffo Jason Steven. AI Game Jam 2026/27, ENSPY Yaoundé. Scenario: our own version, fire response (D).

---

## Setup and controls

**Install** (Python 3.10+):

```bash
python -m venv .venv
.venv\Scripts\activate            # Windows   (macOS/Linux: source .venv/bin/activate)
pip install -r requirements.txt
```

**Start:**

```bash
python main.py                    # normal play: Level 1 first, each level unlocks the next
python main.py --seed 10          # same missions every time (live demo)
python main.py --unlock-all       # open all levels (demo/testing only)
python -m pytest -q               # run the tests
python evaluate.py                # AI vs baseline evaluation -> docs/evaluation.md
```

**Keys and mouse:**

| Action | Mouse | Keyboard |
|---|---|---|
| Choose level / start | level card, **Start Mission** | `1` `2` `3`, `Enter` |
| Start the clock | **Dispatch!** | `Enter` / `Space` |
| Drive to a junction | click a **green circle** (hover shows the travel time) | – |
| Go back | **Undo** / **Start over**, or click back along your route | `Backspace` |
| Next mission / level | **Next Mission**, **Next Level**, **Play Again** | `Space`, `N`, `R` |
| Technical view for judges (pauses the timer) | **i** button | `J` |
| Menu | **Menu** | `Esc` |

**Play on Telegram (S5):** the same game in a chat. The bot sends a map with numbered junctions; you reply with your route, e.g. `2 6`.

```bash
# 1. In Telegram, message @BotFather -> /newbot -> copy the token
$env:TELEGRAM_BOT_TOKEN="123456:ABC..."     # Windows PowerShell (macOS/Linux: export TELEGRAM_BOT_TOKEN=...)
python telegram_bot.py                      # then open your bot and send /start
```

Bot commands: `/mission`, `/level 2`, `/score`, `/help`. Each chat has its own progress, level lock and adaptive AI.

**Rules:** each level has 5 missions. You win a mission if your route is as fast as the best possible route and you finish before the clock runs out (30 s, 20 s or 15 s). Win 3 missions to unlock the next level. Faster answers earn more points and 1–3 stars.

## Architecture

![Architecture](docs/architecture.png)

**One mission:** (1) the AI challenger designs the mission, (2) the player builds a route, (3) the route engine compares it with Dijkstra's best route, (4) the result goes back to the AI, which adapts the next mission. A detailed module map is in [docs/architecture_detailed.png](docs/architecture_detailed.png).

**One line per module:**

- `main.py`: starts the game, loads the configuration, sets up logging.
- `src/graph.py`: road network (junctions, roads in minutes, closing and reopening roads).
- `src/pathfinding.py`: Dijkstra's algorithm, our own implementation, plus a plain-language route explanation.
- `src/heuristics.py`: two models of how people pick routes by eye ("fewest roads", "straight towards the fire").
- `src/challenger.py`: the AI challenger, plus the random baseline.
- `src/game_state.py`: game rules with no graphics (route building, timer, win/loss, score, level unlock).
- `src/game_ui.py`: pygame screens and input. Draws the state and contains no rules.
- `config/*.json`: Bamenda map, levels, scoring and AI settings, kept separate from the code.
- `src/chat_game.py`: the game as text in / text out (any chat app), using the same rules and AI.
- `src/map_render.py`: draws a mission map as a PNG for chat apps.
- `telegram_bot.py`: Telegram adapter (Telegram Bot API, Python standard library only).
- `evaluate.py`: AI vs baseline evaluation.
- `tests/`: pytest suite (37 tests). `logs/game.log` and `logs/telegram.log` record every mission.

Presentation: [docs/ResQ_presentation.pptx](docs/ResQ_presentation.pptx). Backup demo video: [docs/demo.mp4](docs/demo.mp4).

Design decisions (why we built it this way): [docs/design_notes.md](docs/design_notes.md). Requirement-by-requirement evidence: [docs/assessment_checklist.md](docs/assessment_checklist.md).

## AI component

**Technique:** an adaptive agent that does search with a forward model and keeps a simple player model.

**Input and output:**

- **Input:** the road network, the level rules (time limit, number of closed roads) and the player's history (wins, losses, and which wrong routes they took).
- **Output:** the next mission, meaning a fire location and the roads to close.

**How it works:**

1. Sample 80 candidate missions.
2. For each one, run Dijkstra to find the true best route.
3. Run the two habit models to predict whether a player choosing by eye would be fooled, and by how many minutes.
4. Score each candidate's difficulty from its traps and route length.
5. Pick the candidate closest to the player's target difficulty.

**How it adapts:**

- The target difficulty goes up after a win and down after a loss.
- A habit the player falls for gets more weight, so the AI keeps training the player on that habit.

**Interface:**

- `next_challenge()` returns a `Challenge` (fire, closed roads, best route, trap routes, difficulty).
- `record_result(challenge, player_route, won)` feeds the outcome back.

**Why this choice:** Dijkstra alone only grades the player. The AI decides what to practise next, which changes the gameplay and turns the game into a training tool. It is also explainable: the game can show exactly which trap was set and why.

## Evaluation

- **Baseline:** `RandomChallenger`, which picks a random fire location and random closures.
- **How we measured:** simulated players find the best route with probability 30%, 60% or 90%, and otherwise follow one habit. They played 60 seeded sessions of 10 missions on the Level 2 settings (`python evaluate.py`).
- **Metrics:**
  - **Trap rate:** the share of missions where a by-eye habit gives a slower route than the best one.
  - **Player win rate.**

| Player | Random: traps | AI: traps | Random: player wins | AI: player wins |
|---|---|---|---|---|
| Weak (30%) | 64% | 75% | 57% | 58% |
| Average (60%) | 64% | 82% | 80% | 70% |
| Strong (90%) | 64% | 90% | 96% | 93% |

**Result:** random missions ignore the player. The AI adapts to the player, setting more traps as the player gets stronger (75% → 90%), so good players keep being challenged.

**Honest observation:** the win-rate gap between weak and strong players only narrows slightly (39 → 35 points). The AI is better at challenging strong players than at helping weak ones.

## Team and roles



- **Ihimbru Kanyimi:** architecture, AI challenger, game screens.
- **Djotio Souffo Jason Steven:** Network and Dijkstra, baseline and evaluation, tests, map data and level design, README.
- **Both:** game design, presentation.

## Reuse

| What | How we used it | Licence |
|---|---|---|
| Python 3 | Language | PSF License |
| pygame 2.6 | Window, drawing, input | LGPL-2.1 |
| pytest | Automated tests | MIT |
| Telegram Bot API | Chat interface (`telegram_bot.py`) | Telegram API Terms of Service |
| GitHub Actions | Runs the tests and evaluation on every push (`.github/workflows/tests.yml`) | GitHub Terms |
| Claude (Anthropic) | AI coding assistant: code generation, tests, diagrams, README draft. The team reviewed all code and can explain every part. | AI tool |
| ChatGPT (OpenAI) | AI assistant: drafting the UI/UX brief | AI tool |

No external images, sprites, models or datasets are used. All graphics are drawn in code. Place names are real Bamenda locations; roads and travel times are our own estimates.

## Limits, risks, next steps, extensions to other systems

**Limits and risks:**

- **Map data is illustrative.** The roads and travel times (including traffic) are estimates, not surveyed or live data. A wrong map would train the wrong habits, so it must be validated before real training use.
- **Simulated players.** The evaluation used models of players, not real people.
- **Only two habit models,** and the difficulty weights were tuned by hand.
- **Static traffic.** Travel times don't change during a mission.

**Next steps:**

- Test with real players (firefighter trainees, drivers) and compare their mistakes with our habit models.
- Learn habits from `logs/game.log` instead of hand-written models.
- Add time-of-day traffic (market days, school hours).

**Extensions to other systems:**

- Real travel times recorded with the Bamenda fire service.
- **Built today:** a Telegram bot (`telegram_bot.py`).
- **WhatsApp:** `src/chat_game.py` is ready for it, so only a small adapter is needed. It needs a WhatsApp Business account (Meta Cloud API) and a public webhook server, which we couldn't set up on the day.
- **Multiplayer (future):** a league where trainee drivers get the same missions and compete on a leaderboard, through the bot or a game server.
- The same engine could work for ambulances or flood-rescue boats, by swapping in a different map.
