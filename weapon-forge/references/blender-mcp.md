# Blender setup and Blender MCP

Shared by weapon-forge, prop-forge, map-forge and sculpt-forge: the two Blender versions, the MCP servers, the `[ ]` path rule and the rules for code sent through MCP. The machine facts were checked on 2026-11-16; `scripts/doctor.ps1` shows the state now.

## Two Blenders

| Program | Where on the owner's PC | Job |
| --- | --- | --- |
| Blender 4.2.3 CLI | `C:\Tools\blender-4.2.3-windows-x64\blender.exe` | builds, bakes, validates and exports (Sollumz 2.9 and PyMateria live here); saves `BLENDER-v402`, which 4.2.3 and 5.3 both open |
| Steam Blender 5.3 | `C:\Program Files (x86)\Steam\steamapps\common\Blender\blender.exe` | the live window with the MCP extension `bl_ext.lab_blender_org.mcp` on `localhost:9876` |

**File rule.** Anything saved by Blender 5.0 or newer gets a `BLENDER17` header, and 4.2.3 cannot open it (`File format is not supported`), so `validate_model.py` and `export_ydr.py` fail at once. Save every source `.blend` with 4.2.3. After shaping in 5.3, move the change into the build script, or export `.glb` and import it in 4.2.3.

Start the live window with its server (the owner runs this):

```powershell
& 'C:\Program Files (x86)\Steam\steamapps\common\Blender\blender.exe' --online-mode --python-expr "import bpy; bpy.context.preferences.system.use_online_access = True; bpy.ops.blmcp.server_start()"
```

## Paths with `[ ]`

`[resources]`, `[weapon]` and `[1nfx]` are read as wildcards, and files go missing without an error.

- PowerShell: always `-LiteralPath` (`Get-ChildItem`, `Get-Content`, `Set-Content`, `Test-Path`, `Resolve-Path`, `Remove-Item`, `Select-String`). Copy with `robocopy $src $dst /E` or `[IO.File]::Copy($srcFile, $dstFile, $true)`, never `Copy-Item -LiteralPath "$src\*"`.
- Python: `os.listdir(d)` or `glob.glob(glob.escape(d) + "/*.blend")`, never a bare `glob.glob(path)`.

## Which MCP server

| | `blender` (Blender Foundation) | `rust-blender-mcp` (EL4CTEO, optional) |
| --- | --- | --- |
| Status | installed, 26 tools, works with 5.3 | in the `infrontofx-blender` plugin, 21 tools, v0.7.0, Apache-2.0, young project |
| Blender | 5.x live window, plus `*_for_cli` tools on a file | 4.2 or newer, so it drives **4.2.3 live** and the `BLENDER17` problem disappears |
| Style | Python code in `execute_blender_code` | typed tools (`object`, `modifier`, `mesh_edit`, `uv`, `bake`, `look`, `measure`), each change one undo step that rolls back on failure |
| Best at | offline API and manual search, reading `.blend` files without a window | shaping step by step, looking from many angles in one call, mesh check for games (`measure`, profile `game`), real UV overlaps (`uv`, method `audit`) |
| Checked here | used by the owner | drove a Blender 4.2.3 window on Linux on 2026-12-24 (`session`, `measure` profile `game`, `uv` audit, `look`); not yet tried on the owner's PC |

Use one of them per Blender window. Add the first by hand:

```powershell
claude mcp add --scope user blender -- "<home>\blender-mcp\uv.exe" run --project "<home>\blender-mcp" blender-mcp
```

The second needs its bridge inside Blender once, with the version that should be driven:

```powershell
node scripts/pipeline.mjs mcp
```

```powershell
node scripts/pipeline.mjs mcp bridge
```

The first starts every MCP server of the pack, asks for its tools and checks the Blender side; the second installs the bridge. `mcp launch` opens a Blender that already has the bridge and installs nothing. All three use the newest Blender they find; set `BLENDER` to choose another.

Leave its script mode on `guarded` (the default). Neither server may listen outside `localhost`; close the bridge when the shaping is done.

## Split of work

| Work | Use |
| --- | --- |
| complete base model with correct axes, size and bones | `scripts/blender/forge_weapon.py` |
| detailed shaping, checking a datablock, a quick look | MCP |
| AI model with several parts; a single part | `scripts/blender/split_ai_set.py`; `scripts/blender/import_ai_model.py` |
| slot contract, bones, clean memory | `scripts/blender/validate_model.py`, `references/bone-and-memory-safety.md` |
| `.ydr` and `.ytd` (DXT5 with mipmaps), binary check | `scripts/blender/export_ydr.py`, `scripts/inspect-ydr.ps1` |
| wiring into `[1nfx]` | `references/integration.md`, `scripts/check-skin.ps1` |

