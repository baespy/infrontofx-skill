# Live Blender for maps

Setup, versions, MCP servers and the start command are in `../weapon-forge/references/blender-mcp.md`. This file holds only what differs for maps.

## 1. Which Blender

| Program | Job |
| --- | --- |
| Blender 4.2.3 CLI (`BLENDER-v402`) | source files, Cycles AO bake, Sollumz 2.9 + PyMateria GEN8 export, `inspect_map.py`, the six QA renders |
| `4.2\python\bin\python.exe` inside the 4.2.3 folder | JSON, XML and binary scripts without a window (no system `python`, no Pillow: use `bpy.data.images` and `numpy`) |
| Blender 5.3 live | walking the scene, camera angles, scale against a 1.80 m figure; read-only, or `.glb` back to 4.2.3 |

Save every source `.blend` with 4.2.3: a `BLENDER17` file from 5.3 does not open there.

## 2. Traps

- Paths such as `[map]`: `-LiteralPath` in PowerShell, `os.listdir()` or `os.walk()` in Python, never `glob.glob()`.
- After `bpy.ops.wm.open_mainfile()` through MCP, `bpy.context.screen` is often `None`: go through `bpy.context.window_manager.windows` to `win.screen.areas`.
- Right-hand rule for roofs and slanted beams: `+rot_Y` tips the `+X` side **down**, `-rot_X` tips the `+Y` side **down**. Render gables, hips, rafters and arches close up every time; do not trust the number.

## 3. Six views before export

EEVEE with a real sky and sun, and a `1.80m` figure at the warp point. Open every picture.

1. **3/4 overview**: silhouette, zones, building size against the plaza, balance of trees.
2. **Top-down plan**: walkways 4 m or wider, nothing blocking the warp or links, distance to the rim.
3. **Player eye level** at the warp (`z + 1.65m`): first impression, sharp floor texture nearby, no plastic blur.
4. **Hero structure close-up**: columns, beams, plinths, rafters, roof, sign; no loose joints or Z-fighting.
5. **Seating, walkway, planters**: rims, tree and bush bases sunk in, bench distance.
6. **Underside and edges** (sky maps): finished sides, no backfaces, no thin floating sheets. On a city block use the **four joints with road and pavement** instead.

**After export:**
- Render the last round from the **exported `.ydr`** (Cycles, imported back), not from the source `.blend`, with rough neighbour buildings and roads: this is what the game loads.
- Add **23:00** (`Color 1` vertex colour, `emissivenight`, `Drawable.lights`) and check that floors with `G = 0` do not glow.
- For a fix from the owner's in-game picture, render the **same angle** (usually high, from the road), before and after, and zoom into the bug first.
- Pictures prove looks. Falling, floating and collision are proven only by raycast numbers (`scripts/blender/probe_floor.py`).
