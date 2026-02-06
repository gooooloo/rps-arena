"""
Rock-Paper-Scissors Battle Royale
剪刀✂️ > 布📃 > 石头🪨 > 剪刀✂️
Each type has 33 creatures. On collision, the loser converts to the winner's type.
"""

import gc
import pygame
import random
import math
import sys
from collections import deque

import numpy as np

# --- Config ---
HUD_HEIGHT = 40
ARENA_W, ARENA_H = 1600, 1200
CHART_H = 150
WIDTH, HEIGHT = ARENA_W, ARENA_H + HUD_HEIGHT + CHART_H
NUM_EACH = 33
N = NUM_EACH * 3
RADIUS = 12
COLLISION_DIST_SQ = (RADIUS * 2) ** 2
MIN_SPEED, MAX_SPEED = 60, 150
FPS = 60
FRAME_DT = 1.0 / FPS  # fixed physics timestep (16.67ms)
BG_COLOR = (15, 15, 25)
HUD_BG = (30, 30, 40)

# Integer-based kind system
KIND_ROCK, KIND_PAPER, KIND_SCISSORS = 0, 1, 2
BEATS_ARR = np.array([2, 0, 1], dtype=np.int8)  # beats[0]=2 → rock beats scissors
KIND_COLORS = [(180, 180, 190), (50, 200, 50), (255, 50, 50)]
KIND_DISPLAY = ["Rock", "Paper", "Scissors"]
KIND_LABELS = ["R", "P", "S"]
KIND_SHAPES = ["circle", "square", "diamond"]

# Pre-computed wall bounce limits
WALL_LOW = np.array([RADIUS, RADIUS], dtype=np.float64)
WALL_HIGH = np.array([ARENA_W - RADIUS, ARENA_H - RADIUS], dtype=np.float64)


def _smooth_downsample(data, max_points):
    """Downsample data to max_points using block averaging for smooth curves."""
    n = len(data)
    if n <= max_points:
        return data
    # Block-average: split into max_points equal blocks
    indices = np.linspace(0, n, max_points + 1, dtype=np.int32)
    out = np.empty(max_points, dtype=np.float64)
    for i in range(max_points):
        out[i] = data[indices[i]:indices[i + 1]].mean()
    return out


