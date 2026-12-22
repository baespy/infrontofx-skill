# Natural FX (not AI-looking / stiff / clumpy)

The owner tested GLACIA in game on 2026-11-27 over three rounds. Verdicts usable as rules:

| Round | What was used | Owner's verdict | Cause |
| --- | --- | --- | --- |
| v6 | Hand-drawn sprites: snowflake icons, stacked rings, spinning rings, white fog | "ดูเหมือน AI แข็งๆ ไม่เป็นธรรมชาติ" (looks AI, stiff, unnatural) | Symmetric flat vector shapes without shadow |
| v7 | Large game water-mist/bokeh/vapor textures (0.3-1.2 m), emissive 3-5 | "เป็นก้อน ยังไม่เป็นธรรมชาติ" (clumpy, still unnatural) | `ptfx_water_splashes_sheet` scaled up became paint splats and solid white lumps, `ptfx_water_splashes_sheet_c` became translucent hexagons like plastic cubes, white additive vapor merged into one mass |
| v8 | Own 3D-rendered crystals/ice shards (Cycles) as a 4x4 sheet at default size | "แปลกนิดนึง มีม่วงๆ ที่ไม่ควรมี ขอให้ละเอียดกว่านี้" (a bit odd, unwanted purple, want more detail) (right direction) | A 4x4 sheet is normally 512 px = 128 px per cell, too coarse; very saturated deep blue (`#0a3f9a`, `#1072e8`) shifted to purple in the server's timecycle; crystals stacked at the hips became a blue smear; white vapor looked like ghosts |
| v9 | v8 + `"size": 1024` (256 px cells), clear ice teal crystals (`--tint #bdeeff --deep #1486d6`) with bevel and cloudy body, all vapor/fog removed, crystal burst ring wider and away from the body | Not tested yet | |
| v9 (test result) | See v9 above | "particle ที่มือม่วงๆ ยังมีอยู่" (purple particles at the hand remain) | Ribbon edge (deep blue) and crystal sprite color shifting to light purple in game. Fixed in v9b: recolored ribbon to teal (backup `glacia_v4_ribbon.orig.png`), rendered crystals with `--gain 0.7,1.12,0.9` (not tested) |

## Rules

| Rule | Reason |
| --- | --- |
| Never scale game water-mist, vapor or bokeh textures beyond ~0.2 m as the main Hit/Kill element | Proven in game to become lumps or splats; these textures are designed to be small and fast |
| Never use flat icons (snowflake, ring, spinner) as the main layer | Looks like AI/clip art |
| The main element is single pieces with real shadow and mass (3D rendered with `scripts/blender/render_crystal_sprites.py`) | The server's original `winterfrost` set also uses shaded crystal sprites like this (normal blend, `RGBA_lit`), not mist or line icons |
| Flying pieces use `align: velocity` and `dir` along the force, no free spinning | Crystal tips leading the direction look more real than tumbling |
| Randomize every piece's size, life and force; stagger births with `rate` over `start`/`end`, not all at once with `burst` | Asynchrony is what looks natural |
| Vapor is only a side dish: ice blue `#b9e4ff`, alpha `<= 0.16`, small size | Large white additive vapor = lumps |
| Sparkles use `ptfx_starbursts_rgb` size `>= 0.14 m`, emissive `~3` and multi-beat flickering `alphaKeys` | Smaller + high emissive = round glowing dots |
| Lint `NOTE ... additive layers cover about N m2` must be 0 | Overlapping additive blows out white |
| Put `"size": 1024` on 4x4 sheets of rendered images (256 px cells); without it you get 512 px (128 px cells), coarse | The `.ypt` file is still about 0.3 MB |
| No very saturated deep blue with very high B and low G (`#0a3f9a`, `#1072e8`) in sprites or palettes; use teal with G >= 0.6 (`#19a3e8`, `#1486d6`) | The server's timecycle pushes saturated blue to purple (owner saw "ม่วงๆ", purplish) |
| No additive vapor/fog near players | Becomes a white ghost |
| Transparent edges of self-drawn textures (ribbon, sprite) must be the same teal as the center; no deep blue edges (`RGB 10,56,138`) | Found in `glacia_v4_ribbon.png`: low-alpha deep blue edge × emissive 2.8 is a pink-purple line on hand skin (blue additive on red skin = pink). Check before use: sample colors across the PNG at alpha 1-80, must have `G >= 150` |
| In this game a sprite color rendered as `R133 G200 B248` shifts to light purple (about `R150 G165 B225`); use `--gain 0.7,1.12,0.9` to get teal (`R93 G224 B228`) | The server's timecycle/grade pushes G down; view real in-game shots and tune gain per server |
| The spawn ring of crystals bursting from the ground must be away from the body (`inner >= 0.5`, `radius ~1.0`) | Closer stacks at the hips into a color smear |
| Add detail with several small size tiers (crystals 0.2-0.55, shards 0.07-0.2, shard dust 0.025-0.06), not bigger lumps | Detail is many small overlapping pieces |

