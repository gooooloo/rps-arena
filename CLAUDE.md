# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

A Rock-Paper-Scissors battle royale simulation built with Pygame and NumPy. Creatures bounce around a 1600x1200 arena and convert losers on collision per RPS rules. The simulation runs until one type remains. A pre-game config screen lets you independently set each type's count and size.

## Running

```bash
python rps_arena.py
```

Requires Python 3 with `pygame` and `numpy` installed (`pip install pygame numpy`).

## Architecture

Single-file application (`rps_arena.py`, ~620 lines) with these key components:

- **Config screen** — `config_screen()` shows before each game. Two columns of controls per type: count (+/- buttons, step 5, range 5–80, default 33) and size (+/- buttons, step 2, range 6–24, default radius 12). START button or Enter/Space to begin. Dynamically previews sprite at selected size.
- **NumPy arrays** — No Creature class. Uses `pos(N,2)`, `vel(N,2)`, `kinds(N,)` arrays. Integer kind system: 0=Rock, 1=Paper, 2=Scissors. Per-type radii stored in a `radii(3,)` array.
- **Collision system** — Full pairwise distance matrix via NumPy with pre-allocated buffers (`diff_buf`, `dist_sq_buf`, `coll_mask_buf`, etc.). Per-pair collision thresholds from per-type radii. Sequential resolution loop handles RPS conversion and elastic bouncing with overlap correction.
- **Rendering** — Pre-rendered sprite cache per type (circle=rock, square=paper, diamond=scissors) via `build_sprite()`. Batch blit with `screen.blits()`. Dual population charts (recent + smoothed full overview) drawn to an offscreen surface every 3 frames.
- **Game loop** — Outer loop (config → game → config), inner loop (physics + render). `BEATS_ARR` defines RPS relationships. HUD shows live type counts, elapsed timer (MM:SS), FPS counter, Home button (returns to config), and Restart button (replays with same settings). Winner overlay displayed when one type remains; simulation freezes and timer stops on game over.
- **Performance** — Automatic GC disabled during gameplay to prevent stutters; manual `gc.collect()` every 2 seconds. Vsync-driven frame pacing (`pygame.SCALED` + `vsync=1`). Only QUIT, KEYDOWN, MOUSEBUTTONDOWN events are allowed. HUD text, FPS label, and winner overlay are cached and re-rendered only on change.

## Key Constants (top of file)

| Constant | Value | Purpose |
|---|---|---|
| `ARENA_W, ARENA_H` | 1600, 1200 | Arena dimensions in pixels |
| `HUD_HEIGHT` | 40 | Height of the HUD bar |
| `CHART_H` | 150 | Height of the population chart area |
| `MIN_SPEED, MAX_SPEED` | 60, 150 | Creature speed range |
| `FPS` | 60 | Target frame rate |
| `DEFAULT_EACH` | 33 | Default creature count per type |
| `DEFAULT_RADIUS` | 12 | Default creature radius |

## Key Functions

- `main()` — Entry point. Initializes Pygame, runs outer config→game loop.
- `config_screen()` — Pre-game UI for setting per-type count and size. Returns `((counts), (sizes))` or `None` to quit.
- `spawn_creatures()` — Creates NumPy arrays for position, velocity, and kind.
- `build_sprite()` — Renders a single creature sprite surface for a given type and radius.
- `draw_charts()` — Draws dual population line charts (recent + full overview).
- `_draw_chart_region()` — Renders a single chart region with axes, grid, and lines.
- `_smooth_downsample()` — Block-averages data arrays for smooth chart curves.

## Development Notes

- This is a single-file project — all code lives in `rps_arena.py`. No tests, no build system.
- The simulation is purely visual/interactive; there is no CLI output or API.
- Physics uses a fixed `dt` clamped to 50ms max (`min(raw_ms / 1000.0, 0.05)`) to handle frame spikes.
- Wall bouncing uses absolute-value velocity reflection with NumPy vectorization.
- Collision resolution is O(N^2) via full pairwise distance matrix — this is intentional for correctness at the expected creature counts (15–240 total).