def _draw_chart_region(surf, rx, ry, rw, rh, title_surf, history, y_labels,
                       line_width=2, smooth=False):
    """Draw a population line chart in a specific region of the surface."""
    pad_x, pad_y = 34, 4
    chart_x = rx + pad_x
    chart_y = ry + pad_y + 14
    chart_w = rw - pad_x * 2
    chart_h = rh - pad_y * 2 - 14

    # Title
    surf.blit(title_surf, (rx + (rw - title_surf.get_width()) // 2, ry + 2))

    # Chart border
    pygame.draw.rect(surf, (60, 60, 80), (chart_x, chart_y, chart_w, chart_h), 1)

    # Y-axis labels + grid lines
    for frac, lbl in y_labels:
        y = chart_y + int(chart_h * frac)
        surf.blit(lbl, (chart_x - lbl.get_width() - 3, y - lbl.get_height() // 2))
        pygame.draw.line(surf, (50, 50, 65), (chart_x, y), (chart_x + chart_w, y), 1)

    # Draw lines
    n = len(history[0])
    if n < 2:
        return
    total = N
    # Smooth/downsample to chart pixel width when data exceeds it
    max_pts = chart_w if smooth else n
    for kind in range(3):
        data = np.asarray(history[kind], dtype=np.float64)
        if smooth and n > max_pts:
            data = _smooth_downsample(data, max_pts)
        pts = len(data)
        scale_x = chart_w / max(pts - 1, 1)
        xs = chart_x + (np.arange(pts) * scale_x).astype(np.int32)
        ys = chart_y + chart_h - (data * chart_h / total).astype(np.int32)
        points = np.column_stack((xs, ys)).tolist()
        pygame.draw.lines(surf, KIND_COLORS[kind], False, points, line_width)


def draw_charts(surf, recent_history, full_history, chart_statics):
    """Draw two charts: large recent + small full overview."""
    surf.fill((25, 25, 35))
    pygame.draw.line(surf, (80, 80, 100), (0, 0), (WIDTH, 0), 2)

    mini_w = 360
    gap = 16
    main_w = WIDTH - mini_w - gap

    # Large recent chart (left)
    _draw_chart_region(surf, 0, 0, main_w, CHART_H,
                       chart_statics["title_recent"], recent_history,
                       chart_statics["y_labels"], line_width=2)

    # Separator line between charts
    sep_x = main_w + gap // 2
    pygame.draw.line(surf, (60, 60, 80), (sep_x, 8), (sep_x, CHART_H - 8), 1)

    # Small overview chart (right) — smoothed when data grows large
    _draw_chart_region(surf, main_w + gap, 0, mini_w, CHART_H,
                       chart_statics["title_full"], full_history,
                       chart_statics["y_labels_mini"], line_width=1, smooth=True)


def main():
    pygame.init()
    # Only pump events we care about
    pygame.event.set_blocked(None)
    pygame.event.set_allowed([pygame.QUIT, pygame.KEYDOWN, pygame.MOUSEBUTTONDOWN])
    # SCALED + vsync=1: hardware-synced frame delivery — eliminates judder
    screen = pygame.display.set_mode((WIDTH, HEIGHT), pygame.DOUBLEBUF | pygame.SCALED, vsync=1)
    pygame.display.set_caption("✂️🪨📃 Rock Paper Scissors Battle")
    clock = pygame.time.Clock()

    # Disable automatic GC — #1 cause of periodic stutters in real-time Python
    gc.disable()

    label_font = pygame.font.SysFont("Arial,Helvetica", 16, bold=True)
    hud_font = pygame.font.SysFont("Arial,Helvetica", 22, bold=True)
    win_font = pygame.font.SysFont("Arial,Helvetica", 52, bold=True)
    chart_font = pygame.font.SysFont("Arial,Helvetica", 14)

    # Pre-render chart static elements (titles + Y-axis labels)
    mini_chart_font = pygame.font.SysFont("Arial,Helvetica", 12)
    chart_statics = {
        "title_recent": chart_font.render("Population (Recent)", True, (200, 200, 210)),
        "title_full": mini_chart_font.render("Overview (All)", True, (180, 180, 190)),
        "y_labels": [],
        "y_labels_mini": [],
    }
    for frac in (0, 0.5, 1.0):
        val = int(N * (1 - frac))
        lbl = chart_font.render(str(val), True, (120, 120, 140))
        chart_statics["y_labels"].append((frac, lbl))
        lbl_mini = mini_chart_font.render(str(val), True, (100, 100, 120))
        chart_statics["y_labels_mini"].append((frac, lbl_mini))

    # Pre-render sprite for each creature type (shape + outline + label)
    sprite_cache = []
    sprite_size = RADIUS * 2 + 4  # 2px padding for outline
    for kind in range(3):
        surf = pygame.Surface((sprite_size, sprite_size), pygame.SRCALPHA)
        center = sprite_size // 2
        color = KIND_COLORS[kind]
        shape = KIND_SHAPES[kind]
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
        text = label_font.render(KIND_LABELS[kind], True, (255, 255, 255))
        surf.blit(text, text.get_rect(center=(center, center)))
        sprite_cache.append(surf.convert_alpha())

    # Pre-allocate ALL per-frame buffers (zero allocation in hot path)
    diff_buf = np.empty((N, N, 2), dtype=np.float64)
    dist_sq_buf = np.empty((N, N), dtype=np.float64)
    coll_mask_buf = np.empty((N, N), dtype=bool)
    tril_idx = np.tril_indices(N)
    screen_pos_buf = np.empty((N, 2), dtype=np.int32)
    blit_seq = [None] * N
    # Wall bounce buffers (avoid fancy-indexing temporaries)
    vel_dt_buf = np.empty((N, 2), dtype=np.float64)
    abs_vel_buf = np.empty((N, 2), dtype=np.float64)
    mask_lo_buf = np.empty((N, 2), dtype=bool)
    mask_hi_buf = np.empty((N, 2), dtype=bool)

    def spawn_creatures():
        pos = np.empty((N, 2), dtype=np.float64)
        vel = np.empty((N, 2), dtype=np.float64)
        kinds = np.empty(N, dtype=np.int8)
        speed = (MIN_SPEED + MAX_SPEED) / 2
        for k in range(3):
            start = k * NUM_EACH
            end = start + NUM_EACH
            kinds[start:end] = k
            for idx in range(start, end):
                pos[idx, 0] = random.uniform(RADIUS, ARENA_W - RADIUS)
                pos[idx, 1] = random.uniform(RADIUS, ARENA_H - RADIUS)
                angle = random.uniform(0, 2 * math.pi)
                vel[idx, 0] = math.cos(angle) * speed
                vel[idx, 1] = math.sin(angle) * speed
        return pos, vel, kinds

    def reset_history():
        return [deque(maxlen=max_points) for _ in range(3)]

    def reset_full_history():
        return [[] for _ in range(3)]

    pos, vel, kinds = spawn_creatures()
    max_points = ARENA_W - 80
    history = reset_history()
    full_history = reset_full_history()
    chart_surface = pygame.Surface((WIDTH, CHART_H)).convert()
    chart_frame_counter = 0
    CHART_UPDATE_INTERVAL = 3

    # Restart button
    btn_text = hud_font.render("Restart", True, (255, 255, 255))
    btn_w, btn_h = btn_text.get_width() + 20, btn_text.get_height() + 8
    btn_rect = pygame.Rect(WIDTH - btn_w - 10, ARENA_H + (HUD_HEIGHT - btn_h) // 2, btn_w, btn_h)

    # HUD text cache
    prev_counts = None
    cached_hud_labels = [None, None, None]

    # FPS text cache
    fps_update_counter = 0
    cached_fps_text = hud_font.render("FPS: 0", True, (160, 160, 180))

    # Win screen cache
    cached_winner = None
    cached_win_surfaces = None

    start_ticks = pygame.time.get_ticks()
    frozen_elapsed = None  # set when a winner is declared
    cached_time_text = None
    cached_time_seconds = -1

    game_over = False
    running = True
    gc_counter = 0

    while running:
        raw_ms = clock.tick(0)  # don't sleep — vsync is the sole frame pacer
        dt = min(raw_ms / 1000.0, 0.05)

        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False
            elif event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE:
                running = False
            elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                if btn_rect.collidepoint(event.pos):
                    pos, vel, kinds = spawn_creatures()
                    history = reset_history()
                    full_history = reset_full_history()
                    chart_surface.fill((25, 25, 35))
                    chart_frame_counter = 0
                    prev_counts = None
                    cached_winner = None
                    cached_win_surfaces = None
                    start_ticks = pygame.time.get_ticks()
                    frozen_elapsed = None
                    cached_time_seconds = -1
                    game_over = False

        if not game_over:
            # --- Zero-allocation position update + wall bounce ---
            np.multiply(vel, dt, out=vel_dt_buf)
            np.add(pos, vel_dt_buf, out=pos)
            # Bounce: where pos < low → vel = |vel|; where pos > high → vel = -|vel|
            np.less(pos, WALL_LOW, out=mask_lo_buf)
            np.greater(pos, WALL_HIGH, out=mask_hi_buf)
            np.abs(vel, out=abs_vel_buf)
            np.copyto(vel, abs_vel_buf, where=mask_lo_buf)
            np.negative(abs_vel_buf, out=abs_vel_buf)
            np.copyto(vel, abs_vel_buf, where=mask_hi_buf)
            np.clip(pos, WALL_LOW, WALL_HIGH, out=pos)

            # --- Zero-allocation collision detection ---
            np.subtract(pos[:, np.newaxis, :], pos[np.newaxis, :, :], out=diff_buf)
            np.einsum('ijk,ijk->ij', diff_buf, diff_buf, out=dist_sq_buf)
            np.fill_diagonal(dist_sq_buf, np.inf)
            np.less(dist_sq_buf, COLLISION_DIST_SQ, out=coll_mask_buf)
            coll_mask_buf[tril_idx] = False
            i_arr, j_arr = np.where(coll_mask_buf)

            # --- Collision resolution ---
            two_r = RADIUS * 2
            for idx in range(len(i_arr)):
                i = int(i_arr[idx])
                j = int(j_arr[idx])
                dx = pos[i, 0] - pos[j, 0]
                dy = pos[i, 1] - pos[j, 1]
                dsq = dx * dx + dy * dy
                if dsq >= COLLISION_DIST_SQ:
                    continue
                ki = kinds[i]
                kj = kinds[j]
                if ki != kj:
                    if BEATS_ARR[ki] == kj:
                        kinds[j] = ki
                    elif BEATS_ARR[kj] == ki:
                        kinds[i] = kj
                dist = math.sqrt(dsq) if dsq > 0 else 0.01
                nx = dx / dist
                ny = dy / dist
                overlap = two_r - dist
                if overlap > 0:
                    half_ov = overlap * 0.5
                    pos[i, 0] += nx * half_ov
                    pos[i, 1] += ny * half_ov
                    pos[j, 0] -= nx * half_ov
                    pos[j, 1] -= ny * half_ov
                rel_v = (vel[i, 0] - vel[j, 0]) * nx + (vel[i, 1] - vel[j, 1]) * ny
                vel[i, 0] -= rel_v * nx
                vel[i, 1] -= rel_v * ny
                vel[j, 0] += rel_v * nx
                vel[j, 1] += rel_v * ny

        # --- Draw ---
        screen.fill(BG_COLOR)

        half_sprite = sprite_size // 2
        screen_pos_buf[:] = pos
        for idx in range(N):
            blit_seq[idx] = (sprite_cache[kinds[idx]],
                             (int(screen_pos_buf[idx, 0]) - half_sprite,
                              int(screen_pos_buf[idx, 1]) - half_sprite))
        screen.blits(blit_seq, doreturn=False)

        # Count each type
        counts_arr = np.bincount(kinds, minlength=3)

        # Record history and draw charts (throttled)
        chart_frame_counter += 1
        if chart_frame_counter >= CHART_UPDATE_INTERVAL:
            chart_frame_counter = 0
            for kind in range(3):
                val = int(counts_arr[kind])
                history[kind].append(val)
                full_history[kind].append(val)
            draw_charts(chart_surface, history, full_history, chart_statics)
        screen.blit(chart_surface, (0, ARENA_H + HUD_HEIGHT))

        # HUD
        pygame.draw.rect(screen, HUD_BG, (0, ARENA_H, WIDTH, HUD_HEIGHT))
        pygame.draw.line(screen, (80, 80, 100), (0, ARENA_H), (WIDTH, ARENA_H), 2)
        hud_x = 10
        hud_y = ARENA_H + 8
        counts_tuple = (int(counts_arr[0]), int(counts_arr[1]), int(counts_arr[2]))
        if counts_tuple != prev_counts:
            prev_counts = counts_tuple
            for kind in range(3):
                cached_hud_labels[kind] = hud_font.render(
                    f" {KIND_DISPLAY[kind]}: {counts_arr[kind]}", True, KIND_COLORS[kind])
        for kind in range(3):
            pygame.draw.circle(screen, KIND_COLORS[kind], (hud_x + 10, hud_y + 12), 8)
            label = cached_hud_labels[kind]
            screen.blit(label, (hud_x + 20, hud_y))
            hud_x += label.get_width() + 40

        # Restart button
        mouse_pos = pygame.mouse.get_pos()
        btn_hover = btn_rect.collidepoint(mouse_pos)
        btn_color = (80, 80, 100) if btn_hover else (55, 55, 70)
        pygame.draw.rect(screen, btn_color, btn_rect, border_radius=4)
        pygame.draw.rect(screen, (120, 120, 140), btn_rect, 1, border_radius=4)
        screen.blit(btn_text, (btn_rect.x + 10, btn_rect.y + 4))

        # Elapsed time display
        if frozen_elapsed is not None:
            elapsed_s = frozen_elapsed
        else:
            elapsed_s = (pygame.time.get_ticks() - start_ticks) / 1000.0
        display_seconds = int(elapsed_s)
        if display_seconds != cached_time_seconds:
            cached_time_seconds = display_seconds
            mins, secs = divmod(display_seconds, 60)
            cached_time_text = hud_font.render(
                f"{mins:02d}:{secs:02d}", True, (220, 200, 100))
        screen.blit(cached_time_text, (btn_rect.x - cached_time_text.get_width() - 20, hud_y))

        # FPS display
        fps_update_counter += 1
        if fps_update_counter >= 30:
            fps_update_counter = 0
            cached_fps_text = hud_font.render(
                f"FPS: {int(clock.get_fps())}", True, (160, 160, 180))
        screen.blit(cached_fps_text, (btn_rect.x - cached_fps_text.get_width() - cached_time_text.get_width() - 40, hud_y))

        # Check for winner
        alive_types = np.where(counts_arr > 0)[0]
        if len(alive_types) == 1:
            game_over = True
            if frozen_elapsed is None:
                frozen_elapsed = (pygame.time.get_ticks() - start_ticks) / 1000.0
            winner = int(alive_types[0])
            if cached_winner != winner:
                cached_winner = winner
                win_text = f"{KIND_DISPLAY[winner].upper()} WINS!"
                win_surface = win_font.render(win_text, True, KIND_COLORS[winner])
                rect = win_surface.get_rect(center=(ARENA_W // 2, ARENA_H // 2))
                backdrop = pygame.Surface((rect.width + 40, rect.height + 20), pygame.SRCALPHA)
                backdrop.fill((0, 0, 0, 180))
                cached_win_surfaces = (backdrop, (rect.x - 20, rect.y - 10),
                                       win_surface, rect)
            screen.blit(cached_win_surfaces[0], cached_win_surfaces[1])
            screen.blit(cached_win_surfaces[2], cached_win_surfaces[3])

        pygame.display.flip()  # vsync blocks here — hardware-perfect frame pacing

        # Manual GC every 2 seconds
        gc_counter += 1
        if gc_counter >= FPS * 2:
            gc_counter = 0
            gc.collect()

    gc.enable()
    pygame.quit()
    sys.exit()


if __name__ == "__main__":
    main()
