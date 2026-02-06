# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

A Rock-Paper-Scissors battle royale simulation built with Pygame. Creatures bounce around an arena and convert losers on collision per RPS rules. The simulation runs until one type remains. A pre-game config screen lets you independently set each type's count (default 33 each, range 5-80).

## Running

```bash
python rps_battle.py
```

Requires Python 3 with `pygame` installed (`pip install pygame`).

## Architecture

Single-file application (`rps_battle.py`) with these key components:

- **Config screen** — `config_screen()` shows before each game. Per-type creature counts adjustable with +/- buttons (step 5, range 5-80). START button or Enter/Space to begin.
- **NumPy arrays** — No Creature class. Uses `pos(N,2)`, `vel(N,2)`, `kinds(N,)` arrays. Integer kind system: 0=Rock, 1=Paper, 2=Scissors.
- **Collision system** — Full pairwise distance matrix via NumPy with pre-allocated buffers. Sequential resolution loop for RPS conversion and elastic bouncing.
- **Rendering** — Pre-rendered sprite cache per type (circle=rock, square=paper, diamond=scissors). Dual population charts (recent + full overview) updated every 3 frames.
- **Game loop** — Outer loop (config → game → config), inner loop (physics + render). `BEATS_ARR` defines RPS relationships. HUD shows live counts. Restart button returns to config screen.

Configuration constants at top of file (arena size, speed range, colors). Per-type creature counts are set dynamically via the config screen.