## Rendering our own crystal sprites

`scripts/blender/render_crystal_sprites.py` (Blender 4.2.3 headless, Cycles CPU, 16 pieces at 256 px, under a minute):

```
blender -b --factory-startup -t 10 --python-exit-code 1 -P render_crystal_sprites.py -- --out <weapon_x\source\fx3d\ice> --prefix <set>_ice --crystals 8 --shards 8 --size 256 --samples 96 --tint "#bdeeff" --deep "#1486d6" --gain 0.7,1.12,0.9 --preview <contact.png>
```

Produces `<prefix>_crystal_0..7.png` (upright crystal clusters, base at bottom) and `<prefix>_shard_0..7.png` (thin long vertical shards). Recolor with `--tint`/`--deep` (red/gold lights work, but avoid very deep blue), then always view `--preview` first: straight white highlight bars mean reflections are too strong, lower the light energy in the script

Add to design as a 4x4 sheet (8 crystal cells = frames 0-7, thin shards = frames 8-15):

```
"sheets": { "ice": { "grid": "4x4", "cells": [ { "shape": "image", "file": "fx3d/ice/<set>_ice_crystal_0.png" }, ... ] } }
{ "texture": "ice", "blend": "normal", "lit": false, "frames": [0, 7], "align": "velocity", "size": [0.16, 0.32], "emissive": 2.0 }
```

Use `frames: [0, 7]` for crystals and `[8, 15]` for shards (random cell per piece)

## Preview with real game textures

`ptfx.ps1 build -Spec <design.json> -Out <stream> -Core <core.ypt>` draws the preview with real game textures, not stand-ins. A copy of `core.ypt` is at `resources\[resources]\[1nfx]\1nfx_timecycle\stream\core.ypt`; good for shapes but not daylight brightness. View game texture images with `ptfx.ps1 textures -Path <core.ypt> -Out <temp folder>` for study only; never put others' images into our sets

## Game textures safe when small and as side elements

| Texture | Use |
| --- | --- |
| `ptfx_cig_smoke_sheet` 2x2 `[0,3]` | Very faint wavy vapor lines, size `<= 0.45` alpha `<= 0.16` |
| `ptfx_sparks_arcing_anim` 2x2 | Lightning (recipe `electric_arcs`) |
| `ptfx_starbursts_rgb` | Flash/sparkle (recipe `star_flare`) |
| `ptfx_multi_sheet_004_debris` 4x4 `[8,15]` | Translucent glass shards size `0.04-0.14` (if not rendering your own) |

## GLACIA v9 recipe (not tested in game as of 2026-11-27)

| Phase | Components |
| --- | --- |
| Hold | `ribbon_trail` + halo, soft light at the hand, tiny shards and crystals slowly falling off, twinkling `star_flare`, fine shard dust |
| Hit | Flash + `energy_slash`, 8 crystals bursting (`align velocity`), 12 shards, lightning, line flecks, 24 fine shards |
| Kill | Flash, lightning strike, ~25 crystals bursting up from the ground around the victim staggered (0.25 s), 26 breaking shards, shard rain, fine shard dust falling, lightning flicker |
| Kill crown | Light pillar, flecks, sparks floating up, falling crystals, trailing shard wave |
