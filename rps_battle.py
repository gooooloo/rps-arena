"""
Rock-Paper-Scissors Battle Royale
剪刀✂️ > 布📃 > 石头🪨 > 剪刀✂️
Each type has 25 creatures. On collision, the loser converts to the winner's type.
"""

import pygame
import random
import math
import sys
from collections import deque

# --- Config ---
HUD_HEIGHT = 40
ARENA_W, ARENA_H = 900, 700
CHART_H = 150
WIDTH, HEIGHT = ARENA_W, ARENA_H + HUD_HEIGHT + CHART_H
NUM_EACH = 25
RADIUS = 12
MIN_SPEED, MAX_SPEED = 60, 150
FPS = 60
BG_COLOR = (15, 15, 25)
HUD_BG = (30, 30, 40)

ROCK = "rock"
PAPER = "paper"
SCISSORS = "scissors"

# Winner beats loser: loser converts to winner's type
BEATS = {SCISSORS: PAPER, PAPER: ROCK, ROCK: SCISSORS}

COLORS = {ROCK: (180, 180, 190), PAPER: (50, 200, 50), SCISSORS: (255, 50, 50)}
LABELS = {ROCK: "R", PAPER: "P", SCISSORS: "S"}
DISPLAY_NAMES = {ROCK: "Rock", PAPER: "Paper", SCISSORS: "Scissors"}

