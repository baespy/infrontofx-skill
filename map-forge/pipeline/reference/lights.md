# Lights in a map piece (ref)

`python -I scripts/map_lights.py lights.json` (keys in its docstring; example `<WORK_DIR>/job-mapkit/lights/lights.json`).
Per model: `kind` (street|sign|interior), `emissive` {material: {shader, multiplier}} and `lights` [{type
point|spot|capsule, pos, dir, color|kelvin, intensity, range, falloff_exp, cone_inner/outer (HALF angles), hours
night|all|[h], flicker, corona, shadows}].

Steps: prop-pipeline build -> lights and emissive variant written into the CodeWalker XML, then frombin
(`lit/<model>.ydr`) -> LightDump reads back every field (0 diffs required; Sollumz re-reads as a second check) -> gate
against `light_ranges.json` -> map_build placement -> `lodlights` step writes the paired `<name>_distantlights.ymap` +
`<name>_lodlights.ymap` in `place/stream/`, reads both back through CodeWalker (`bin2xml`, 0 diffs required) and gates
headers/extents/flags/values -> Cycles night, close-up, top, far-night (300-600 m LODLights glow points) and day renders
with CodeWalker's falloff `saturate((1-d)/(1+d^2*exp))`. `--mutations lights.json` must report 25/25 caught (20 model-light
+ 5 LODLights).

Reference (`light_ref.py`, 6,579 base-game drawables, 22,759 lights; p5 / p50 / p95):

| Group | Intensity | Falloff m | Exponent | Outer cone deg | Hours |
|---|---|---|---|---|---|
| Street spot | 3 / 8 / 32 | 2.3 / 8 / 25 | 32 / 64 / 128 | 35 / 70 / 90 | 80% 20:00-06:00 (TimeFlags 15728703) |
| Sign point | 1.6 / 7.3 / 16 | 0.5 / 3 / 15 | 8 / 16 / 45 | - | 39% all day |
| Interior spot | 1 / 10.8 / 32 | 0.1 / 3 / 8 | 2 / 30 / 128 | 38 / 75 / 90 | 91% all hours (16777215) |

Gate limits: intensity <= 65, cone <= 90, falloff and exponent in the game's range, on at 22:00 and 02:00 for night
lights, within 0.35 m of the model box, flicker one of the game's values, emissive multiplier 0.5-16 (never above 16 in
the game; median 8) with an embedded texture, budget street 4 / sign 14 / interior 8 lights per model. Use
`emissivenight.sps` for night-only glow.

## Distant LODLights (`pipeline/scripts/lodlights.py`)

Measured across all 525 vanilla GTA V LODLight ymap pairs (259,658 lights; `both = 0` single-file ymaps):
- **Parent `<name>_distantlights.ymap`**: `flags = 2`, `contentFlags = 256`, empty `<parent />`, holds `DistantLODLightsSOA`:
  world `position` (`FloatXYZ`), `RGBI` uint32 `((I<<24)|(R<<16)|(G<<8)|B)` with `I = floor(min(intensity, 48) * 255 / 48)`,
  `numStreetLights` (street-light prefix count), `category` (`1` medium by default; `0` small, `2` large).
- **Child `<name>_lodlights.ymap`**: `flags = 0`, `contentFlags = 128`, `<parent>` = `<name>_distantlights`, holds `LODLightsSOA`:
  world unit `direction`, `falloff`, `falloffExponent`, `timeAndStateFlags = hours24 | (sf1<<24) | (type<<26) | (sf2<<29)`
  (`sf1 = 1` street light in indices `0..numStreetLights-1`, `2` corona-only LOD light, `0` other; `type`: Point=1, Spot=2,
  Capsule=4), unique `hash` (sorted ascending per partition), `coneInnerAngle` and spot/point `coneOuterAngleOrCapExt`
  (`floor(deg * 255 / 180)`, capsule extent `floor(m * 10)`), `coronaIntensity` (`0` when `CoronaSize == 0`, else
  `floor(min(ci, 32) * 255 / 32)`).
- Extents (matching CodeWalker `YmapFile.CalcExtents()` and vanilla medium ymaps): `entitiesExtents = pos +- 20 m`,
  `streamingExtents = pos +- 950 m` (`_lodlights`) and `pos +- 3000 m` (`_distantlights`).
- `interior_only` lights (without `both_int_and_ext`) are excluded. Self-test: `python -I pipeline/scripts/lodlights_selftest.py`.

Look at the night render: ref's first sign had mirrored text (its UV ran from x0 on a +Y face) and a black face by day.
Game-only: real tone mapping and falloff (CodeWalker's shader ignores Intensity), volumetrics, corona sprite, shadows,
in-game LODLight streaming/fading, flicker animation. Proof: `<WORK_DIR>/job-mapkit/lights/build/` (211 s).
