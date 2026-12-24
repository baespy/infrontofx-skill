# GTA V car techniques, measured on real game cars

สรุปไทย: เอกสารนี้วัดจากไฟล์รถจริงของเกม 6 คัน (sultan, blista, adder, elegy2, bison, comet2) เรื่องกระดูก ข้อต่อ LOD วัสดุ collision ความเสียหาย meta และกับดักที่เจอระหว่างสร้างรถใหม่ทั้งคัน

Date: December 2026. Every number below was read from game files; nothing comes from memory or forum posts unless it says so.
No game file is shipped: extract your own copies to repeat the measurements.

## Sources and how to repeat

| What | Where it came from | Tool |
|---|---|---|
| 6 car models (`<car>.yft`, `<car>_hi.yft`, `<car>.ytd`) | `x64e.rpf\levels\gta5\vehicles.rpf\` (base game archive) | CodeWalker (RPF Explorer, export XML) or the anim-pipeline skill's `GtaAssets extract` |
| `vehshare.ytd`, `vehshare_worn.ytd` | same archive | same |
| `vehicles.meta`, `handling.meta`, `carcols.ymt`, `carvariations.ymt` | `update\update.rpf\common\data\levels\gta5\` and `x64\data` (base update archive) | same; put the metas in `<CAR_VANILLA>/meta/` |
| Per-car numbers (bones, tags, flags, joints, LOD tris, shaders, groups, children, bounds, masses, windows) | `<car>.yft.xml` | `scripts/carsurvey.py` |
| Blender-side facts (object tree, constraints, vertex colours per shader, light IDs, collision material ids) | Sollumz 2.8.3 import of comet2 / sultan | `scripts/probe_donor.py` |
| Export bugs and fixes | Sollumz source `yft/yftexport_io.py`, szio 1.2.0, PyMateria 0.1.1 | reading + measured round trips |

Repeat the survey: `python -I scripts/carsurvey.py survey.json <CAR_VANILLA>/<car>.yft.xml ...`.

## 1. File set of one car

- `<name>.yft` - fragment: skeleton, drawable with LOD high/medium/low/verylow, physics (groups, children, bounds),
  vehicle glass windows. `<name>_hi.yft` - the same fragment with only the very-high drawable (no LOD below, no windows:
  sultan_hi and adder_hi have 0 windows) used when the camera is close.
- `<name>.ytd` - textures only this car uses. Generic ones live in `vehshare.ytd` (paint spec map, door shuts, tyre wall,
  glass, plate font, mud...): the game finds them because vehicles.meta parents the car's txd to `vehshare`
  (vanilla comet2: `vehicles_comet_interior` -> ... -> vehshare).
- Metas: `vehicles.meta` (model entry), `handling.meta` (physics), `carvariations` (colours, kits, light settings),
  `carcols` (light/siren/kit definitions; a car that reuses an existing light setting needs no carcols).
- Inside the yft every number is in **resource version 162** (CodeWalker `LoadResourceFile(f, bytes, 162)`).

## 2. Skeleton (bones)

| Car | Bones | Groups | Children | Windows |
|---|---|---|---|---|
| sultan | 80 | 29 | 29 | 8 |
| blista | 68 | 21 | 21 | 6 |
| adder | 63 | 18 | 18 | 5 |
| elegy2 | 76 | 22 | 22 | 6 |
| bison | 75 | 25 | 30 | 6 |
| comet2 | 66 | 20 | 20 | 6 |

- Names are fixed and the game looks them up by name/tag: `chassis` (root, tag 0), `bodyshell`, `wheel_lf/rf/lr/rr`,
  `hub_*`, `suspension_*`, `door_dside_f/pside_f(/_r)`, `bonnet`, `boot`, `bumper_f/r`, `window_*`, `windscreen(_r)`,
  `headlight_l/r`, `taillight_l/r`, `brakelight_l/r`, `indicator_lf/rf/lr/rr`, `reversinglight_l/r`, `seat_dside_f`,
  `seat_pside_f`, `steeringwheel`, `dials`, `exhaust(_2)`, `engine`, `overheat`, `platelight`, `interiorlight`,
  `chassis_dummy`, `chassis_lowlod`/`chassis_lo_lod`, `wheelmesh_lf*`, `neon_*`, `slipstream_*`, `handle_*`, `misc_*`,
  `mod_col_*`.
- **Bone tag = Sollumz `BoneProperties.calc_tag_hash(name)`**, root 0: checked 66/66 on comet2
  (`probe_donor.py` output, "tags").
- Every bone in the 6 cars is axis-aligned: tail = head + (0, 0.05, 0). Position is all that matters.
- Physics bones (`sollumz_use_physics`) are the ones with a fragment group: the parts that move, break or detach.
- comet2 key positions (car space, metres): wheel_lf (-0.72, 1.188, -0.229), wheel_lr (-0.788, -1.17, -0.229), seat
  (-0.367, -0.086, -0.156), steering (-0.371, 0.166, 0.215), door hinge (-0.778, 0.642, 0.051), bonnet hinge
  (0, 0.857, 0.263), boot hinge (0, -1.801, 0.255). The model origin is the car's reference point; the centre of mass is
  origin + `vecCentreOfMassOffset`.

## 3. Joints (what opens)

Pose-bone `LIMIT_ROTATION` constraints in Sollumz = the joint limits in the file.

| Part | Axis | Range | Measured on |
|---|---|---|---|
| doors | Z | 0 .. -1.2566 rad left, 0 .. +1.2566 right (72 deg) | all 6 |
| bonnet | X | 0 .. +1.2566 (front lifts, hinge at the windscreen) | all 6 |
| boot | X | -1.2566 .. 0 (bison +1.5708) | all 6 |

The window glass bone is a child of its door bone, so it rides with the door.

## 4. Drawable: parts, skinning, LODs

- Blender tree after import: ARMATURE (`sollumz_fragment`) -> Empty `sollumz_drawable` -> one mesh per part
  (`sollumz_drawable_model`), and Empty `sollumz_bound_composite` -> one bound per physics bone (`<bone>.col`).
- A part mesh has **one vertex group named after its bone**, weight 1, an ARMATURE modifier, and is parented to the
  drawable. The exported drawable is one skinned model (HasSkin 1) with one geometry per shader.
- The wheel is `wheel_lf.child`: bone-local geometry, outer face towards -X, radius 0.338 (comet2), `COPY_TRANSFORMS` to
  wheel_lf and `sollumz_is_physics_child_mesh`. **The game draws every wheel from this one mesh** and mirrors it on the
  right side.
- LOD triangles (wheel child not counted):

| Car | High | Medium | Low | VeryLow | _hi (very high) |
|---|---|---|---|---|---|
| sultan | 12,641 | 4,611 | 1,748 | 448 | 55,415 |
| blista | 12,490 | 6,087 | 1,912 | 429 | - |
| adder | 14,782 | 6,149 | 1,643 | 351 | 49,433 |
| elegy2 | 14,845 | 5,893 | 1,664 | 522 | - |
| bison | 17,618 | 5,786 | 1,939 | 610 | - |
| comet2 | 15,302 | 6,435 | 2,617 | 441 | - |

- LOD distance in the yft is 9998 for every level: **the real distances are `lodDistances` in vehicles.meta**
  (sultan 15/30/50/100/500/500; comet2 15/30/60/120/500/500).
- Each part holds its LODs in `obj.sz_lods.very_high/high/medium/low/very_low.mesh`; very_high goes to `_hi.yft`
  automatically. `obj.data` **is** the active LOD mesh: assigning it overwrites that LOD.
- Largest geometry (vertex buffer) in a game `_hi`: sultan 5,955, adder 5,039, comet2 5,039 vertices (several cars stop
  at exactly 5,039: Rockstar's exporter splits there). Sollumz does not split; see trap T5.

## 5. Shaders, vertex data, paint, lights, glass

- Shaders seen (comet2): `vehicle_paint1..` (body paint), `vehicle_mesh` (trim, grille), `vehicle_shuts` (door shuts),
  `vehicle_interior2`, `vehicle_vehglass` + `vehicle_vehglass_inner`, `vehicle_tire`, `vehicle_licenseplate`,
  `vehicle_lightsemissive`, `vehicle_dash_emissive` (dials, `script_rt_dials_<car>` is a runtime render target).
  12 to 17 shaders per car.
- **Paint layer** = shader parameter `matDiffuseColor`: (2,1,1) primary colour, (2,2,2) secondary. Sollumz exposes it
  as `mat.sz_paint_layer = "PRIMARY"/"SECONDARY"`.
- UV layers must be named `UVMap 0`, `UVMap 1` (paint shaders read TexCoord1), and glass needs `UVMap 2` too.
- Vertex colour `Color 1` (corner, byte) carries data per shader (comet2 most common values):
  paint (1,1,0,1); interior (1,0,1,1); glass (0.96,0,B,1) with B=1 on border vertices; tyre (1,0,0,1); plate (0.88,1,0,1).
- **Light ID = alpha byte of `Color 1` on `vehicle_lightsemissive`**: headlight_l 1, headlight_r 2, taillight_l 3,
  taillight_r 4, indicator_lf 5, rf 6, lr 7, rr 8, brakelight_l 9, brakelight_r 10, reversinglight_l 12, r 13.
  The lens colour comes from the texture; the game switches each ID on and off.
- Vehicle glass windows (the shatter maps): 5 to 8 per car in the base yft, 0 in `_hi`. Sollumz generates them on NATIVE
  export (PyMateria `VehicleWindow.generate_vehicle_windows`) when a `vehicle_vehglass` material exists and no manual
  window is set. The window bound shape matters, see T3.

## 6. Physics: groups, children, bounds, masses

- Bounds per bone: wheels `sollumz_bound_disc` (radius = tyre radius, length = tyre width), `chassis_dummy` a box,
  everything else `sollumz_bound_geometry`, geometry in bone-local space with `COPY_TRANSFORMS` to the bone.
- Collision material ids: CAR_METAL 116, PHYS_CAR_VOID 142, CAR_GLASS_WEAK 120 / MEDIUM 121 / STRONG 122, DEFAULT 0 (discs).
- **Window bounds are two thin parallel polygons** following the glass outline (comet2 window_lf: 10 vertices, 6
  triangles; windscreen 12 / 8), not a hull.
- The chassis bound is much smaller than the body: it holds 15.5 % (comet2) / 31 % (sultan) of the body vertices,
  because doors, bonnet, boot and bumpers carry their own bounds.
- Masses live in `child_properties.mass`; comet2: chassis 1644.6, dummy 2588.7, bumpers 49.4/62.7, doors 29.1, bonnet
  10.2, boot 12.9, front wheels 29.2, rear 41.1, windows 1.0. Handling `fMass` (COMET 1400) is the driving mass.
- Breakable groups (doors, bonnet, boot, bumpers): strength 100, force transmission 0.25/0.25 on comet2. Body
  deformation itself is a game system driven by `damageMapScale` / `damageOffsetScale` in vehicles.meta.

## 7. Meta

- vehicles.meta entry fields used by a new car: `modelName`, `txdName`, `handlingId`, `gameName`, `vehicleMakeName`,
  `layout` (LAYOUT_LOW for comet2), `lodDistances`, `wheelScale`/`wheelScaleRear` (0.2629), `flags`, `vehicleClass`
  (VC_SPORT), `dashboardType` (VDT_BANSHEE), `plateType`, `wheelType`, `damageMapScale`, plus `txdRelationships`.
- Flags carry layout facts: comet2 has `FLAG_BOOT_IN_FRONT` (rear engine). A front-engine body must drop it.
- A car is police class when vehicles.meta says `VC_EMERGENCY` ; the new car keeps
  VC_SPORT.
- carvariations: colour index rows, `kits` (a donor kit attaches the donor's mod parts: use `0_default_modkit` for a new
  body), `lightSettings`, `sirenSettings`.

## 8. Traps found while building (all measured, all handled in scripts/)

| # | Trap | Evidence | Fix in |
|---|---|---|---|
| T1 | Sollumz `calculate_frag_phys_link_attachments` uses the per-link group index instead of the global one | 29/29 link attachments off by 0.14-1.96 m on sultan round trip | runtime patch `carkit.patch_link_cg()`; after it <= 0.037 m, `link_check.py --tol 0.05` |
| T2 | Vertex group names live on the Mesh since Blender 3.0; swapping a LOD mesh drops the bone name | 27/27 parts exported with no group, PyMateria made 0/4 windows | `car_build.py` names the group on every LOD mesh |
| T3 | Hull-shaped window bounds | 0 windows; with planar two-layer bounds 4/4 | `car_build.window_bound()` |
| T4 | Solidify / inset with even offset on subdivided cap poles | vertices thrown to z 5.17 / 5.9 m | even offset off; shut lines moved by a bounded border pull (`gap_inset`) |
| T5 | One geometry of 15,645 vertices needs a head16 page; a new resource file should not need one | a page-layout check failed | `cwxml_split.py` at 5000 vertices + CodeWalker re-save: the check passes, survey DIFFS 0, link diffs 0 |
| T6 | Arch cutter deeper than the fender punches the bonnet | dents (option A first try), holes (option C) | cutter from x 0.58; `guard_arch_clearance()` refuses such a profile |
| T7 | Smooth shading across rims and shut lines shows white streaks | renders | sharp edges above 48 deg in `finish()` |
| T8 | GtaAssets regex matches archive paths with backslashes; same-name files overwrite each other in one out folder | 0 files with `/`; meta files overwritten | regex in script files, one out folder per archive |
| T9 | Absolute harness thresholds fail game cars (tyre/body overlap in 126/126 steer poses, door overlap 1-4) | calibration runs | `car_harness.py --ref <game car json>` |
| T10 | `mesh.materials.clear()` zeroes every face's material index, and Solidify clamps `material_offset` to the slots that exist | mycar round 1: grille, sills and door inners were all paint although the cage marked them trim | indices restored in `finish()`, four slots added before `solidify()`; `trim_faces` in the manifest |
| T11 | Two overlapping wheel cuts (opening + well) left half a wall standing inside the rear wheels | render of the first detail-set-2 build | one stepped solid per wheel, `cardetail.well_cutter()` |

## 9. What the game will still decide (not provable offline)

Handling feel, real damage deformation, light colours at night, LOD switching distances in motion, audio. These need
an in-game drive after someone has approved the looks (staged install with undo, never straight to a live server).