# Each type spawns clustered around a corner (triangle layout)
SPAWN_CENTERS = {
    ROCK:     (ARENA_W // 2, ARENA_H - 80),  # bottom center
    PAPER:    (80, 80),                        # top-left
    SCISSORS: (ARENA_W - 80, 80),              # top-right
}
SPAWN_SPREAD = 30  # how far apart within cluster

# Distinct shapes: rock=circle, paper=square, scissors=diamond
SHAPES = {ROCK: "circle", PAPER: "square", SCISSORS: "diamond"}


class Creature:
    __slots__ = ("x", "y", "vx", "vy", "kind")

    def __init__(self, kind: str, vx: float, vy: float):
        self.kind = kind
        cx, cy = SPAWN_CENTERS[kind]
        self.x = cx + random.uniform(-SPAWN_SPREAD, SPAWN_SPREAD)
        self.y = cy + random.uniform(-SPAWN_SPREAD, SPAWN_SPREAD)
        self.x = max(RADIUS, min(ARENA_W - RADIUS, self.x))
        self.y = max(RADIUS, min(ARENA_H - RADIUS, self.y))
        self.vx = vx
        self.vy = vy

    def update(self, dt: float):
        self.x += self.vx * dt
        self.y += self.vy * dt

        # Bounce off walls
        if self.x < RADIUS:
            self.x = RADIUS
            self.vx = abs(self.vx)
        elif self.x > ARENA_W - RADIUS:
            self.x = ARENA_W - RADIUS
            self.vx = -abs(self.vx)

        if self.y < RADIUS:
            self.y = RADIUS
            self.vy = abs(self.vy)
        elif self.y > ARENA_H - RADIUS:
            self.y = ARENA_H - RADIUS
            self.vy = -abs(self.vy)


def check_collision(a: Creature, b: Creature) -> bool:
    dx = a.x - b.x
    dy = a.y - b.y
    return dx * dx + dy * dy < (RADIUS * 2) ** 2


def resolve_collision(a: Creature, b: Creature):
    """Elastic-ish bounce + RPS conversion."""
    if a.kind == b.kind:
        # Same type: just bounce
        dx = a.x - b.x
        dy = a.y - b.y
        dist = math.sqrt(dx * dx + dy * dy) or 0.01
        nx, ny = dx / dist, dy / dist

        # Separate overlapping
        overlap = RADIUS * 2 - dist
        if overlap > 0:
            a.x += nx * overlap * 0.5
            a.y += ny * overlap * 0.5
            b.x -= nx * overlap * 0.5
            b.y -= ny * overlap * 0.5

        # Swap velocity components along collision normal
        rel_v = (a.vx - b.vx) * nx + (a.vy - b.vy) * ny
        a.vx -= rel_v * nx
        a.vy -= rel_v * ny
        b.vx += rel_v * nx
        b.vy += rel_v * ny
        return

    # RPS logic: winner converts loser
    if BEATS[a.kind] == b.kind:
        # a wins, b converts
        b.kind = a.kind
    elif BEATS[b.kind] == a.kind:
        # b wins, a converts
        a.kind = b.kind

    # Bounce apart
    dx = a.x - b.x
    dy = a.y - b.y
    dist = math.sqrt(dx * dx + dy * dy) or 0.01
    nx, ny = dx / dist, dy / dist
    overlap = RADIUS * 2 - dist
    if overlap > 0:
        a.x += nx * overlap * 0.5
        a.y += ny * overlap * 0.5
        b.x -= nx * overlap * 0.5
        b.y -= ny * overlap * 0.5
    rel_v = (a.vx - b.vx) * nx + (a.vy - b.vy) * ny
    a.vx -= rel_v * nx
    a.vy -= rel_v * ny
    b.vx += rel_v * nx
    b.vy += rel_v * ny


def build_grid(creatures, cell_size):
    """Spatial hash grid for O(n) collision detection."""
    grid = {}
    for c in creatures:
        cx, cy = int(c.x // cell_size), int(c.y // cell_size)
        grid.setdefault((cx, cy), []).append(c)
    return grid


def draw_chart(surf, history, chart_font):
    """Draw a population history line chart onto an off-screen surface."""
    pad_x, pad_y = 40, 10
    chart_x = pad_x
    chart_y = pad_y + 16  # room for title
    chart_w = WIDTH - pad_x * 2
    chart_h = CHART_H - pad_y * 2 - 16

    # Background
    surf.fill((25, 25, 35))
    # Separator line at top
    pygame.draw.line(surf, (80, 80, 100), (0, 0), (WIDTH, 0), 2)

    # Title
    title = chart_font.render("Population", True, (200, 200, 210))
    surf.blit(title, ((WIDTH - title.get_width()) // 2, 2))

    # Chart border
    pygame.draw.rect(surf, (60, 60, 80), (chart_x, chart_y, chart_w, chart_h), 1)

    # Y-axis labels
    total = NUM_EACH * 3
    for frac in (0, 0.5, 1.0):
        val = int(total * (1 - frac))
        y = chart_y + int(chart_h * frac)
        lbl = chart_font.render(str(val), True, (120, 120, 140))
        surf.blit(lbl, (chart_x - lbl.get_width() - 4, y - lbl.get_height() // 2))
        pygame.draw.line(surf, (50, 50, 65), (chart_x, y), (chart_x + chart_w, y), 1)

    # Draw lines for each type
    n = len(history[ROCK])
    if n < 2:
        return

    for kind in (ROCK, PAPER, SCISSORS):
        data = history[kind]
        points = []
        for i, val in enumerate(data):
            px = chart_x + int(i * chart_w / max(n - 1, 1))
            py = chart_y + chart_h - int(val * chart_h / total)
            points.append((px, py))
        if len(points) >= 2:
            pygame.draw.lines(surf, COLORS[kind], False, points, 2)


def main():
    pygame.init()
    screen = pygame.display.set_mode((WIDTH, HEIGHT))
    pygame.display.set_caption("✂️🪨📃 Rock Paper Scissors Battle")
    clock = pygame.time.Clock()

    label_font = pygame.font.SysFont("Arial,Helvetica", 16, bold=True)
    hud_font = pygame.font.SysFont("Arial,Helvetica", 22, bold=True)
    win_font = pygame.font.SysFont("Arial,Helvetica", 52, bold=True)
    chart_font = pygame.font.SysFont("Arial,Helvetica", 14)

    # Pre-render sprite for each creature type (shape + outline + label)
    sprite_cache = {}
    sprite_size = RADIUS * 2 + 4  # 2px padding for outline
    for kind in (ROCK, PAPER, SCISSORS):
        surf = pygame.Surface((sprite_size, sprite_size), pygame.SRCALPHA)
        center = sprite_size // 2
        color = COLORS[kind]
        shape = SHAPES[kind]
        r = RADIUS
        if shape == "circle":
            pygame.draw.circle(surf, color, (center, center), r)
            pygame.draw.circle(surf, (255, 255, 255), (center, center), r, 2)
        elif shape == "square":
            rect = pygame.Rect(center - r, center - r, r * 2, r * 2)
            pygame.draw.rect(surf, color, rect)
            pygame.draw.rect(surf, (255, 255, 255), rect, 2)
        elif shape == "diamond":
            pts = [(center, center - r), (center + r, center),
                   (center, center + r), (center - r, center)]
            pygame.draw.polygon(surf, color, pts)
            pygame.draw.polygon(surf, (255, 255, 255), pts, 2)
        text = label_font.render(LABELS[kind], True, (255, 255, 255))
        surf.blit(text, text.get_rect(center=(center, center)))
        sprite_cache[kind] = surf

    def spawn_creatures():
        creatures = []
        speed = (MIN_SPEED + MAX_SPEED) / 2
        for kind in (ROCK, PAPER, SCISSORS):
            angle = random.uniform(0, 2 * math.pi)
            vx = math.cos(angle) * speed
            vy = math.sin(angle) * speed
            for _ in range(NUM_EACH):
                creatures.append(Creature(kind, vx, vy))
        return creatures

    def reset_history():
        return {ROCK: deque(maxlen=max_points), PAPER: deque(maxlen=max_points),
                SCISSORS: deque(maxlen=max_points)}

    creatures = spawn_creatures()
    cell_size = RADIUS * 4
    max_points = ARENA_W - 80  # matches chart_w
    history = reset_history()
    chart_surface = pygame.Surface((WIDTH, CHART_H))
    chart_frame_counter = 0
    CHART_UPDATE_INTERVAL = 3

    # Restart button
    btn_text = hud_font.render("Restart", True, (255, 255, 255))
    btn_w, btn_h = btn_text.get_width() + 20, btn_text.get_height() + 8
    btn_rect = pygame.Rect(WIDTH - btn_w - 120, ARENA_H + (HUD_HEIGHT - btn_h) // 2, btn_w, btn_h)

    running = True

    while running:
        dt = clock.tick(FPS) / 1000.0
        dt = min(dt, 0.05)  # clamp to avoid physics explosions

        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False
            elif event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE:
                running = False
            elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                if btn_rect.collidepoint(event.pos):
                    creatures = spawn_creatures()
                    history = reset_history()
                    chart_surface.fill((25, 25, 35))
                    chart_frame_counter = 0

        # Update positions
        for c in creatures:
            c.update(dt)

        # Collision detection via spatial hashing
        grid = build_grid(creatures, cell_size)
        checked = set()
        for (gx, gy), cell in grid.items():
            # Check this cell and neighbors
            neighbors = []
            for dx in (-1, 0, 1):
                for dy in (-1, 0, 1):
                    neighbors.extend(grid.get((gx + dx, gy + dy), []))
            for i, a in enumerate(cell):
                for b in neighbors:
                    if a is b:
                        continue
                    pair = (id(a), id(b)) if id(a) < id(b) else (id(b), id(a))
                    if pair in checked:
                        continue
                    checked.add(pair)
                    if check_collision(a, b):
                        resolve_collision(a, b)

        # --- Draw ---
        screen.fill(BG_COLOR)

        half_sprite = sprite_size // 2
        for c in creatures:
            screen.blit(sprite_cache[c.kind],
                         (int(c.x) - half_sprite, int(c.y) - half_sprite))

        # Count each type
        counts = {ROCK: 0, PAPER: 0, SCISSORS: 0}
        for c in creatures:
            counts[c.kind] += 1

        # Record history and draw chart (throttled)
        chart_frame_counter += 1
        if chart_frame_counter >= CHART_UPDATE_INTERVAL:
            chart_frame_counter = 0
            for kind in (ROCK, PAPER, SCISSORS):
                history[kind].append(counts[kind])
            draw_chart(chart_surface, history, chart_font)
        screen.blit(chart_surface, (0, ARENA_H + HUD_HEIGHT))

        # HUD in dedicated area below arena
        pygame.draw.rect(screen, HUD_BG, (0, ARENA_H, WIDTH, HUD_HEIGHT))
        pygame.draw.line(screen, (80, 80, 100), (0, ARENA_H), (WIDTH, ARENA_H), 2)
        hud_x = 10
        hud_y = ARENA_H + 8
        for kind in (ROCK, PAPER, SCISSORS):
            pygame.draw.circle(screen, COLORS[kind], (hud_x + 10, hud_y + 12), 8)
            label = hud_font.render(f" {DISPLAY_NAMES[kind]}: {counts[kind]}", True, COLORS[kind])
            screen.blit(label, (hud_x + 20, hud_y))
            hud_x += label.get_width() + 40

        # Restart button
        mouse_pos = pygame.mouse.get_pos()
        btn_hover = btn_rect.collidepoint(mouse_pos)
        btn_color = (80, 80, 100) if btn_hover else (55, 55, 70)
        pygame.draw.rect(screen, btn_color, btn_rect, border_radius=4)
        pygame.draw.rect(screen, (120, 120, 140), btn_rect, 1, border_radius=4)
        screen.blit(btn_text, (btn_rect.x + 10, btn_rect.y + 4))

        # FPS display
        fps_text = hud_font.render(f"FPS: {int(clock.get_fps())}", True, (160, 160, 180))
        screen.blit(fps_text, (WIDTH - fps_text.get_width() - 10, hud_y))

        # Check for winner
        alive_types = [k for k, v in counts.items() if v > 0]
        if len(alive_types) == 1:
            winner = alive_types[0]
            win_text = f"{DISPLAY_NAMES[winner].upper()} WINS!"
            win_surface = win_font.render(win_text, True, COLORS[winner])
            rect = win_surface.get_rect(center=(ARENA_W // 2, ARENA_H // 2))
            backdrop = pygame.Surface((rect.width + 40, rect.height + 20), pygame.SRCALPHA)
            backdrop.fill((0, 0, 0, 180))
            screen.blit(backdrop, (rect.x - 20, rect.y - 10))
            screen.blit(win_surface, rect)

        pygame.display.flip()

    pygame.quit()
    sys.exit()


if __name__ == "__main__":
    main()
