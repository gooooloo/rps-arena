"""
Rock-Paper-Scissors Battle Royale
剪刀✂️ > 布📃 > 石头🪨 > 剪刀✂️
Each type has a configurable number of creatures. On collision, the loser converts to the winner's type.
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
DEFAULT_EACH = 33
DEFAULT_RADIUS = 12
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
                       total, line_width=2, smooth=False):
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


def draw_charts(surf, recent_history, full_history, chart_statics, total):
    """Draw two charts: large recent + small full overview."""
    surf.fill((25, 25, 35))
    pygame.draw.line(surf, (80, 80, 100), (0, 0), (WIDTH, 0), 2)

    mini_w = 360
    gap = 16
    main_w = WIDTH - mini_w - gap

    # Large recent chart (left)
    _draw_chart_region(surf, 0, 0, main_w, CHART_H,
                       chart_statics["title_recent"], recent_history,
                       chart_statics["y_labels"], total, line_width=2)

    # Separator line between charts
    sep_x = main_w + gap // 2
    pygame.draw.line(surf, (60, 60, 80), (sep_x, 8), (sep_x, CHART_H - 8), 1)

    # Small overview chart (right) — smoothed when data grows large
    _draw_chart_region(surf, main_w + gap, 0, mini_w, CHART_H,
                       chart_statics["title_full"], full_history,
                       chart_statics["y_labels_mini"], total, line_width=1, smooth=True)


def build_sprite(kind, radius, label_font):
    """Build a single sprite surface for a creature type at given radius."""
    sprite_size = radius * 2 + 4
    surf = pygame.Surface((sprite_size, sprite_size), pygame.SRCALPHA)
    center = sprite_size // 2
    color = KIND_COLORS[kind]
    shape = KIND_SHAPES[kind]
    if shape == "circle":
        pygame.draw.circle(surf, color, (center, center), radius)
        pygame.draw.circle(surf, (255, 255, 255), (center, center), radius, 2)
    elif shape == "square":
        rect = pygame.Rect(center - radius, center - radius, radius * 2, radius * 2)
        pygame.draw.rect(surf, color, rect)
        pygame.draw.rect(surf, (255, 255, 255), rect, 2)
    elif shape == "diamond":
        pts = [(center, center - radius), (center + radius, center),
               (center, center + radius), (center - radius, center)]
        pygame.draw.polygon(surf, color, pts)
        pygame.draw.polygon(surf, (255, 255, 255), pts, 2)
    text = label_font.render(KIND_LABELS[kind], True, (255, 255, 255))
    surf.blit(text, text.get_rect(center=(center, center)))
    return surf.convert_alpha()


def spawn_creatures(n_total, counts_per_type, radii):
    """Create position, velocity, and kind arrays for all creatures."""
    pos = np.empty((n_total, 2), dtype=np.float64)
    vel = np.empty((n_total, 2), dtype=np.float64)
    kinds = np.empty(n_total, dtype=np.int8)
    speed = (MIN_SPEED + MAX_SPEED) / 2
    offset = 0
    for k in range(3):
        r = radii[k]
        count = counts_per_type[k]
        kinds[offset:offset + count] = k
        for idx in range(offset, offset + count):
            pos[idx, 0] = random.uniform(r, ARENA_W - r)
            pos[idx, 1] = random.uniform(r, ARENA_H - r)
            angle = random.uniform(0, 2 * math.pi)
            vel[idx, 0] = math.cos(angle) * speed
            vel[idx, 1] = math.sin(angle) * speed
        offset += count
    return pos, vel, kinds


def config_screen(screen, clock, label_font, hud_font):
    """Show pre-game config screen. Returns ((counts), (sizes)) or None to quit."""
    counts = [DEFAULT_EACH, DEFAULT_EACH, DEFAULT_EACH]
    sizes = [DEFAULT_RADIUS, DEFAULT_RADIUS, DEFAULT_RADIUS]
    MIN_COUNT, MAX_COUNT, COUNT_STEP = 5, 80, 5
    MIN_SIZE, MAX_SIZE, SIZE_STEP = 6, 24, 2

    title_font = pygame.font.SysFont("Arial,Helvetica", 48, bold=True)
    cfg_label_font = pygame.font.SysFont("Arial,Helvetica", 32, bold=True)
    count_font = pygame.font.SysFont("Arial,Helvetica", 36, bold=True)
    info_font = pygame.font.SysFont("Arial,Helvetica", 20)
    hint_font = pygame.font.SysFont("Arial,Helvetica", 16)
    header_font = pygame.font.SysFont("Arial,Helvetica", 18, bold=True)

    title_surf = title_font.render("Battle Configuration", True, (220, 220, 230))
    count_header = header_font.render("Count", True, (160, 160, 180))
    size_header = header_font.render("Size", True, (160, 160, 180))

    # Layout
    btn_size = 44
    row_spacing = 70
    start_y = HEIGHT // 2 - 80
    cx = WIDTH // 2
    count_cx = cx - 60     # center of count controls
    size_cx = cx + 180     # center of size controls

    # START button
    start_text = cfg_label_font.render("START", True, (255, 255, 255))
    start_w, start_h = start_text.get_width() + 40, start_text.get_height() + 16
    start_rect = pygame.Rect((WIDTH - start_w) // 2, start_y + row_spacing * 3 + 20, start_w, start_h)

    # Cache for dynamically-rendered preview sprites (keyed by (kind, size))
    preview_cache = {}

    def get_preview_sprite(kind, radius):
        key = (kind, radius)
        if key not in preview_cache:
            preview_cache[key] = build_sprite(kind, radius, label_font)
        return preview_cache[key]

    while True:
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                return None
            elif event.type == pygame.KEYDOWN:
                if event.key == pygame.K_ESCAPE:
                    return None
                elif event.key in (pygame.K_RETURN, pygame.K_SPACE):
                    return (tuple(counts), tuple(sizes))
            elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                mx, my = event.pos
                if start_rect.collidepoint(mx, my):
                    return (tuple(counts), tuple(sizes))
                for k in range(3):
                    row_y = start_y + k * row_spacing
                    # Count buttons
                    cnt_minus = pygame.Rect(count_cx - btn_size - 30, row_y, btn_size, btn_size)
                    cnt_plus = pygame.Rect(count_cx + 30, row_y, btn_size, btn_size)
                    if cnt_minus.collidepoint(mx, my):
                        counts[k] = max(MIN_COUNT, counts[k] - COUNT_STEP)
                    elif cnt_plus.collidepoint(mx, my):
                        counts[k] = min(MAX_COUNT, counts[k] + COUNT_STEP)
                    # Size buttons
                    sz_minus = pygame.Rect(size_cx - btn_size - 30, row_y, btn_size, btn_size)
                    sz_plus = pygame.Rect(size_cx + 30, row_y, btn_size, btn_size)
                    if sz_minus.collidepoint(mx, my):
                        sizes[k] = max(MIN_SIZE, sizes[k] - SIZE_STEP)
                    elif sz_plus.collidepoint(mx, my):
                        sizes[k] = min(MAX_SIZE, sizes[k] + SIZE_STEP)

        screen.fill(BG_COLOR)

        # Title
        screen.blit(title_surf, ((WIDTH - title_surf.get_width()) // 2, start_y - 100))

        # Column headers
        screen.blit(count_header, (count_cx - count_header.get_width() // 2, start_y - 35))
        screen.blit(size_header, (size_cx - size_header.get_width() // 2, start_y - 35))

        mouse_pos = pygame.mouse.get_pos()

        for k in range(3):
            row_y = start_y + k * row_spacing

            # Preview sprite (dynamic size)
            preview = get_preview_sprite(k, sizes[k])
            ps = preview.get_width()
            screen.blit(preview, (cx - 280 - ps // 2, row_y + (btn_size - ps) // 2))

            # Type name
            name_surf = cfg_label_font.render(KIND_DISPLAY[k], True, KIND_COLORS[k])
            screen.blit(name_surf, (cx - 260 + ps // 2, row_y + (btn_size - name_surf.get_height()) // 2))

            # --- Count controls ---
            cnt_minus = pygame.Rect(count_cx - btn_size - 30, row_y, btn_size, btn_size)
            cnt_hover_m = cnt_minus.collidepoint(mouse_pos)
            pygame.draw.rect(screen, (100, 50, 50) if cnt_hover_m else (70, 40, 40), cnt_minus, border_radius=6)
            pygame.draw.rect(screen, (150, 80, 80), cnt_minus, 2, border_radius=6)
            mt = count_font.render("-", True, (255, 150, 150))
            screen.blit(mt, mt.get_rect(center=cnt_minus.center))

            cnt_val = count_font.render(str(counts[k]), True, (255, 255, 255))
            screen.blit(cnt_val, cnt_val.get_rect(center=(count_cx, row_y + btn_size // 2)))

            cnt_plus = pygame.Rect(count_cx + 30, row_y, btn_size, btn_size)
            cnt_hover_p = cnt_plus.collidepoint(mouse_pos)
            pygame.draw.rect(screen, (50, 100, 50) if cnt_hover_p else (40, 70, 40), cnt_plus, border_radius=6)
            pygame.draw.rect(screen, (80, 150, 80), cnt_plus, 2, border_radius=6)
            pt = count_font.render("+", True, (150, 255, 150))
            screen.blit(pt, pt.get_rect(center=cnt_plus.center))

            # --- Size controls ---
            sz_minus = pygame.Rect(size_cx - btn_size - 30, row_y, btn_size, btn_size)
            sz_hover_m = sz_minus.collidepoint(mouse_pos)
            pygame.draw.rect(screen, (100, 50, 50) if sz_hover_m else (70, 40, 40), sz_minus, border_radius=6)
            pygame.draw.rect(screen, (150, 80, 80), sz_minus, 2, border_radius=6)
            smt = count_font.render("-", True, (255, 150, 150))
            screen.blit(smt, smt.get_rect(center=sz_minus.center))

            sz_val = count_font.render(str(sizes[k]), True, (255, 255, 255))
            screen.blit(sz_val, sz_val.get_rect(center=(size_cx, row_y + btn_size // 2)))

            sz_plus = pygame.Rect(size_cx + 30, row_y, btn_size, btn_size)
            sz_hover_p = sz_plus.collidepoint(mouse_pos)
            pygame.draw.rect(screen, (50, 100, 50) if sz_hover_p else (40, 70, 40), sz_plus, border_radius=6)
            pygame.draw.rect(screen, (80, 150, 80), sz_plus, 2, border_radius=6)
            spt = count_font.render("+", True, (150, 255, 150))
            screen.blit(spt, spt.get_rect(center=sz_plus.center))

        # Total count
        total = sum(counts)
        total_surf = info_font.render(f"Total: {total} creatures", True, (180, 180, 190))
        screen.blit(total_surf, ((WIDTH - total_surf.get_width()) // 2, start_rect.y - 35))

        # START button
        start_hover = start_rect.collidepoint(mouse_pos)
        start_color = (60, 120, 60) if start_hover else (40, 90, 40)
        pygame.draw.rect(screen, start_color, start_rect, border_radius=8)
        pygame.draw.rect(screen, (100, 200, 100), start_rect, 2, border_radius=8)
        screen.blit(start_text, start_text.get_rect(center=start_rect.center))

        # Hint
        hint_surf = hint_font.render("Press Enter or Space to start", True, (100, 100, 120))
        screen.blit(hint_surf, ((WIDTH - hint_surf.get_width()) // 2, start_rect.bottom + 12))

        pygame.display.flip()
        clock.tick(30)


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
    mini_chart_font = pygame.font.SysFont("Arial,Helvetica", 12)

    # HUD buttons (static across games)
    btn_text = hud_font.render("Restart", True, (255, 255, 255))
    btn_w, btn_h = btn_text.get_width() + 20, btn_text.get_height() + 8
    btn_rect = pygame.Rect(WIDTH - btn_w - 10, ARENA_H + (HUD_HEIGHT - btn_h) // 2, btn_w, btn_h)

    home_text = hud_font.render("Home", True, (255, 255, 255))
    home_w = home_text.get_width() + 20
    home_rect = pygame.Rect(btn_rect.x - home_w - 8, ARENA_H + (HUD_HEIGHT - btn_h) // 2, home_w, btn_h)

    # --- Outer loop: config screen → game → back to config ---
    restart_game = False
    while True:
        if not restart_game:
            # Re-enable GC during config screen (no performance concern)
            gc.enable()
            result = config_screen(screen, clock, label_font, hud_font)
            if result is None:
                break
            counts, sizes = result
        restart_game = False
        gc.disable()

        n_total = sum(counts)
        radii = np.array(sizes, dtype=np.float64)          # (3,) per-type radii
        radii_list = [float(radii[k]) for k in range(3)]   # Python floats for inner loop
        max_radius = float(radii.max())

        # Build sprite cache for this game's per-type radii
        sprite_cache = [build_sprite(k, sizes[k], label_font) for k in range(3)]
        sprite_sizes = [sizes[k] * 2 + 4 for k in range(3)]
        half_sprites = [s // 2 for s in sprite_sizes]

        # Build chart statics for this n_total
        chart_statics = {
            "title_recent": chart_font.render("Population (Recent)", True, (200, 200, 210)),
            "title_full": mini_chart_font.render("Overview (All)", True, (180, 180, 190)),
            "y_labels": [],
            "y_labels_mini": [],
        }
        for frac in (0, 0.5, 1.0):
            val = int(n_total * (1 - frac))
            lbl = chart_font.render(str(val), True, (120, 120, 140))
            chart_statics["y_labels"].append((frac, lbl))
            lbl_mini = mini_chart_font.render(str(val), True, (100, 100, 120))
            chart_statics["y_labels_mini"].append((frac, lbl_mini))

        # Pre-allocate ALL per-frame buffers for this n_total
        diff_buf = np.empty((n_total, n_total, 2), dtype=np.float64)
        dist_sq_buf = np.empty((n_total, n_total), dtype=np.float64)
        coll_mask_buf = np.empty((n_total, n_total), dtype=bool)
        pair_coll_sq_buf = np.empty((n_total, n_total), dtype=np.float64)
        tril_idx = np.tril_indices(n_total)
        screen_pos_buf = np.empty((n_total, 2), dtype=np.int32)
        blit_seq = [None] * n_total
        # Wall bounce buffers (per-creature bounds for per-type radii)
        vel_dt_buf = np.empty((n_total, 2), dtype=np.float64)
        abs_vel_buf = np.empty((n_total, 2), dtype=np.float64)
        mask_lo_buf = np.empty((n_total, 2), dtype=bool)
        mask_hi_buf = np.empty((n_total, 2), dtype=bool)
        wall_lo_buf = np.empty((n_total, 2), dtype=np.float64)
        wall_hi_buf = np.empty((n_total, 2), dtype=np.float64)

        pos, vel, kinds = spawn_creatures(n_total, counts, radii_list)
        max_points = ARENA_W - 80
        history = [deque(maxlen=max_points) for _ in range(3)]
        full_history = [[] for _ in range(3)]
        chart_surface = pygame.Surface((WIDTH, CHART_H)).convert()
        chart_frame_counter = 0
        CHART_UPDATE_INTERVAL = 3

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
        frozen_elapsed = None
        cached_time_text = None
        cached_time_seconds = -1

        game_over = False
        game_running = True
        gc_counter = 0

        while game_running:
            raw_ms = clock.tick(0)  # don't sleep — vsync is the sole frame pacer
            dt = min(raw_ms / 1000.0, 0.05)

            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    gc.enable()
                    pygame.quit()
                    sys.exit()
                elif event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE:
                    gc.enable()
                    pygame.quit()
                    sys.exit()
                elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                    if btn_rect.collidepoint(event.pos):
                        restart_game = True
                        game_running = False  # restart with same settings
                    elif home_rect.collidepoint(event.pos):
                        game_running = False  # back to config screen

            if not game_running:
                break

            if not game_over:
                # --- Per-creature wall bounds from per-type radii ---
                creature_radii = radii[kinds]  # (N,)
                wall_lo_buf[:, 0] = creature_radii
                wall_lo_buf[:, 1] = creature_radii
                wall_hi_buf[:, 0] = ARENA_W - creature_radii
                wall_hi_buf[:, 1] = ARENA_H - creature_radii

                # --- Position update + wall bounce ---
                np.multiply(vel, dt, out=vel_dt_buf)
                np.add(pos, vel_dt_buf, out=pos)
                np.less(pos, wall_lo_buf, out=mask_lo_buf)
                np.greater(pos, wall_hi_buf, out=mask_hi_buf)
                np.abs(vel, out=abs_vel_buf)
                np.copyto(vel, abs_vel_buf, where=mask_lo_buf)
                np.negative(abs_vel_buf, out=abs_vel_buf)
                np.copyto(vel, abs_vel_buf, where=mask_hi_buf)
                np.clip(pos, wall_lo_buf, wall_hi_buf, out=pos)

                # --- Collision detection with per-type radii ---
                np.subtract(pos[:, np.newaxis, :], pos[np.newaxis, :, :], out=diff_buf)
                np.einsum('ijk,ijk->ij', diff_buf, diff_buf, out=dist_sq_buf)
                np.fill_diagonal(dist_sq_buf, np.inf)
                # Per-pair collision threshold: (ri + rj)^2
                np.add(creature_radii[:, np.newaxis], creature_radii[np.newaxis, :], out=pair_coll_sq_buf)
                np.square(pair_coll_sq_buf, out=pair_coll_sq_buf)
                np.less(dist_sq_buf, pair_coll_sq_buf, out=coll_mask_buf)
                coll_mask_buf[tril_idx] = False
                i_arr, j_arr = np.where(coll_mask_buf)

                # --- Collision resolution with per-type radii ---
                for idx in range(len(i_arr)):
                    i = int(i_arr[idx])
                    j = int(j_arr[idx])
                    dx = pos[i, 0] - pos[j, 0]
                    dy = pos[i, 1] - pos[j, 1]
                    dsq = dx * dx + dy * dy
                    ki = kinds[i]
                    kj = kinds[j]
                    ri = radii_list[ki]
                    rj = radii_list[kj]
                    coll_dist = ri + rj
                    if dsq >= coll_dist * coll_dist:
                        continue
                    if ki != kj:
                        if BEATS_ARR[ki] == kj:
                            kinds[j] = ki
                        elif BEATS_ARR[kj] == ki:
                            kinds[i] = kj
                    dist = math.sqrt(dsq) if dsq > 0 else 0.01
                    nx = dx / dist
                    ny = dy / dist
                    overlap = coll_dist - dist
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

            screen_pos_buf[:] = pos
            for idx in range(n_total):
                k = kinds[idx]
                blit_seq[idx] = (sprite_cache[k],
                                 (int(screen_pos_buf[idx, 0]) - half_sprites[k],
                                  int(screen_pos_buf[idx, 1]) - half_sprites[k]))
            screen.blits(blit_seq, doreturn=False)

            # Count each type
            counts_arr = np.bincount(kinds, minlength=3)

            # Record history and draw charts (throttled; freeze on game over)
            if not game_over:
                chart_frame_counter += 1
                if chart_frame_counter >= CHART_UPDATE_INTERVAL:
                    chart_frame_counter = 0
                    for kind in range(3):
                        val = int(counts_arr[kind])
                        history[kind].append(val)
                        full_history[kind].append(val)
                    draw_charts(chart_surface, history, full_history, chart_statics, n_total)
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

            # HUD buttons
            mouse_pos = pygame.mouse.get_pos()

            # Home button
            home_hover = home_rect.collidepoint(mouse_pos)
            home_color = (80, 80, 100) if home_hover else (55, 55, 70)
            pygame.draw.rect(screen, home_color, home_rect, border_radius=4)
            pygame.draw.rect(screen, (120, 120, 140), home_rect, 1, border_radius=4)
            screen.blit(home_text, (home_rect.x + 10, home_rect.y + 4))

            # Restart button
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
            screen.blit(cached_time_text, (home_rect.x - cached_time_text.get_width() - 20, hud_y))

            # FPS display
            fps_update_counter += 1
            if fps_update_counter >= 30:
                fps_update_counter = 0
                cached_fps_text = hud_font.render(
                    f"FPS: {int(clock.get_fps())}", True, (160, 160, 180))
            screen.blit(cached_fps_text, (home_rect.x - cached_fps_text.get_width() - cached_time_text.get_width() - 40, hud_y))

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
