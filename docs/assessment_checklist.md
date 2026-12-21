# Assessment checklist: ResQ (Py Pioneers)

Each requirement from the challenge brief, with where the evidence is.

## Requirements

| Req | What the brief asks | Status | Evidence |
|---|---|---|---|
| **M1** | Playable loop with start, input, goal, win/lose/score, shown live, explainable | ✅ | `python main.py`: start screen → emergency card → clickable route → mission result → level end. Live score, stars, win 3 of 5 missions to unlock the next level. |
| **S1** | Clean code, tests for core logic, levels/rising difficulty | ✅ | Rules separate from graphics; 37 pytest tests (Dijkstra, rules, AI, levels, chat, Telegram); 3 levels with less time and more closed roads, plus difficulty that adapts within a level. |
| **M2** | AI that changes gameplay (not fixed if-else, not graphics) | ✅ | `src/challenger.py`: an adaptive agent that searches 80 candidate missions, predicts difficulty with Dijkstra and the habit models, and picks the fire and closed roads for this player. |
| **M3** | Compare AI with a baseline; a number or clear observation | ✅ | `evaluate.py` → `docs/evaluation.md`: AI vs random. Trap rate 75/82/90% vs 64% for weak/average/strong players. |
| **S2** | Show *why* the AI decided / second technique / adapts to player | ✅ | Fire Chief messages name the player's habit; the technical view (J) shows difficulty, target and trap routes. Adapts after every mission. |
| **M4** | Simple architecture diagram | ✅ | `docs/architecture.png` (high level, 4-step loop); `docs/architecture_detailed.png` (modules). |
| **M5** | README: setup, AI, evaluation, roles, reuse with licences and AI tools, regional problem | ✅ | `README.md`, following the template's sections. |
| **S3** | Config/data separate from code, logging, design notes | ✅ | `config/*.json`; `logs/game.log`, `logs/telegram.log`; `docs/design_notes.md`. |
| **S4** | Automation tools for code generation, testing, deployment | ✅ | Claude for code generation (declared); pytest; GitHub Actions (`.github/workflows/tests.yml`) runs the tests and evaluation on every push. |
| **S5** | Interfaces to other systems (e.g. Telegram, multiplayer) | ✅ | `telegram_bot.py` + `src/chat_game.py`; per-chat progress and AI. WhatsApp-ready core. Multiplayer is listed as future work. |

## Jury criteria: what to show

| Criterion (weight) | Our evidence | Who shows it |
|---|---|---|
| Problem-solving (15%) | A real habit problem (the obvious route vs the fastest one), solved, with the AI integrated into the game loop | Both |
| Methodical approach (20%) | Milestones (graph → Dijkstra → rules → AI → UI → bot); 37 tests; evaluation script; CI; design notes record the decisions we changed (traffic weights, win rule) | Jason |
| Originality (10%) | The AI *designs missions to train you*, built around real Bamenda place names | Ihimbru |
| Creativity (10%) | Emergency card, truck animation, Fire Chief coach, stars, technical view for judges | Ihimbru |
| Reflection & impact (20%) | Honest limits (estimated map, simulated players, the win-rate gap only narrows slightly); real-world next steps (fire-service timings, trainee testing) | Both |
| Teamwork & roles (15%) | README roles; each person presents their part and can explain the other's | Both |
| Reuse (10%) | pygame, pytest, Telegram API, AI assistants, all with licences; nothing built from scratch that didn't need to be (Dijkstra excepted, on purpose) | Jason |

## Before 15:00

- [ ] Both laptops: `python -m pytest -q` → 37 passed
- [ ] `python main.py --seed 10 --unlock-all` works on the presenting laptop
- [ ] Backup: `docs/demo.mp4` (or your own screen recording)
- [ ] Telegram: bot token set, `/start` tested on a phone (optional; needs internet)
- [ ] Pushed to GitHub, or a zip ready
- [ ] Each person can explain: Dijkstra, the AI challenger, the evaluation table
