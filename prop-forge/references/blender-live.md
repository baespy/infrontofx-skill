# Live Blender for props

Setup, versions, MCP servers and the `[ ]` path rule are in `../weapon-forge/references/blender-mcp.md`. This file holds only what differs for props.

| Work | Use |
| --- | --- |
| build a whole set or one item from the spec | `forge_prop.py` with the 4.2.3 CLI |
| colour, sign text, size, slime drips | edit the spec, run `--only <id>`: faster and repeatable |
| a shape the spec cannot make | live Blender through MCP, look at a render each time |
| check before export | `validate_prop.py`, headless or through MCP |
| a new reusable archetype | a builder in `forge_prop.py` per `archetypes.md` |

Write every hand edit into `source/manual-edits.md` of the job: running `forge_prop.py` again overwrites that `.blend`.

## Loop

1. Build with the CLI first, so the `.blend` opens in 4.2.3 and 5.3.
2. Open it live, read the structure of `<id>`.
3. Change one thing; set mode, active object and selection in every call; `bm.to_mesh` and `bm.free` after `bmesh`; answer in `result = {...}`.
4. Render front, side and 3/4, open each picture, compare with `style-toybrand.md`.
5. Check the contract:

```python
import runpy
check = runpy.run_path(r"<project>\.claude\skills\infrontofx\prop-forge\scripts\blender\validate_prop.py")["validate_scene"]
result = {"report": check("1nfx_goo_atm")}
```

6. Purge and save. A file saved in 5.3 (`BLENDER17`) does not open in the 4.2.3 CLI: export that item as `.glb`, import and save it in 4.2.3, or validate and export in 5.3.

## Rules

- Never rename the mesh `<id>` or `<id>_col_N`; the origin stays at floor centre.
- Apply modifiers before export.
- New materials use the texture of the set (`<set>_palette`) with UVs on an existing colour cell. For a new colour, add a role to `palette` in the spec and rebuild instead of adding a flat material.
- One set per session, never two agents on one live Blender.
