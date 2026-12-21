"""Pygame front end: screens, buttons, animation and plain-language text.

Presentation only. Rules live in game_state.py, the AI in challenger.py, Dijkstra in pathfinding.py.
Player-facing text uses everyday words; the technical view is in the judges' panel (J or the i button).
"""

import logging
import math
import random

import pygame

from src.challenger import AdaptiveChallenger
from src.game_state import LevelSession
from src.pathfinding import explain_route

logger = logging.getLogger(__name__)

W, H = 1280, 760
TOP = 64
MAP_RECT = pygame.Rect(16, TOP + 12, 830, H - TOP - 28)
PANEL = pygame.Rect(862, TOP + 12, W - 878, H - TOP - 28)
CLICK_RADIUS = 20

# palette
NAVY = (22, 30, 46)
NAVY_2 = (34, 45, 66)
NAVY_3 = (52, 66, 92)
CREAM = (240, 235, 224)
MAP_BG = (228, 222, 208)
ROAD_EDGE = (150, 142, 128)
ROAD_FILL = (252, 250, 245)
INK = (40, 44, 52)
INK_SOFT = (105, 108, 116)
WHITE = (250, 250, 250)
MUTED = (170, 178, 194)
ORANGE = (240, 120, 30)
AMBER = (250, 180, 40)
RED = (214, 52, 52)
GREEN = (46, 170, 96)
GREEN_DARK = (30, 120, 66)
STATION_RED = (190, 40, 40)

FONT_NAMES = "segoeui,arial,helvetica,dejavusans,liberationsans"


def wrap(text, font, width):
    lines = []
    for paragraph in text.split("\n"):
        line = ""
        for word in paragraph.split():
            trial = f"{line} {word}".strip()
            if font.size(trial)[0] <= width:
                line = trial
            else:
                lines.append(line)
                line = word
        lines.append(line)
    return lines


def lerp(a, b, t):
    return a + (b - a) * t


class Button:
    def __init__(self, rect, label, action, style="primary", enabled=True):
        self.rect, self.label, self.action, self.style, self.enabled = pygame.Rect(rect), label, action, style, enabled


