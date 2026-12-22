# Credits

The working ideas in `live-blender-mcp.md`, `hardsurface-craft.md` and the scripts `qa_weapon.py`, `review_shots.py`, `hardsurface_stack.py` were studied from the MIT project **Blender Agent Skills** (EL4CTEO/blender-skills, https://github.com/EL4CTEO/blender-skills) Copyright (c) 2026 EL4CTEO, MIT License

The code and text in this pack are entirely rewritten to fit Blender 4.2.3 and 5.3, GTA V weapon-slot specs and the pack's rules. No code, images, models or textures were copied, and that project's installer or scripts were not run (read as study information only)

| Idea adapted | Source skill | Located in |
| --- | --- | --- |
| new namespace for every command, data API before operators, do not destroy data you did not create | blender-core | `live-blender-mcp.md` |
| API difference table 4.x vs 5.x | blender-core | `live-blender-mcp.md` §6 |
| order Mirror, Boolean, Bevel, Weighted Normal and cutters collection | blender-hardsurface-modeling | `hardsurface_stack.py`, `hardsurface-craft.md` §2 |
| cylinder segments by on-screen size, n-gon and pole rules | blender-hardsurface-modeling | `hardsurface-craft.md` §3, §4 |
| QA: z-fighting, floating pieces, flipped normals, UV, materials | blender-asset-qa | `qa_weapon.py` |
| multi-angle contact sheet and random, wire modes | blender-asset-qa | `review_shots.py` |
| texel density and seams from hard edges | blender-retopology-uv | `qa_weapon.py`, `hardsurface-craft.md` §4 |
| wear, grime and curvature/AO mask hierarchy | blender-texturing | `hardsurface-craft.md` §5 |
| decal offset distance to avoid z-fight | blender-texturing | `hardsurface-craft.md` §5 |
| saturated cool shadows instead of grey, for cartoon styles | blender-stylized-npr | `hardsurface-craft.md` §6 |
| never use Sculpt Mode operators via script | blender-sculpting | `live-blender-mcp.md` §2 |
