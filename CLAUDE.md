# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

A Rock-Paper-Scissors battle royale simulation built with Pygame. 75 creatures (25 each of Rock, Paper, Scissors) bounce around an arena and convert losers on collision per RPS rules. The simulation runs until one type remains.

## Running

```bash
python rps_battle.py
```

Requires Python 3 with `pygame` installed (`pip install pygame`).

## Architecture

Single-file application (`rps_battle.py`) with these key components:

- **Creature class** — Uses `__slots__` for performance. Each creature has position, velocity, and kind (rock/paper/scissors). Spawns in type-specific clusters (triangle layout).
- **Collision system** — Spatial hash grid (`build_grid`) for O(n) collision detection. `resolve_collision` handles both same-type elastic bouncing and RPS conversion (loser becomes winner's type).
- **Rendering** — Pre-rendered sprite cache per type (circle=rock, square=paper, diamond=scissors). Population history line chart drawn to an off-screen surface and updated every 3 frames for performance.
- **Game loop** — Fixed `BEATS` dict defines RPS relationships. HUD shows live counts per type. Game declares winner when only one type remains.

Configuration constants are at the top of the file (arena size, creature count, speed range, colors, spawn positions).