class Game:
    def __init__(self, graph, levels, cfg, seed=None, unlock_all=False):
        pygame.init()
        pygame.display.set_caption("ResQ - Fire Rescue Bamenda")
        self.screen = pygame.display.set_mode((W, H))
        self.clock = pygame.time.Clock()
        self.font = {
            "title": pygame.font.SysFont(FONT_NAMES, 54, bold=True),
            "h1": pygame.font.SysFont(FONT_NAMES, 34, bold=True),
            "h2": pygame.font.SysFont(FONT_NAMES, 24, bold=True),
            "body": pygame.font.SysFont(FONT_NAMES, 19),
            "bold": pygame.font.SysFont(FONT_NAMES, 19, bold=True),
            "small": pygame.font.SysFont(FONT_NAMES, 15),
            "small_bold": pygame.font.SysFont(FONT_NAMES, 15, bold=True),
            "timer": pygame.font.SysFont(FONT_NAMES, 46, bold=True),
        }
        self.graph, self.levels, self.cfg = graph, levels, cfg
        self.seed = seed
        self.unlocked = max(levels) if unlock_all else 1
        self.level_id = 1
        self.state = "menu"
        self.show_help = False
        self.show_judges = False
        self.message = ""
        self.buttons = []
        self.t = 0.0
        self._fit_map()

    # ================= setup =================
    def _fit_map(self):
        xs = [n["x"] for n in self.graph.nodes.values()]
        ys = [n["y"] for n in self.graph.nodes.values()]
        pad = 62
        s = min((MAP_RECT.w - 2 * pad) / (max(xs) - min(xs)), (MAP_RECT.h - 2 * pad) / (max(ys) - min(ys)))
        ox = MAP_RECT.x + pad + (MAP_RECT.w - 2 * pad - s * (max(xs) - min(xs))) / 2
        oy = MAP_RECT.y + pad + (MAP_RECT.h - 2 * pad - s * (max(ys) - min(ys))) / 2
        self.pos = {nid: (ox + (n["x"] - min(xs)) * s, oy + (n["y"] - min(ys)) * s)
                    for nid, n in self.graph.nodes.items()}

    def start_level(self, level_id):
        if level_id > self.unlocked:
            self.message = f"Level {level_id} is locked. Win Level {level_id - 1} first."
            return
        self.level_id = level_id
        level = self.levels[level_id]
        seed = self.seed if self.seed is not None else random.randint(0, 9999)
        self.session = LevelSession(level, AdaptiveChallenger(self.graph, level, self.cfg, seed=seed), self.cfg["scoring"])
        self.message = ""
        self.show_judges = False
        logger.info("Level %s started (seed %s)", level_id, seed)
        self.next_round()

    def next_round(self):
        self.round = self.session.start_round()
        self.state = "briefing"
        self.state_t = 0.0

    def begin_driving_or_reveal(self):
        self.session.finish_round()
        self.state_t = 0.0
        self.state = "driving" if self.round.path[-1] == self.round.challenge.fire else "reveal"

    # ================= loop =================
    def run(self):
        while True:
            dt = self.clock.tick(60) / 1000
            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    pygame.quit()
                    return
                self.handle(event)
            self.update(dt)
            self.draw()
            pygame.display.flip()

    def update(self, dt):
        self.t += dt
        if self.state in ("briefing", "driving", "reveal"):
            self.state_t += dt
        if self.state == "playing" and not self.show_judges:
            self.round.tick(dt)
            if self.round.result:
                self.begin_driving_or_reveal()
        if self.state == "driving" and self.state_t >= self.drive_duration():
            self.state, self.state_t = "reveal", 0.0

    # ================= input =================
    def handle(self, e):
        if e.type == pygame.MOUSEBUTTONDOWN and e.button == 1:
            for b in self.buttons:
                if b.enabled and b.rect.collidepoint(e.pos):
                    b.action()
                    return
            if self.state == "playing" and not self.show_judges:
                node = self.node_at(e.pos)
                if node:
                    self.round.choose(node)
                    if self.round.result:
                        self.begin_driving_or_reveal()
            return
        if e.type != pygame.KEYDOWN:
            return
        k = e.key
        if k == pygame.K_j and self.state != "menu":
            self.show_judges = not self.show_judges
            return
        if self.state == "menu":
            if k in (pygame.K_1, pygame.K_2, pygame.K_3):
                self.select_level(int(e.unicode))
            elif k in (pygame.K_RETURN, pygame.K_SPACE):
                self.start_level(self.level_id)
            elif k == pygame.K_h:
                self.show_help = not self.show_help
        elif k == pygame.K_ESCAPE:
            self.go_menu()
        elif self.state == "briefing" and k in (pygame.K_RETURN, pygame.K_SPACE):
            self.start_playing()
        elif self.state == "playing" and k == pygame.K_BACKSPACE:
            self.round.undo()
        elif self.state == "driving" and k in (pygame.K_RETURN, pygame.K_SPACE):
            self.state, self.state_t = "reveal", 0.0
        elif self.state == "reveal" and k in (pygame.K_RETURN, pygame.K_SPACE):
            self.after_reveal()
        elif self.state == "level_end":
            if k == pygame.K_n and self.can_go_next():
                self.start_level(self.level_id + 1)
            elif k in (pygame.K_r, pygame.K_RETURN):
                self.start_level(self.level_id)

    # actions used by both keys and buttons
    def select_level(self, lid):
        self.level_id = lid
        self.message = "" if lid <= self.unlocked else f"Level {lid} is locked. Win Level {lid - 1} first."

    def start_playing(self):
        self.state = "playing"

    def go_menu(self):
        self.state, self.show_judges, self.show_help = "menu", False, False

    def reset_route(self):
        while len(self.round.path) > 1:
            self.round.undo()

    def after_reveal(self):
        if self.session.finished:
            if self.session.passed and self.level_id < max(self.levels):
                self.unlocked = max(self.unlocked, self.level_id + 1)
            self.state = "level_end"
            self.state_t = 0.0
        else:
            self.next_round()

    def can_go_next(self):
        return self.session.passed and self.level_id < max(self.levels)

    def node_at(self, mouse):
        for nid, p in self.pos.items():
            if math.dist(mouse, p) <= CLICK_RADIUS:
                return nid
        return None

    # ================= plain-language helpers =================
    def name(self, nid):
        return self.graph.label(nid)

    def difficulty_word(self, d):
        if d < 0.25:
            return "Easy"
        if d < 0.5:
            return "Medium"
        return "Tricky"

    def chief_tip(self):
        ch = self.round.challenge
        model = self.session.challenger.model
        tips = []
        d = self.difficulty_word(ch.difficulty)
        tips.append({"Easy": "A good one to warm up.",
                     "Medium": "Check the travel times before you go.",
                     "Tricky": "Careful: the road that looks shortest may not be the fastest."}[d])
        worst = max(model.mistakes, key=model.mistakes.get)
        if model.mistakes[worst]:
            tips.append({"fewest roads": "You've been picking routes with the fewest roads. Count the minutes, not the roads!",
                         "straight towards the fire": "You've been heading straight for the fire. Sometimes going around is faster!"}[worst])
        if ch.blocked:
            tips.append(f"{len(ch.blocked)} road{'s are' if len(ch.blocked) > 1 else ' is'} closed today.")
        return " ".join(tips)

    def result_comment(self):
        r, res, ch = self.round, self.round.result, self.round.challenge
        if res.won:
            return "Perfect route! You matched the best possible time."
        if r.path[-1] != ch.fire:
            return "Time's up! The truck never left. Next time, decide a little faster."
        for habit, route in ch.traps.items():
            if route.found and route.path == r.path:
                return {"fewest roads": "You picked the route with the fewest roads, but the traffic on it made you slower.",
                        "straight towards the fire": "You headed straight for the fire, but those roads are slow."}[habit]
        return "Close! Compare your route (orange) with the best one (green)."

    def stars(self, res):
        if not res.won:
            return 0
        share = res.seconds_left / self.levels[self.level_id]["time_limit"]
        return 1 + (share >= 1 / 3) + (share >= 2 / 3)

    def drive_duration(self):
        return min(3.0, 0.45 * (len(self.round.path) - 1) + 0.6)

    # ================= drawing primitives =================
    def text(self, s, pos, font="body", colour=WHITE, center=False, right=False):
        surf = self.font[font].render(str(s), True, colour)
        rect = surf.get_rect()
        if center:
            rect.center = pos
        elif right:
            rect.topright = pos
        else:
            rect.topleft = pos
        self.screen.blit(surf, rect)
        return rect

    def halo_text(self, s, pos, font="small_bold", colour=INK, halo=MAP_BG):
        surf = self.font[font].render(s, True, colour)
        back = self.font[font].render(s, True, halo)
        rect = surf.get_rect(center=pos)
        for dx, dy in ((-1, 0), (1, 0), (0, -1), (0, 1), (-1, -1), (1, 1), (1, -1), (-1, 1)):
            self.screen.blit(back, rect.move(dx, dy))
        self.screen.blit(surf, rect)

    def paragraph(self, s, x, y, width, font="body", colour=WHITE, max_lines=14):
        f = self.font[font]
        for line in wrap(s, f, width)[:max_lines]:
            self.text(line, (x, y), font, colour)
            y += f.get_linesize()
        return y

    def card(self, rect, colour=NAVY_2, radius=14, shadow=True):
        rect = pygame.Rect(rect)
        if shadow:
            sh = pygame.Surface((rect.w + 12, rect.h + 12), pygame.SRCALPHA)
            pygame.draw.rect(sh, (0, 0, 0, 70), (6, 8, rect.w, rect.h), border_radius=radius)
            self.screen.blit(sh, (rect.x - 6, rect.y - 6))
        pygame.draw.rect(self.screen, colour, rect, border_radius=radius)
        return rect

    def button(self, rect, label, action, style="primary", enabled=True, font="h2"):
        b = Button(rect, label, action, style, enabled)
        self.buttons.append(b)
        hover = b.rect.collidepoint(pygame.mouse.get_pos()) and enabled
        base = {"primary": ORANGE, "go": GREEN, "ghost": NAVY_3}[style]
        if not enabled:
            base = (70, 76, 90)
        if hover:
            base = tuple(min(255, c + 22) for c in base)
        self.card(b.rect.move(0, -2 if hover else 0), base, radius=12, shadow=enabled)
        self.text(label, b.rect.move(0, -2 if hover else 0).center, font,
                  WHITE if enabled else (150, 155, 165), center=True)
        return b

    def pill(self, text, center, bg, fg=WHITE, font="small_bold", pad=(8, 3)):
        surf = self.font[font].render(text, True, fg)
        rect = surf.get_rect(center=center).inflate(pad[0] * 2, pad[1] * 2)
        pygame.draw.rect(self.screen, bg, rect, border_radius=rect.h // 2)
        self.screen.blit(surf, surf.get_rect(center=rect.center))
        return rect

    def draw_flame(self, center, size, t):
        x, y = center
        flick = 1 + 0.08 * math.sin(t * 9) + 0.05 * math.sin(t * 13.7)
        glow = pygame.Surface((size * 4, size * 4), pygame.SRCALPHA)
        pygame.draw.circle(glow, (255, 120, 30, 70), (size * 2, size * 2), size * 1.8 * flick)
        self.screen.blit(glow, (x - size * 2, y - size * 2))
        h = size * 1.5 * flick
        outer = [(x - size * 0.8, y + size * 0.5), (x - size * 0.9, y - size * 0.1), (x - size * 0.45, y - h * 0.55),
                 (x - size * 0.2, y - h * 0.25), (x, y - h), (x + size * 0.3, y - h * 0.45),
                 (x + size * 0.55, y - h * 0.6), (x + size * 0.9, y - size * 0.05), (x + size * 0.8, y + size * 0.5),
                 (x, y + size * 0.8)]
        pygame.draw.polygon(self.screen, RED, outer)
        inner = [(x - size * 0.45, y + size * 0.45), (x - size * 0.5, y), (x, y - h * 0.6),
                 (x + size * 0.5, y), (x + size * 0.45, y + size * 0.45), (x, y + size * 0.65)]
        pygame.draw.polygon(self.screen, ORANGE, inner)
        core = [(x - size * 0.22, y + size * 0.4), (x, y - h * 0.15), (x + size * 0.22, y + size * 0.4), (x, y + size * 0.55)]
        pygame.draw.polygon(self.screen, AMBER, core)

    def draw_station(self, center, scale=1.0):
        x, y = center
        w, h = 34 * scale, 24 * scale
        body = pygame.Rect(0, 0, w, h)
        body.midtop = (x, y - h * 0.35)
        pygame.draw.polygon(self.screen, NAVY, [(body.left - 4 * scale, body.top), (x, body.top - 16 * scale),
                                                 (body.right + 4 * scale, body.top)])
        pygame.draw.rect(self.screen, STATION_RED, body, border_radius=3)
        door = pygame.Rect(0, 0, w * 0.45, h * 0.6)
        door.midbottom = body.midbottom
        pygame.draw.rect(self.screen, (250, 220, 200), door, border_radius=2)
        pygame.draw.line(self.screen, STATION_RED, (door.x, door.y + door.h / 2), (door.right, door.y + door.h / 2), 1)

    def draw_truck(self, center, angle=0.0, scale=1.0):
        x, y = center
        surf = pygame.Surface((60, 34), pygame.SRCALPHA)
        pygame.draw.rect(surf, STATION_RED, (4, 6, 38, 18), border_radius=3)
        pygame.draw.rect(surf, (225, 60, 50), (40, 10, 16, 14), border_radius=3)
        pygame.draw.rect(surf, (180, 220, 250), (46, 12, 8, 6), border_radius=1)
        pygame.draw.line(surf, (230, 230, 230), (8, 9), (38, 9), 2)
        for wx in (14, 46):
            pygame.draw.circle(surf, NAVY, (wx, 25), 5)
            pygame.draw.circle(surf, (200, 200, 200), (wx, 25), 2)
        if int(self.t * 6) % 2:
            pygame.draw.circle(surf, (80, 160, 255), (44, 7), 3)
        surf = pygame.transform.rotozoom(surf, -math.degrees(angle), scale)
        self.screen.blit(surf, surf.get_rect(center=(x, y)))

    def draw_check(self, center, size, colour):
        x, y = center
        pygame.draw.lines(self.screen, colour, False,
                          [(x - size * 0.5, y), (x - size * 0.1, y + size * 0.4), (x + size * 0.55, y - size * 0.45)], 5)

    def draw_cross(self, center, size, colour):
        x, y = center
        s = size * 0.45
        pygame.draw.line(self.screen, colour, (x - s, y - s), (x + s, y + s), 5)
        pygame.draw.line(self.screen, colour, (x - s, y + s), (x + s, y - s), 5)

    def draw_star(self, center, r, filled):
        x, y = center
        pts = []
        for i in range(10):
            a = -math.pi / 2 + i * math.pi / 5
            rad = r if i % 2 == 0 else r * 0.45
            pts.append((x + rad * math.cos(a), y + rad * math.sin(a)))
        if filled:
            pygame.draw.polygon(self.screen, AMBER, pts)
        pygame.draw.polygon(self.screen, AMBER if filled else NAVY_3, pts, 0 if filled else 2)

    def draw_lock(self, center, colour):
        x, y = center
        pygame.draw.arc(self.screen, colour, (x - 7, y - 14, 14, 16), 0, math.pi, 3)
        pygame.draw.rect(self.screen, colour, (x - 10, y - 6, 20, 15), border_radius=3)

    # ================= screens =================
    def draw(self):
        self.buttons = []
        self.screen.fill(NAVY)
        if self.state == "menu":
            self.draw_menu()
            return
        self.draw_topbar()
        self.draw_map()
        self.draw_panel()
        if self.state == "briefing":
            self.draw_briefing()
        if self.state == "level_end":
            self.draw_level_end()
        if self.show_judges:
            self.draw_judges()

    # ---------- menu ----------
    def draw_skyline(self, rect):
        r = pygame.Rect(rect)
        pygame.draw.rect(self.screen, (40, 52, 76), r, border_radius=18)
        self.screen.set_clip(r)
        # hills of Bamenda
        pygame.draw.ellipse(self.screen, (50, 72, 70), (r.x - 60, r.bottom - 120, 420, 220))
        pygame.draw.ellipse(self.screen, (44, 64, 62), (r.x + 260, r.bottom - 150, 520, 260))
        rnd = random.Random(7)
        x = r.x + 20
        while x < r.right - 40:
            bw, bh = rnd.randint(34, 70), rnd.randint(40, 120)
            col = rnd.choice([(70, 84, 110), (82, 96, 124), (62, 76, 102)])
            pygame.draw.rect(self.screen, col, (x, r.bottom - 40 - bh, bw, bh), border_radius=3)
            for wy in range(r.bottom - 30 - bh, r.bottom - 50, 16):
                for wx in range(x + 6, x + bw - 8, 14):
                    if rnd.random() < 0.5:
                        pygame.draw.rect(self.screen, (250, 210, 120), (wx, wy, 6, 7))
            x += bw + rnd.randint(4, 14)
        pygame.draw.rect(self.screen, (60, 64, 72), (r.x, r.bottom - 40, r.w, 40),
                         border_bottom_left_radius=18, border_bottom_right_radius=18)
        for dx in range(r.x + 10, r.right, 50):
            pygame.draw.rect(self.screen, (220, 210, 150), (dx, r.bottom - 22, 26, 4))
        self.draw_flame((r.x + r.w * 0.72, r.bottom - 150), 26, self.t)
        tx = r.x + ((self.t * 140) % (r.w + 120)) - 60
        self.draw_truck((tx, r.bottom - 30), 0, 1.3)
        self.screen.set_clip(None)

    def draw_menu(self):
        c = W // 2
        self.text("ResQ", (c, 46), "title", ORANGE, center=True)
        self.text("Fire Rescue  |  Bamenda", (c, 98), "h1", WHITE, center=True)
        self.draw_skyline((150, 130, W - 300, 220))
        intro = ("Every second counts. Fires are breaking out across Bamenda. Choose the fastest road "
                 "from the fire station to the fire, and beat the clock!")
        y = 372
        for line in wrap(intro, self.font["body"], 820):
            self.text(line, (c, y), "body", CREAM, center=True)
            y += 26

        # level cards
        cw, ch, gap = 300, 128, 24
        x0 = c - (3 * cw + 2 * gap) // 2
        for i, (lid, lvl) in enumerate(self.levels.items()):
            rect = pygame.Rect(x0 + i * (cw + gap), 440, cw, ch)
            locked = lid > self.unlocked
            sel = lid == self.level_id
            self.card(rect, NAVY_2 if not sel else NAVY_3)
            if sel:
                pygame.draw.rect(self.screen, ORANGE, rect, 3, border_radius=14)
            self.buttons.append(Button(rect, "", lambda l=lid: self.select_level(l)))
            self.text(f"Level {lid}", (rect.x + 18, rect.y + 14), "small_bold", ORANGE if not locked else MUTED)
            self.text(lvl["name"], (rect.x + 18, rect.y + 34), "h2", WHITE if not locked else MUTED)
            closed = lvl["blockages"]
            details = f"{lvl['time_limit']} s per route   |   " + ("no closed roads" if not closed else
                                                                     f"{closed} closed road{'s' if closed > 1 else ''}")
            self.text(details, (rect.x + 18, rect.y + 70), "small", CREAM if not locked else MUTED)
            self.text(f"Win {lvl['rounds_to_pass']} of {lvl['rounds']} missions", (rect.x + 18, rect.y + 92),
                      "small", CREAM if not locked else MUTED)
            if locked:
                self.draw_lock((rect.right - 30, rect.y + 32), MUTED)
                self.text("Locked", (rect.right - 18, rect.y + 48), "small", MUTED, right=True)

        self.button((c - 170, 600, 220, 58), "Start Mission", lambda: self.start_level(self.level_id),
                    enabled=self.level_id <= self.unlocked)
        self.button((c + 70, 600, 160, 58), "How to Play", lambda: setattr(self, "show_help", not self.show_help),
                    style="ghost")
        if self.message:
            self.text(self.message, (c, 680), "bold", AMBER, center=True)
        else:
            self.text("Keyboard: 1 / 2 / 3 choose level, Enter start, H how to play", (c, 680), "small", MUTED, center=True)
        self.text("Map and travel times are a simplified model of Bamenda, not live traffic data.",
                  (c, 728), "small", (120, 128, 145), center=True)
        if self.show_help:
            self.draw_help()

    def draw_help(self):
        overlay = pygame.Surface((W, H), pygame.SRCALPHA)
        overlay.fill((0, 0, 0, 150))
        self.screen.blit(overlay, (0, 0))
        r = self.card((W // 2 - 340, 120, 680, 470), CREAM)
        self.text("How to Play", (r.centerx, r.y + 40), "h1", INK, center=True)
        steps = [
            ("1", "A fire is reported somewhere in Bamenda."),
            ("2", "Start at the fire station. Click the next junction (green circles) to drive there."),
            ("3", "Numbers on the roads are travel minutes, including traffic. Red roads are closed."),
            ("4", "Reach the fire before the clock runs out."),
            ("5", "You win the mission if your route is as fast as the best possible route."),
            ("6", "The Fire Chief watches your choices and sets harder traps as you improve."),
        ]
        y = r.y + 90
        for num, s in steps:
            pygame.draw.circle(self.screen, ORANGE, (r.x + 48, y + 12), 15)
            self.text(num, (r.x + 48, y + 12), "bold", WHITE, center=True)
            y = self.paragraph(s, r.x + 78, y, r.w - 120, "body", INK) + 14
        self.text("Made a wrong turn? Click back along your route, or press Backspace.",
                  (r.centerx, r.bottom - 92), "small", INK_SOFT, center=True)
        self.button((r.centerx - 90, r.bottom - 66, 180, 48), "Got it!", lambda: setattr(self, "show_help", False))

    # ---------- top bar ----------
    def draw_topbar(self):
        pygame.draw.rect(self.screen, NAVY_2, (0, 0, W, TOP))
        self.text("ResQ", (18, 8), "h2", ORANGE)
        self.text("Fire Rescue Bamenda", (18, 36), "small_bold", CREAM)
        lvl = self.levels[self.level_id]
        self.text(f"Level {self.level_id}: {lvl['name']}", (190, 20), "h2", WHITE)
        # mission dots
        x = 520
        self.text("Missions", (x, 22), "small_bold", MUTED)
        for i in range(lvl["rounds"]):
            cx = x + 92 + i * 30
            if i < len(self.session.results):
                ok = self.session.results[i].won
                pygame.draw.circle(self.screen, GREEN if ok else RED, (cx, 32), 11)
                (self.draw_check if ok else self.draw_cross)((cx, 32), 12, WHITE)
            else:
                current = i == len(self.session.results)
                pygame.draw.circle(self.screen, NAVY_3, (cx, 32), 11, 0 if current else 2)
        self.text(f"Score {self.session.score}", (930, 18), "h2", AMBER)
        info = self.button((W - 60, 12, 42, 40), "i", lambda: setattr(self, "show_judges", not self.show_judges),
                           style="ghost", font="h2")
        if info.rect.collidepoint(pygame.mouse.get_pos()):
            self.text("Technical view (J)", (W - 70, 22), "small", MUTED, right=True)

    # ---------- map ----------
    def draw_map(self):
        pygame.draw.rect(self.screen, MAP_BG, MAP_RECT, border_radius=16)
        r = self.round
        g = r.graph
        # roads: outline, then fill
        for a, b, w, blocked in g.roads():
            pygame.draw.line(self.screen, ROAD_EDGE, self.pos[a], self.pos[b], 12)
        for a, b, w, blocked in g.roads():
            pygame.draw.line(self.screen, (240, 200, 200) if blocked else ROAD_FILL, self.pos[a], self.pos[b], 8)

        reveal = self.state in ("reveal", "level_end")
        if reveal:
            self.draw_route(r.challenge.optimal.path, GREEN, 14)
        if len(r.path) > 1 and self.state != "briefing":
            self.draw_route(r.path, ORANGE, 7)

        # travel-time badges and closures
        for a, b, w, blocked in g.roads():
            mid = ((self.pos[a][0] + self.pos[b][0]) / 2, (self.pos[a][1] + self.pos[b][1]) / 2)
            if blocked:
                self.pill("CLOSED", mid, RED)
            else:
                self.pill(f"{w}", mid, NAVY, WHITE, "small_bold", (7, 2))

        options = set(r.next_options()) if self.state == "playing" else set()
        hover = self.node_at(pygame.mouse.get_pos()) if self.state == "playing" and not self.show_judges else None
        pulse = 0.5 + 0.5 * math.sin(self.t * 5)
        for nid, (x, y) in self.pos.items():
            if nid == g.station:
                continue
            if nid in options:
                rad = 17 + 3 * pulse + (3 if nid == hover else 0)
                pygame.draw.circle(self.screen, GREEN, (x, y), rad, 4)
            on_route = nid in r.path and self.state != "briefing"
            pygame.draw.circle(self.screen, ORANGE if on_route else WHITE, (x, y), 8)
            pygame.draw.circle(self.screen, INK, (x, y), 8, 2)
        for nid, (x, y) in self.pos.items():
            if nid != g.station:
                self.halo_text(g.label(nid), (x, y + 24))

        sx, sy = self.pos[g.station]
        self.draw_station((sx, sy))
        self.halo_text("FIRE STATION", (sx, sy + 26), "small_bold", STATION_RED)
        fx, fy = self.pos[r.challenge.fire]
        self.draw_flame((fx, fy - 6), 15, self.t)
        self.pill("FIRE!", (fx, fy - 40), RED)

        if self.state == "driving":
            self.draw_driving_truck()
        elif self.state in ("reveal", "level_end") and r.path[-1] == r.challenge.fire:
            self.draw_truck((fx + 22, fy + 8), 0, 0.9)
        elif self.state == "playing":
            ex, ey = self.pos[r.path[-1]]
            self.draw_truck((ex, ey - 22) if r.path[-1] != g.station else (sx + 30, sy - 18), 0, 0.9)

        if hover in options:
            self.draw_hover_tip(hover)

        # legend
        lx, ly = MAP_RECT.x + 14, MAP_RECT.bottom - 34
        items = [(ORANGE, "Your route"), (GREEN, "Best route" if reveal else "Where you can go next"), (RED, "Closed road")]
        for colour, label in items:
            pygame.draw.rect(self.screen, colour, (lx, ly + 6, 22, 8), border_radius=4)
            rect = self.text(label, (lx + 30, ly), "small_bold", INK)
            lx = rect.right + 22

    def draw_route(self, path, colour, width):
        pts = [self.pos[n] for n in path]
        pygame.draw.lines(self.screen, colour, False, pts, width)
        for p in pts:
            pygame.draw.circle(self.screen, colour, p, width // 2)

    def draw_hover_tip(self, node):
        r = self.round
        add = r.graph.road_weight(r.path[-1], node)
        total = r.cost_so_far() + add
        mx, my = pygame.mouse.get_pos()
        label = f"Drive to {self.name(node)}: +{add} min  (total {total} min)"
        surf = self.font["bold"].render(label, True, WHITE)
        rect = surf.get_rect(topleft=(mx + 16, my + 14)).inflate(18, 10)
        rect.clamp_ip(MAP_RECT)
        self.card(rect, NAVY, radius=8)
        self.screen.blit(surf, surf.get_rect(center=rect.center))

    def draw_driving_truck(self):
        path = self.round.path
        g = self.round.graph
        weights = [g.road_weight(a, b) for a, b in zip(path, path[1:])]
        total = sum(weights)
        progress = min(1.0, self.state_t / self.drive_duration()) * total
        for (a, b), w in zip(zip(path, path[1:]), weights):
            if progress <= w:
                t = progress / w
                (x1, y1), (x2, y2) = self.pos[a], self.pos[b]
                angle = math.atan2(y2 - y1, x2 - x1)
                if abs(angle) > math.pi / 2:
                    angle = angle - math.pi if angle > 0 else angle + math.pi
                self.draw_truck((lerp(x1, x2, t), lerp(y1, y2, t) - 10), angle, 1.0)
                return
            progress -= w
        x, y = self.pos[path[-1]]
        self.draw_truck((x, y - 10), 0, 1.0)

    # ---------- side panel ----------
    def draw_panel(self):
        x, w = PANEL.x, PANEL.w
        if self.state in ("briefing", "playing"):
            self.draw_play_panel(x, w)
        elif self.state == "driving":
            card = self.card((x, PANEL.y, w, 150))
            self.text("ON THE WAY!", (x + 20, card.y + 20), "h1", AMBER)
            self.text(f"Your route: {self.round.cost_so_far()} min", (x + 20, card.y + 72), "h2", WHITE)
            self.text("Press Space to skip", (x + 20, card.y + 110), "small", MUTED)
        elif self.state in ("reveal", "level_end"):
            self.draw_result_panel(x, w)

    def draw_play_panel(self, x, w):
        r = self.round
        limit = self.levels[self.level_id]["time_limit"]
        share = r.time_left / limit
        colour = GREEN if share > 0.4 else (AMBER if share > 0.2 else RED)
        card = self.card((x, PANEL.y, w, 116))
        self.text("TIME LEFT", (x + 20, card.y + 14), "small_bold", MUTED)
        self.text(f"{math.ceil(r.time_left)} s", (x + 20, card.y + 32), "timer", colour)
        bar = pygame.Rect(x + 20, card.y + 90, w - 40, 12)
        pygame.draw.rect(self.screen, NAVY_3, bar, border_radius=6)
        pygame.draw.rect(self.screen, colour, (bar.x, bar.y, max(6, bar.w * share), bar.h), border_radius=6)
        if self.state == "briefing":
            self.text("starts when you are ready", (x + 140, card.y + 50), "small", MUTED)

        card = self.card((x, card.bottom + 14, w, 150))
        self.text("MISSION", (x + 20, card.y + 14), "small_bold", MUTED)
        self.text(f"Fire at {self.name(r.challenge.fire)}", (x + 20, card.y + 34), "h2", ORANGE)
        self.text("Your route so far", (x + 20, card.y + 76), "small_bold", MUTED)
        self.text(f"{r.cost_so_far()} min", (x + 20, card.y + 96), "h1", WHITE)
        self.text(f"{len(r.path) - 1} road{'s' if len(r.path) != 2 else ''}", (x + w - 20, card.y + 108), "body",
                  MUTED, right=True)

        card = self.card((x, card.bottom + 14, w, 190))
        pygame.draw.circle(self.screen, ORANGE, (x + 34, card.y + 32), 18)
        self.text("FC", (x + 34, card.y + 32), "small_bold", WHITE, center=True)
        self.text("Fire Chief says", (x + 62, card.y + 20), "h2", WHITE)
        self.text(f"Difficulty: {self.difficulty_word(r.challenge.difficulty)}", (x + w - 20, card.y + 24),
                  "small_bold", AMBER, right=True)
        self.paragraph(self.chief_tip(), x + 20, card.y + 62, w - 40, "body", CREAM, max_lines=5)

        if self.state == "playing":
            y = card.bottom + 16
            bw = (w - 12) // 2
            self.button((x, y, bw, 50), "Undo", self.round.undo, style="ghost", enabled=len(r.path) > 1)
            self.button((x + bw + 12, y, bw, 50), "Start over", self.reset_route, style="ghost",
                        enabled=len(r.path) > 1)
            self.paragraph("Click a green circle to drive there. Hover to see the travel time.",
                           x, y + 64, w, "small", MUTED)

    def draw_result_panel(self, x, w):
        r, res = self.round, self.round.result
        won = res.won
        card = self.card((x, PANEL.y, w, 150), GREEN_DARK if won else (120, 34, 34))
        icon = (x + 44, card.y + 44)
        pygame.draw.circle(self.screen, WHITE, icon, 26)
        (self.draw_check if won else self.draw_cross)(icon, 30, GREEN_DARK if won else RED)
        self.text("SUCCESS!" if won else "TOO SLOW" if r.path[-1] == r.challenge.fire else "TIME'S UP",
                  (x + 84, card.y + 26), "h1", WHITE)
        for i in range(3):
            self.draw_star((x + 100 + i * 40, card.y + 104), 15, i < self.stars(res))
        if won:
            rise = min(1.0, self.state_t / 1.2)
            alpha_y = card.y + 100 - 30 * rise
            self.text(f"+{res.points}", (x + w - 22, alpha_y), "h1", AMBER, right=True)

        card = self.card((x, card.bottom + 14, w, 150))
        reached = r.path[-1] == r.challenge.fire
        self.text("Your route", (x + 20, card.y + 18), "body", MUTED)
        self.text(f"{res.player_cost} min" if reached else "did not arrive", (x + w - 20, card.y + 14), "h2",
                  ORANGE, right=True)
        self.text("Best route", (x + 20, card.y + 58), "body", MUTED)
        self.text(f"{res.optimal_cost} min", (x + w - 20, card.y + 54), "h2", GREEN, right=True)
        pygame.draw.line(self.screen, NAVY_3, (x + 20, card.y + 96), (x + w - 20, card.y + 96), 2)
        if won:
            verdict, col = "You arrived right on time!", GREEN
        elif reached:
            late = res.player_cost - res.optimal_cost
            verdict, col = f"You arrived {late} minute{'s' if late != 1 else ''} late", RED
        else:
            verdict, col = "The truck never reached the fire", RED
        self.text(verdict, (x + 20, card.y + 110), "h2", col)

        card = self.card((x, card.bottom + 14, w, 150))
        pygame.draw.circle(self.screen, ORANGE, (x + 34, card.y + 32), 18)
        self.text("FC", (x + 34, card.y + 32), "small_bold", WHITE, center=True)
        self.text("Fire Chief says", (x + 62, card.y + 20), "h2", WHITE)
        self.paragraph(self.result_comment(), x + 20, card.y + 62, w - 40, "body", CREAM, max_lines=4)

        if self.state == "reveal":
            label = "See results" if self.session.finished else "Next Mission"
            self.button((x, card.bottom + 18, w, 58), label, self.after_reveal, style="go")
            self.text("or press Space", (x + w // 2, card.bottom + 92), "small", MUTED, center=True)

    # ---------- overlays ----------
    def draw_briefing(self):
        overlay = pygame.Surface(MAP_RECT.size, pygame.SRCALPHA)
        overlay.fill((10, 14, 24, 120))
        self.screen.blit(overlay, MAP_RECT.topleft)
        slide = min(1.0, self.state_t / 0.35)
        rect = pygame.Rect(0, 0, 560, 300)
        rect.center = (MAP_RECT.centerx, lerp(MAP_RECT.y - 160, MAP_RECT.centery, 1 - (1 - slide) ** 3))
        self.card(rect, CREAM, radius=18)
        band = pygame.Rect(rect.x, rect.y, rect.w, 66)
        pygame.draw.rect(self.screen, RED, band, border_top_left_radius=18, border_top_right_radius=18)
        blink = WHITE if int(self.t * 3) % 2 else AMBER
        self.text("NEW EMERGENCY!", band.center, "h1", blink, center=True)
        ch = self.round.challenge
        self.text(f"Fire reported at {self.name(ch.fire)}!", (rect.centerx, rect.y + 100), "h2", INK, center=True)
        y = rect.y + 136
        if ch.blocked:
            for a, b in ch.blocked:
                self.text(f"Road closed: {self.name(a)} - {self.name(b)}", (rect.centerx, y), "bold", RED, center=True)
                y += 26
        else:
            self.text("All roads are open.", (rect.centerx, y), "bold", GREEN_DARK, center=True)
            y += 26
        limit = self.levels[self.level_id]["time_limit"]
        self.text(f"You have {limit} seconds to plan the route.", (rect.centerx, y + 4), "body", INK_SOFT, center=True)
        self.button((rect.centerx - 120, rect.bottom - 74, 240, 56), "Dispatch!", self.start_playing)

    def draw_level_end(self):
        overlay = pygame.Surface((W, H), pygame.SRCALPHA)
        overlay.fill((8, 12, 20, 200))
        self.screen.blit(overlay, (0, 0))
        s = self.session
        lvl = self.levels[self.level_id]
        passed = s.passed
        rect = pygame.Rect(0, 0, 640, 500)
        rect.center = (W // 2, H // 2 + 10)
        self.card(rect, CREAM, radius=20)
        band = pygame.Rect(rect.x, rect.y, rect.w, 80)
        pygame.draw.rect(self.screen, GREEN_DARK if passed else RED, band,
                         border_top_left_radius=20, border_top_right_radius=20)
        title = "LEVEL COMPLETE!" if passed else "MISSION FAILED"
        self.text(title, band.center, "h1", WHITE, center=True)

        missed = len(s.results) - s.wins
        stars = sum(self.stars(r) for r in s.results)
        y = rect.y + 108
        stats = [("Fires reached in the best time", f"{s.wins} of {lvl['rounds']}"),
                 ("Missions missed", str(missed)),
                 ("Stars earned", f"{stars} of {3 * lvl['rounds']}"),
                 ("Final score", str(s.score))]
        for label, value in stats:
            self.text(label, (rect.x + 50, y), "body", INK_SOFT)
            self.text(value, (rect.right - 50, y - 4), "h2", INK, right=True)
            y += 40

        model = s.challenger.model
        worst = max(model.mistakes, key=model.mistakes.get)
        if passed and self.level_id < max(self.levels):
            msg = f"Great driving! Level {self.level_id + 1} is now unlocked."
        elif passed:
            msg = "You beat every level. Bamenda is safer with you at the wheel!"
        else:
            msg = f"So close! Win {lvl['rounds_to_pass']} missions to unlock the next level."
        if model.mistakes[worst]:
            habit = {"fewest roads": "taking the route with the fewest roads",
                     "straight towards the fire": "heading straight for the fire"}[worst]
            msg += f" Watch out for {habit}: traffic makes it slow."
        self.paragraph(msg, rect.x + 50, y + 8, rect.w - 100, "bold", GREEN_DARK if passed else RED, max_lines=3)

        by = rect.bottom - 84
        if self.can_go_next():
            self.button((rect.x + 40, by, 180, 56), "Next Level", lambda: self.start_level(self.level_id + 1), style="go")
            self.button((rect.x + 236, by, 180, 56), "Play Again", lambda: self.start_level(self.level_id))
        else:
            self.button((rect.x + 40, by, 376, 56), "Play Again", lambda: self.start_level(self.level_id))
        self.button((rect.right - 200, by, 160, 56), "Menu", self.go_menu, style="ghost")

    def draw_judges(self):
        overlay = pygame.Surface((W, H), pygame.SRCALPHA)
        overlay.fill((8, 12, 20, 215))
        self.screen.blit(overlay, (0, 0))
        r = self.round
        ch = r.challenge
        model = self.session.challenger.model
        rect = pygame.Rect(90, 50, W - 180, H - 100)
        self.card(rect, NAVY_2, radius=18)
        self.text("Technical view (for judges)", (rect.x + 30, rect.y + 22), "h1", WHITE)
        self.text("Game timer is paused while this is open.", (rect.x + 30, rect.y + 66), "small", MUTED)
        col_w = (rect.w - 90) // 2
        lx, rx, y0 = rect.x + 30, rect.x + 60 + col_w, rect.y + 104

        y = y0
        self.text("Pathfinding: Dijkstra's algorithm", (lx, y), "h2", GREEN)
        y = self.paragraph("Our own implementation (src/pathfinding.py) using a priority queue. Road weights are "
                           "travel minutes; closed roads are skipped. It finds the best route the player is "
                           "compared against.", lx, y + 34, col_w, "small", CREAM)
        y = self.paragraph(explain_route(r.graph, ch.optimal), lx, y + 8, col_w, "small_bold", WHITE)
        y += 16
        self.text("Human habit models (src/heuristics.py)", (lx, y), "h2", AMBER)
        y += 34
        for habit, route in ch.traps.items():
            cost = "dead end" if not route.found else f"{route.cost} min"
            trap = "TRAP" if route.cost > ch.optimal.cost else "same as best"
            y = self.paragraph(f"'{habit}': {cost}  ({trap})", lx, y, col_w, "small", CREAM)
        y += 6
        self.paragraph("A trap is a mission where a habit gives a slower route than Dijkstra.", lx, y, col_w,
                       "small", MUTED)

        y = y0
        self.text("AI challenger (src/challenger.py)", (rx, y), "h2", ORANGE)
        y = self.paragraph("Adaptive agent. Each mission it samples "
                           f"{self.cfg['challenger']['candidates_per_round']} fire locations and road closures, "
                           "runs Dijkstra and the habit models on each, predicts difficulty, and picks the "
                           "candidate closest to this player's target difficulty.", rx, y + 34, col_w, "small", CREAM)
        y += 10
        rows = [("Chosen fire", self.name(ch.fire)),
                ("Closed roads", ", ".join(f"{self.name(a)}-{self.name(b)}" for a, b in ch.blocked) or "none"),
                ("Predicted difficulty", f"{ch.difficulty:.2f}"),
                ("Player's target difficulty", f"{model.target:.2f}"),
                ("Player record", f"{model.wins} won, {model.losses} lost"),
                ("Mistakes by habit", ", ".join(f"{k}: {v}" for k, v in model.mistakes.items()))]
        for label, value in rows:
            self.text(label, (rx, y), "small_bold", MUTED)
            y = self.paragraph(value, rx + 210, y, col_w - 210, "small", WHITE) + 4
        y += 10
        self.paragraph("Adapts: target +"
                       f"{self.cfg['challenger']['difficulty_step']} after a win, -"
                       f"{self.cfg['challenger']['difficulty_step']} after a loss; habits the player falls for get "
                       "more weight. Baseline: random fire and closures (see evaluate.py, docs/evaluation.md).",
                       rx, y, col_w, "small", CREAM)
        self.button((rect.centerx - 90, rect.bottom - 74, 180, 50), "Close (J)",
                    lambda: setattr(self, "show_judges", False), style="ghost")
