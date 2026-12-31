# Modular kit and scatter

Two jobs that take the most hand work on a map: pieces that must fit each other, and dozens of vanilla props that must look placed by hand.

## Modular kit

Use a kit when the same wall, floor or roof repeats 4 times or more; use a single hero shell otherwise.

| Rule | Value |
| --- | --- |
| Grid | 1 m for floors and walls, 0.5 m for trims; doors 1 x 2.1 m or more, corridors 2 m or more |
| Wall height | 3 m indoors, 4-6 m for halls, a multiple of the grid |
| Origin | bottom, on a corner or the centre of the footprint, the same place for every piece of a family |
| Family | straight, half, inner corner, outer corner, end, door, window; a cap for every cut that can be seen |
| Seams | open edges only on the seam planes, same profile on both sides |
| Texture | same px/m on every piece (250-500 on walls and floors), one shared `.ytd` |
| Weathering | through `Color 1` and separate decal pieces, so that the repeat is not visible |

```powershell
& $blender -b -P "$mf\kit_check.py" -- --blend work\<map>\source\kit.blend --grid 1 --texture 512 --prefix kit_
```

`KIT_PASS` = every size on the grid, origin on an edge or the centre, transforms applied, no holes, a UV map present. Warnings: seam vertices with no partner, texture density more than 25% away from the rest of the kit, more than 3 materials. Pieces whose name contains `_col` are skipped.

## Scatter

For wild ground only: a yard, street or plaza is laid out in rows by hand, `clean-yards.md`.

`scripts/blender/scatter_props.py` places GTA V props over meshes of the blockout and writes them into `entities` of `map-spec.json`, ready for `export_map.py`. The Blender origin of the scene must be the `anchor.center` of the spec.

```powershell
& $blender -b -P "$mf\scatter_props.py" -- --blend work\<map>\source\<map>.blend --spec work\<map>\source\map-spec.json --rules work\<map>\source\scatter.json --out work\<map>\source\map-spec.json --proxies work\<map>\build\scatter_preview.blend
```

Copy `templates/scatter-rules.example.json`. Order of layers matters: large first, small last.

| Field | Meaning |
| --- | --- |
| `surface` | object name, or a list, to place on; make a separate mesh for planting areas |
| `models` | names from `references/gta-prop-catalog.md`, as a list or `name: weight` |
| `count` | wanted amount; fewer is reported as `WARN` when the space runs out |
| `min_distance`, `clearance` | metres to the same layer, and to every other layer and vanilla entity already in the spec; for trees at least one crown width (`gta-prop-catalog.md`) |
| `max_slope_deg`, `z_range` | where it may stand |
| `edge_margin` | ground needed all round, so that nothing hangs over a rim; for trees half a crown |
| `sink` | metres into the ground: trees 0.1-0.15, bushes 0.05-0.1, furniture 0 |
| `scale_xy` | random range, for plants only |
| `open_sky` | default true: never under a roof |

`keep_out` circles protect paths and doors, `warp_radius` protects the warp point. The same `seed` gives the same result; running again replaces only what scatter placed and keeps hand-placed entities.

## Looks planted, not sprinkled

- Three sizes together: tree, shrub at its foot, ground cover. A single size over a whole area reads as noise.
- Groups of 3 or 5 with empty ground between them; even spacing looks like an orchard on wild ground, and right in a yard.
- 2-3 models per layer are enough; more costs archetypes and adds nothing.
- Leave the first view from the warp point and every sign clear.
- Entity count stays inside `references/studio-benchmarks.md`. Open the proxy file from above and from eye height before export, then run `probe_floor.py --ymap` for props that float or sink.