One skin, one session: never two agents on the same `weapon_<id>` folder or the same live Blender.

## Tools of the `blender` server

| Group | Tools |
| --- | --- |
| On a file, no window | `execute_blender_code_for_cli` (`blend_file`, `code`), `get_blendfile_summary_datablocks_for_cli`, `get_blendfile_summary_missing_files_for_cli` (lost `.dds` and `.png`), `get_blendfile_summary_of_linked_libraries_for_cli`, `get_blendfile_summary_path_info_for_cli`, `get_blendfile_summary_usage_guess_for_cli` |
| Live, reading | `get_objects_summary`, `get_object_detail_summary` (`name`), the same `get_blendfile_summary_*` without `_for_cli` |
| Live, acting | `execute_blender_code` (`code`), `jump_to_view3d_object_by_name`, `jump_to_tab_by_name`, `jump_to_tab_by_space_type` |
| Live, pictures | `render_viewport_to_path`, `render_thumbnail_to_path`, `get_screenshot_of_area_as_image` (`VIEW_3D`, `UV`, `ShaderNodeTree`, `OUTLINER`), `get_screenshot_of_window_as_image`, `get_screenshot_of_window_as_json` |
| Documentation | `get_python_api_docs` (exact name), `search_api_docs`, `search_manual_docs`; look a parameter up instead of guessing it |

## Code sent through MCP

1. Return data in `result = {"ok": True, "tris": ...}`, not `print`.
2. Set mode, active object and selection in every call: `bpy.ops.object.mode_set(mode="OBJECT")`, `bpy.context.view_layer.objects.active = obj`.
3. After `bmesh`: `bm.to_mesh(me)`, `bm.free()`, `me.update()`, then `bpy.context.evaluated_depsgraph_get()` before reading bounds.
4. After a bake, take the procedural materials off the mesh and run `bpy.ops.outliner.orphans_purge(do_local_ids=True, do_linked_ids=True, do_recursive=True)` before saving; Cycles then stays near 80 MB over all 6-7 parts. In a live scene that belongs to the owner, delete only your own datablocks (`references/live-blender-mcp.md`). Name the mesh `Gun_Root` before creating the armature, or the name gets `.001`.
5. A worker without the MCP tools can call the same engine: `<home>\blender-mcp\uv.exe run --project <home>\blender-mcp python -c "..."` with `BLENDER_PATH` set to the 4.2.3 executable, then `blmcp.tools_helpers.blender_cli.run_blender_cli(blend_file, code)`; it sets `result`, no `return`.
6. Bone contract: never rename the armature (`w_me_<id>_<slot>`, `w_pi_<id>_revolver`) or bones (`Gun_Root`, `Gun_GripR`, `Gun_Main_Bone`, `Gun_GripL`, `Gun_Muzzle`, `WAPClip`), never move `Gun_Root` from `(0, 0, 0)`, never leave an unapplied transform, never touch a resource with `.fxap`.

## Shape and check loop

1. Survey: object summary, or the datablock and missing-file summaries for a file.
2. Change one part, render side, front and 3/4, open every picture with Read and compare with `references/style-families.md`.
3. Run the slot contract:

```python
import runpy
check = runpy.run_path(r"<project>\.claude\skills\infrontofx\weapon-forge\scripts\blender\validate_model.py")["validate_scene"]
result = {"report": check("knife")}
```

4. Purge, save, export with `export_ydr.py`, check the binary with `scripts/inspect-ydr.ps1` until `RESULT fail=0`.

## Models from AI services

Check the current commercial terms on the provider's own page before use.

| Service | Terms as last seen | Strength |
| --- | --- | --- |
| Tripo | commercial use on paid plans | good retopology, splits cleanly with `split_ai_set.py` |
| Meshy | free plan is personal and education only | easy |
| Rodin | check the plan before selling | good quads |
| Hunyuan3D | open source with area and user-count conditions | runs locally |

Every AI model goes through `split_ai_set.py` or `import_ai_model.py`: `[1nfx]` axes, `8k-25k tris`, `--strip-islands`, bones, DXT5 bake, then `validate_model.py` and `inspect-ydr.ps1` for each part.
