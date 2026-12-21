"""Draw a mission map as a PNG (for chat apps). Uses pygame surfaces only, no window."""

import io

import pygame

W, H = 1000, 720
BG = (228, 222, 208)
EDGE = (150, 142, 128)
FILL = (252, 250, 245)
INK = (40, 44, 52)
NAVY = (22, 30, 46)
RED = (214, 52, 52)
ORANGE = (240, 120, 30)
GREEN = (46, 170, 96)
STATION = (190, 40, 40)


def _fit(graph):
    xs = [n["x"] for n in graph.nodes.values()]
    ys = [n["y"] for n in graph.nodes.values()]
    pad = 70
    s = min((W - 2 * pad) / (max(xs) - min(xs)), (H - 2 * pad - 40) / (max(ys) - min(ys)))
    return {nid: (pad + (n["x"] - min(xs)) * s, pad + 30 + (n["y"] - min(ys)) * s) for nid, n in graph.nodes.items()}


def render_round_png(round_, numbers, show_best=False):
    pygame.font.init()
    f = pygame.font.SysFont("segoeui,arial,dejavusans", 17, bold=True)
    big = pygame.font.SysFont("segoeui,arial,dejavusans", 26, bold=True)
    surf = pygame.Surface((W, H))
    surf.fill(BG)
    g = round_.graph
    ch = round_.challenge
    pos = _fit(g)

    def label(text, center, colour, bg=None, font=f):
        t = font.render(text, True, colour)
        r = t.get_rect(center=center)
        if bg:
            pygame.draw.rect(surf, bg, r.inflate(10, 4), border_radius=10)
        surf.blit(t, r)

    for a, b, w, blocked in g.roads():
        pygame.draw.line(surf, EDGE, pos[a], pos[b], 12)
    for a, b, w, blocked in g.roads():
        pygame.draw.line(surf, (240, 200, 200) if blocked else FILL, pos[a], pos[b], 8)
    if show_best:
        pygame.draw.lines(surf, GREEN, False, [pos[n] for n in ch.optimal.path], 14)
        if len(round_.path) > 1:
            pygame.draw.lines(surf, ORANGE, False, [pos[n] for n in round_.path], 6)
    for a, b, w, blocked in g.roads():
        mid = ((pos[a][0] + pos[b][0]) / 2, (pos[a][1] + pos[b][1]) / 2)
        label("CLOSED" if blocked else f"{w} min", mid, (255, 255, 255), RED if blocked else NAVY)
    for nid, (x, y) in pos.items():
        num = numbers[nid]
        if nid == g.station:
            pygame.draw.rect(surf, STATION, (x - 18, y - 14, 36, 28), border_radius=4)
            label("0", (x, y), (255, 255, 255))
            label("FIRE STATION", (x, y + 28), STATION)
            continue
        colour = RED if nid == ch.fire else (255, 255, 255)
        pygame.draw.circle(surf, colour, (x, y), 17)
        pygame.draw.circle(surf, INK, (x, y), 17, 2)
        label(str(num), (x, y), (255, 255, 255) if nid == ch.fire else INK)
        label(g.label(nid) + ("  FIRE!" if nid == ch.fire else ""), (x, y + 28), RED if nid == ch.fire else INK)
    title = "ResQ - Best route (green) vs yours (orange)" if show_best else "ResQ - Reply with junction numbers"
    label(title, (W // 2, 26), INK, font=big)
    buf = io.BytesIO()
    pygame.image.save(surf, buf, "map.png")
    return buf.getvalue()
