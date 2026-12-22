# Universal Bespoke Weapon Sculpting & Multi-Slot Anatomy Craft (sculpt any shape and style from scratch)

> **The most important principle:** the `weapon-forge` skill is **not a fixed preset menu to pick from**; it is a studio-grade toolkit for 3D sculpting, 2D vector pattern drawing and material assembly (**First-Principles Bespoke Sculpting**) covering **all 7 FiveM weapon slots** (`poolcue`, `bottle`, `knife`, `machete`, `bat`, `knuckle`, `revolver`) and **3D `Kill.Prop` Finishers**. It can create every style, from clean street arcade/motorsport/mono with chain tags, gothic chrome-gold with filigree, kawaii puffy plush/bows/cloud-wave edges/pet toys, tri-color mecha/beam swords, black-hole sci-fi, dragon/demon/fox/oni/tiger, crystal butterflies, through lightning and entirely new hybrids

> **Strict Originality Rule:** everything in this document is only engineering principles of shape, proportion and material. **Never copy or put other brands, shop names, other creators' names, logos, watermarks, mascots or copyrighted character names into code, models, textures or documents.** Every set must get a new name and entirely original symbols of our own

---

## 1. Free-sculpting workflow structure (`lib_weapon_craft.py` Full SDK Map)

For every new skin set write a set-specific script at `weapon_<id>/source/build_<id>.py` and import **`scripts/blender/lib_weapon_craft.py`** (no external Python packages needed; uses only `bpy`, `bmesh`, `mathutils`, `numpy`, stdlib in Blender 4.2.3):

```python
import os, sys
sys.path.insert(0, r"<project>\.claude\skills\infrontofx\weapon-forge\scripts\blender")
import lib_weapon_craft as wc
```

### Index of free-assembly tools in `lib_weapon_craft.py`

| Category | Ready tools | Role and return value |
| --- | --- | --- |
| **Accumulator & SDF** | `WeaponForge` (`put`, `put_object`, `put_sdf_smooth`) | Accumulates per-material `BMesh`, pulls pieces from `sculpt-forge` into the skeleton, or fuses organic forms with built-in OpenVDB `VOXEL` Remesh + Smooth + Decimate |
| **CAD base shapes** | `lathe`, `loft`, `blade_loft(..., hollow_grind=0.0)`, `glow_spine_strip`, `molded_box`, `sphere_prim`, `extrude_poly_2d`, `extrude_loops_2d`, `beveled_ring`, `tube_along_path(..., aspect=1.0)`, `helix_points` | Return watertight `BMesh` with normals facing out |
| **Set-repeated hardware** | `puffy_medallion`, `dangling_charm`, `sawback_row`, `rivet_row` | Take `forge` as first argument, place multi-material parts into the model immediately |
| **Commercial clean chassis (PRIMARY)** | **`sculpt_sleek_cue`**, **`sculpt_tactical_knife`**, **`sculpt_sleek_bat`**, **`sculpt_ball_chain_tag`** | Build a straight slim Poolcue (`max_r <= 21 mm`, no lotus head), a modern knife with real finger grooves (`cyber_tanto`/`m9_bowie`/`karambit`/`stiletto_clean`), a clean bat and a metal ball-chain tag |
| **Other slot chassis** | `sculpt_knuckle_chassis`, `sculpt_pistol_chassis`, `sculpt_bottle_vessel` | Take `forge`, build a multi-material frame anatomically correct per `weapon-anatomy.md` and return a `dict` of anchors (`crest_anchor`, `muzzle`, `charm_anchor`, `r_fn`, etc.) to build on freely |
| **Organic & fantasy *(only when the owner clearly orders fantasy/mascot!)* ** | `sculpt_bow_3d`, `sculpt_wing_pair`, `sculpt_horn_pair`, `sculpt_crystal_cluster`, `sculpt_crown_3d`, `sculpt_drip_collar`, `sculpt_tsuka_wrap`, `sculpt_animal_ears`, `sculpt_flame_fin`, `sculpt_chain_links` | **Never stick these on a clean-style Poolcue head until it blooms like a lotus!** Use only when the brief clearly orders magic staff/wings/mascot/dragon |
| **2D graphics engine (`render_vector_decal` & `DecalCanvas`)** | **`render_vector_decal`** (`2048px` TrueType + Vector via Windows `.NET`) + `DecalCanvas` (`gradient_stops`, `checker_band`, `hazard_stripes`, `circuit_traces`, `edge_gleam_fade`, etc.) | Use **`render_vector_decal`** primarily for crisp lettering/stickers (instead of a coarse broken 5×7 font!) and `DecalCanvas` for special SDF patterns |
| **Clean studio PBR materials (`MaterialKit`)** | **`setup_clean_studio`** + **`pbr_clean_ceramic`**, **`pbr_clean_anodized`**, **`pbr_knurled_grip`**, **`pbr_brushed_chrome`**, **`pbr_clean_frost_glass`**, **`pbr_inlay_glow`**, **`pbr_clean_decal`** (plus the older `pbr_metal`/`pbr_quilted_leather`/`satin`/`gloss` set) | Bake `COMBINED` multi-bounce with `setup_clean_studio` so white is pure white, black is deep, chrome shines realistically, with no messy Voronoi specks |
| **Screen frame & export** | `ScreenCanvas` (`vignette`, `cloud_scallop_border`, `save_verified`), `render_showcase`, `render_dual_icons`, `finish_weapon`, `finish_kill_prop` | Checks `center60_max_alpha == 0`, bakes `1024`/`2048` + DXT5 `.dds`, paired `96×96` icons, skeleton + Sollumz tags + `.ydr`/`.ytd` |

---

## 2. Precise millimetre spec, safe grip zones & polygon budgets for all 7 slots + `Kill.Prop`

The figures below match `references/weapon-anatomy.md`, `references/bone-and-memory-safety.md` and the `validate_model.py` pass criteria (`fail=0, warn=0`):

| Weapon slot (`slot`) | Long axis & main direction | Safe X / Y / Z range (mm) | Safe grip zone (`Grip Envelope`) | Target poly budget / ceiling | Required bones |
| --- | --- | --- | --- | --- | --- |
| **`poolcue`** | `+Z` (tip up, butt down) | X,Y: `±22` (clean) / `±27` (general)<br>Z: **`-142 … +695`** *(ceiling `-180…+780`)* | **`Gun_GripR`**: `Z ∈ [-38, +32]` (`Ø 27–32 mm`)<br>**`Gun_GripL`**: `Z ∈ [+355, +465]` at `(X=0, Y=0)` 100% smooth | `6,000–22,000 tris`<br>*(Cap `30,000`)* | 4: `Gun_Root`, `Gun_GripR`, `Gun_Main_Bone`, `Gun_GripL` |
| **`bat`** | `+Z` (head up, knob down) | X,Y: `±35` (head `Ø 62–70 mm`)<br>Z: **`-140 … +670`** *(ceiling `-180…+720`)* | **`Gun_GripR`**: `Z ∈ [-40, +160]` (`Ø 26–30 mm`) centered `(0, 0)` | `6,000–20,000 tris`<br>*(Cap `30,000`)* | 3: `Gun_Root`, `Gun_GripR`, `Gun_Main_Bone` |
| **`bottle`** | `+Z`, edge `+X` (if a knife) | X: `-42 … +36`, Y: `±18` (knife) / `±36` (bottle)<br>Z: **`-52 … +282`** *(ceiling `-65…+310`)* | **`Gun_GripR`**: `Z ∈ [-36, +34]` centered `(0, 0)` (`Ø 26–30 mm`), guard above `Z >= +34` | `5,500–20,000 tris`<br>*(Cap `30,000`)* | 3: `Gun_Root`, `Gun_GripR`, `Gun_Main_Bone` |
| **`knife`** | `+Z`, edge faces `+X`, spine `-X` | X: `-48 … +38`, Y: `±16.5`<br>Z: **`-52 … +238`** *(ceiling `-65…+270`)* | **`Gun_GripR`**: `Z ∈ [-28, +28]` centered `(0, 0)` (`Ø 23–28 mm`), butt ring `Z <= -45` | `4,500–18,000 tris`<br>*(Cap `30,000`)* | 3: `Gun_Root`, `Gun_GripR`, `Gun_Main_Bone` |
| **`machete`** | `+Z`, edge faces `+X`, spine `-X` | X: `-38 … +48`, Y: `±18`<br>Z: **`-46 … +436`** *(ceiling `-60…+490`)* | **`Gun_GripR`**: `Z ∈ [-38, +35]` centered `(0, 0)` (`Ø 26–32 mm`), guard `Z = +36…+68` | `7,000–24,000 tris`<br>*(Cap `30,000`)* | 3: `Gun_Root`, `Gun_GripR`, `Gun_Main_Bone` |
| **`knuckle`** | Flat in the **YZ** plane, thinnest on **X**, long along **Z** | X: **`+11 … +35`** (`18–22 mm thick`)<br>Y: **`-62 … +24`**, Z: **`-66 … +98`** *(ceiling `-75…+120`)* | **Never flip 180°:** smooth palm spine at **`+Y` (`+12…+24 mm`)**, 4 finger holes (`Y ≈ -24`) and striking face/spikes point **`-Y` (`-49…-62 mm`)** | `5,000–18,000 tris`<br>*(Cap `30,000`)* | 3: `Gun_Root`, `Gun_GripR`, `Gun_Main_Bone` |
| **`revolver`** | Muzzle **`+X`**, top **`+Z`**, grip **`-Z`** | X: **`-118 … +244`** (`320–365 mm long`)<br>Y: `±20`, Z: **`-129 … +92`** *(ceiling `-140…+100`)* | The grip must enclose **`Gun_GripR (-94.8, -16.7, -61.4 mm)`**, barrel axis on **`Gun_Muzzle (+246.8, 0, +38.9 mm)`**, slide sights no higher than `Z = +95 mm` | `8,000–25,000 tris`<br>*(Cap `30,000`)* | 10 bones (`Gun_Root` … `Gun_Muzzle`, `Gun_Hammer`) |
| **`Kill.Prop`** | Ground-stuck weapon/emblem/3D black hole | True scene scale `0.4–2.4 m` per concept (origin at ground contact base `Z = 0` for pillars/ground-stuck swords) | Not held in hand: emphasize clear night silhouette and light poly budget | **`150–2,500 tris`**<br>*(Hard Cap **`4,000 tris`**)* | 3 bones (use `finish_kill_prop`, `bake=512`) |

> **Hand-Safe Ergonomic Rule:** never place sharp spikes, raised studs, chain loops or hanging charms within `±38 mm` of `Gun_GripR` or `Z ∈ [+355, +465 mm]` around `Gun_GripL` on `poolcue`. Always put hang tags/bows/charms on the collar above the hand (`Z >= +38 mm`) or below the butt (`Z <= -48 mm`)

---

## 3. 3D surface engineering, fillet radii, Cavity AO & night materials

### 3.1 Edge fillet radii (`Edge Fillet Radii`) and in-game readability distance

Details smaller than **`4.0 mm`** fade or break into moire at far mip levels of a `1024×1024` DXT5 texture, so every part must control scale and rounding per form language:

| Form language / part | Fillet radius (`fillet` / `bevel`) | Segments | `sharp_deg` at `finalize_mesh` | Engineering notes |
| --- | --- | --- | --- | --- |
| **Modular brick (`Brick`)** | `0.55 mm` (`45°` V-chamfer) | `1` | `38°` | Use `gap = 0` so the `1.1 mm` V groove takes AO shadow with no light leak |
| **Metal blade / sword edge / crystal** | `0.8–1.2 mm` + `hollow_grind=0.25–0.42` | `1–2` | `36°–42°` | The `+X` edge must be clearly sharp with a `shinogi` ridge catching gleam lines (`edge_gleam_fade`) |
| **Injection armor / CNC / mecha / gun** | **`1.4–2.4 mm`** (`profile=0.55`) | `2–3` | `42°–48°` | Takes a soft rim highlight under Dual-Softbox without looking like a hard box bar |
| **Vinyl toy / puffy kawaii / mascot** | **`3.0–6.0 mm`** or OpenVDB SDF | `smooth_iters=4–6` | `58°–65°` | No `90°` corners on puffy pieces; use `put_sdf_smooth` or `sculpt-forge` |

### 3.2 Cavity AO and seam groove rules under `emissive.sps`

Because FiveM weapons use `emissive.sps` (no dynamic scene light or shadow), all depth must be baked into the color map `_d.dds` from the start:
1. **Real seam grooves (`Seam Groove`):** leave a step or groove `0.8–1.4 mm` deep between same-color parts (e.g. between collar and shaft, slide and frame, mecha armor plates) so the 2-distance `ShaderNodeAmbientOcclusion` (`15 mm` and `3.8 mm`) in `_studio_rig` draws crisp crevice shadows
2. **Set the AO floor by material brightness:**
   - Dark/satin/metal/carbon/lacquer materials (`satin`, `rubber`, `metal`, `carbon`, `damascus_steel`, `quilted_grip`, `velvet_lacquer`): AO floor `0.42–0.50` for clear depth separation
   - Pastel/pearl/glass/crystal materials (`crystal`, `pearl_iridescent`, `glass_shell`): raise AO floor to **`0.68–0.72`** so pearl white or light pink does not turn dull grey
   - Glow lines (`emissive_core`, `obsidian_veins` cracks): **never multiply AO over them**; composite after AO so the energy core stays crisp against dark crevices
3. **Night color rule `70 / 20 / 10`:** main body holds the silhouette `~70%`, secondary zone color `~20%`, glow points `5–10%` recessed in grooves or dark frames (not all bright white, which drowns detail under Bloom)

### 3.3 Guide to all 14 `MaterialKit` types (front-back symmetric `abs(N.y)`)

| `MaterialKit` method | Surface look after `EMIT` bake | Suits which style |
| --- | --- | --- |
| `satin(key, col_hex)` | Smooth satin plastic/ceramic without specks | Street-Arcade, Mecha Armor, Cozy Pet, Clean Sci-Fi |
| `gloss(key, col_hex)` | Wet-look vinyl/tile with crisp specular | Kawaii Plush/Candy, Classic Toy, bows/mascots |
| `rubber(key, col_hex)` | Matte grip rubber with no glare | `Gun_GripR` / `Gun_GripL` grips, anti-slip pads |
| `metal(key, col_hex, floor)` | Chrome/gold/gunmetal with twin reflection bands | Gothic Chrome, collars, loops, chains, guards |
| `carbon(key, dark, sheen)` | Woven carbon fiber with diagonal sheen | Motorsport, Mono Street, Tactical Pistol |
| `crystal(key, col_a, col_b)` | Iridescent gradient glass crystal with bright edges | Crystal Butterfly, Frost/Prism Blade |
| `emissive_core(key, core, edge, boost)` | White-core energy with glowing colored edge | Mecha beam swords, sights, glowing blood grooves, black holes |
| `image_panel(key, img_path, mapping, ...)` | Projects `DecalCanvas` onto a cylinder (`cyl`) or plane (`planar_xz`) with `flip_back=True` | Stickers, checkers, tiger stripes, PCB circuits, engravings, anodized blades |
| **`pearl_iridescent(key, a, b, c)`** | 3-shade pearl/holographic pastel iridescence | Pastel Jewel, Fairy/Butterfly, Kawaii Luxury |
| **`damascus_steel(key, dark, bright)`** | Folded damascus wave steel with glossy sharp edge | Mythic Katana, Oni/Dragon Blade, Luxury Tactical |
| **`quilted_grip(key, col, stitch)`** | 3D puffy diamond-quilted stitched leather + seam grooves | Luxury Gothic Grip, Royal Chrome, Velvet Venom |
| **`obsidian_veins(key, stone, vein, core)`** | Glossy black volcanic rock cracked with glowing lava/energy veins | Demon/Oni/Dragon, Singularity, Volcanic Blade |
| **`velvet_lacquer(key, col, deep, coat)`** | Deep wet piano lacquer with clear coat and crisp specular | Festival Lantern, Oni Black-Gold, Velvet Luxury |
| **`glass_shell(key, tint, edge, inner)`** | Clear glass/acrylic simulating Fresnel edge thickness, safe with `emissive.sps` | Bottle/Potion Vessel, Crystal Dome, Hologram Shell |

### 3.4 UV proportion correction for `DecalCanvas` (`aspect_v`)

Every drawing function on `DecalCanvas` uses UV coordinates `[0..1] × [0..1]`. If a 3D piece is taller than wide, always pass **`aspect_v = physical_height_V / physical_width_U`** so circles, stars, engravings, petals, rivets and `45°` circuit lines do not stretch into ellipses:
- `Poolcue` shaft sleeve (`Ø 30 mm` → circumference `0.094 m`, height `0.50 m`): `aspect_v ≈ 5.3`
- `Bottle`/`Knife` blade (width `0.036 m`, height `0.21 m`): `aspect_v ≈ 5.8`
- `Machete` spine plate (width `0.068 m`, height `0.38 m`): `aspect_v ≈ 5.6`
- `Revolver` slide side (width `0.28 m`, height `0.048 m`): `aspect_v ≈ 0.17` (horizontal, wider than tall!)
- Always print over with `MaterialKit.image_panel(..., mapping="planar_xz", flip_back=True)` so lettering is not mirrored left-right on the `+Y` side

---

## 4. Composable blueprints for all 7 weapon slots (`7-Slot Composable Blueprints`)

> The examples below are **free-assembly base frames** that pass `validate_model.py` (`fail=0, warn=0`) in every slot. Change equations, stack `sculpt_*` pieces, swap `DecalCanvas` patterns and `MaterialKit` materials without limit

### 4.1 `Poolcue` (`Z ∈ [-0.140, +0.695]`): slim clean cue or fantasy staff/spear
- **Clean line (`max_r <= 0.022 m`):** tapered `lathe` shaft `r: 0.0175 → 0.0125` + smooth grip rubber sleeves over `Gun_GripR [-0.038..+0.032]` and `Gun_GripL [+0.355..+0.465]` + 3 collars + flush `puffy_medallion` at `Z = +0.085` + `dangling_charm` (or `sculpt_chain_links`) clear of the palm zone + `DecalCanvas` (`mapping="cyl"`, `v_range=(0.08, 0.64)`).
- **Fantasy/mascot/gothic line:** add `sculpt_crown_3d` / `sculpt_wing_pair` / `sculpt_crystal_cluster` / `sculpt_horn_pair` at the tip `Z = +0.62..+0.72` and spiral-wrap with `sculpt_chain_links(wc.helix_points(0.11, 0.34, 0.0185, turns=2.5))` or `sculpt_drip_collar` above the collar (always leave `Gun_GripL` clear!).

### 4.2 `Bat` (`Z ∈ [-0.140, +0.670]`): baseball bat / mecha baton / puffy scepter
- Turn the body with `lathe` from the butt knob `r=0.022 (Z=-0.14)` → tapered grip `r=0.0135 (Z=-0.12..+0.08)` → smoothly swelling barrel `r=0.033 (Z=+0.34..+0.64)` → rounded end `Z=+0.67`
- Add identity over `Z = +0.16..+0.62` (clear of the hand): barbed wire/chain `sculpt_chain_links`, slime drips `sculpt_drip_collar`, flame fins `sculpt_flame_fin`, armor plates `rivet_seam_plate`, or `tiger_stripes` / `filigree_scroll` patterns (`mapping="cyl"`, `aspect_v ≈ 2.6`).

### 4.3 `Bottle` (`Z ∈ [-0.052, +0.282]`): 3 frames to choose: designer knife, glass bottle/flask, or mini scepter
- **Type A (glass bottle / flask / potion / broken bottle):** call 1 line then build on it:
  ```python
  anc = wc.sculpt_bottle_vessel(forge, style="classic", # or "flask", "potion", "jagged"
                                body_mat="body", glass_mat="glass", grip_mat="grip", trim_mat="chrome")
  forge.put(wc.sculpt_drip_collar(radius=anc["body_r"], max_drop=0.055, r_fn=anc["r_fn"]),
            "accent", wc.xform((0, 0, anc["belly_z"] + 0.04)))
  ```
- **Type B (short tactical knife / cloud-wave blade / short wakizashi):** grip `Z ∈ [-0.050, +0.032]` at `(0, 0)` + `blade_loft(0.038, 0.280, shape_fn, hollow_grind=0.30)` + `glow_spine_strip(..., placement="edge")` + `puffy_medallion` at the blade root (`Z = 0.045`).
- **Type C (sweet/fantasy mini scepter):** smooth grip to `Z = +0.16` + `beveled_ring` at `Z = +0.215` + `sculpt_wing_pair("angel"|"butterfly")` + `sculpt_bow_3d` at the scepter neck `Z = +0.155`.

### 4.4 `Knife` (`Z ∈ [-0.052, +0.238]`): karambit / clean pocket knife / crystal kris
- Finger-groove grip centered `(0, 0)` over `Z ∈ [-0.032, +0.028]` + finger ring `beveled_ring(0.017, 0.0115, 0.0045, plane="XZ")` at `Z = -0.048` + blade `blade_loft(0.032, 0.236, shape_fn, hollow_grind=0.35)`
- For a curved karambit: shift `x_sp, x_mid, x_ed` into a crescent with `x_shift = 0.032 * (t ** 1.7)` (never tilt the grip span `Z ∈ [-0.020, +0.028]` off `(0, 0)`!).

### 4.5 `Machete` (`Z ∈ [-0.046, +0.436]`): katana / cleaver / mecha beam sword / demon sword
- Oval grip `(rx=0.0135, ry=0.0105)` over `Z ∈ [-0.044, +0.036]` with genuine Japanese cord wrap via `wc.sculpt_tsuka_wrap(-0.040, 0.032, rx=0.0135, ry=0.0105, diamonds=5)`
- Guard (`tsuba` / guard) at `Z = +0.036..+0.052`: `extrude_poly_2d` or `sculpt_wing_pair` + `sculpt_horn_pair`
- Blade `blade_loft(0.048, 0.434, shape_fn, steps=52, fuller_depth=0.0012, hollow_grind=0.32)` + energy line `glow_spine_strip(0.048, 0.434, shape_fn, placement="spine"|"fuller"|"edge")` + saw teeth `sawback_row` or flame fin `sculpt_flame_fin`.

### 4.6 `Knuckle` (`X ∈ [+0.011, +0.035], Y ∈ [-0.062, +0.024], Z ∈ [-0.066, +0.098]`): 4-ring knuckle, 100% correct orientation
```python
anc = wc.sculpt_knuckle_chassis(forge, style="tactical", # or "luxury", "kawaii", "blade"
                                strike_studs="pyramid",  # or "cone", "dome", "blade", "none"
                                body_mat="primary", trim_mat="chrome", grip_mat="grip",
                                accent_mat="accent", glow_mat="glow")
# add signature pieces on the striking face (-Y) or on the spine (never spikes on the palm side +Y!)
forge.put(wc.sculpt_flame_fin(length=0.095, height=0.018, plane="YZ"),
          "glow", wc.xform((anc["x_center"], anc["strike_y"] + 0.002, -0.042)))
wc.dangling_charm(forge, anc["charm_anchor"], wc.molded_box(0.004, 0.011, 0.016, 0.001), tilt_deg=0.0)
```

### 4.7 `Revolver` (`X ∈ [-0.118, +0.244], Y ∈ [-0.020, +0.020], Z ∈ [-0.129, +0.092]`): tactical pistol / revolver / sci-fi gun
```python
anc = wc.sculpt_pistol_chassis(forge, style="tactical", # or "revolver", "scifi", "luxury"
                               has_optic=True, has_rail=True, has_comp=True,
                               body_mat="slide_decal", frame_mat="frame", metal_mat="chrome",
                               grip_mat="grip", accent_mat="accent", glow_mat="glow")
# decorate the slide side (do not block the sights, keep the top at Z <= 0.098 m!)
forge.put(wc.sculpt_wing_pair(span=0.036, chord=0.018, thickness=0.0038, style="mecha", gap=0.011),
          "accent", wc.xform((0.035, 0.0, anc["slide_top_z"] - 0.012), (0, 0, 90)))
wc.dangling_charm(forge, anc["charm_anchor"], wc.sphere_prim(0.006), chain_beads=3, tilt_deg=-15.0)
```

---

## 5. Sculpting guide for the 7 commercial visual domains (`7 Major Commercial Visual Domains`)

Use the recipes below as a **library of freely mixable parts** (cross domains without limit, e.g. gothic + mecha, tiger + motorsport, or crystal + black hole):

### Domain 1: Clean Street / Arcade / Motorsport / Mono + Hangtag
- **Silhouette:** tight and true to life (`Poolcue r <= 0.022 m`, `Bottle` armor-spine knife `bolster <= 0.044 m`), `1.4–2.4 mm` rounded cast edges everywhere
- **3D signature:** one `puffy_medallion` repeated on every slot + `sawback_row` saw spine + `dangling_charm` (hand-safe metal ball-chain tag) + `rivet_row`
- **2D graphics (`DecalCanvas`):** `edge_gleam_fade` (anodized gradient blade with brush pattern and crisp gleam lines), `checker_band` (Motorsport), `hazard_stripes`, `halftone_band`, `micro_barcode`, `graffiti_drips` (street paint drips), short crisp `text` no more than 4 characters
- **Materials (`MaterialKit`):** `satin` (no noise specks), `rubber`, `carbon`, `metal`, `image_panel(..., flip_back=True)`

### Domain 2: Luxury Gothic Chrome & Gold Filigree
- **Silhouette:** elegant and sharp with arches, flared crosses, real diagonally wrapped chains and pointed crowns
- **3D signature:** `sculpt_wing_pair(style="angel"|"bat")`, `sculpt_crown_3d(style="gothic"|"royal")`, `sculpt_chain_links(helix_points(...))` (truly interlocked 3D oval links), `extrude_loops_2d` (openwork cross guard)
- **2D graphics (`DecalCanvas`):** `filigree_scroll(..., shadow_hex="#0c0c10")` draws symmetric antique engraving with carved groove shadows
- **Materials (`MaterialKit`):** `metal` (bright chrome `#e8ecf4` or champagne gold `#e2b85c`) + **`quilted_grip`** (diamond quilted grip) + **`velvet_lacquer`** (gloss black or deep burgundy) + `emissive_core` dotted only at the core

### Domain 3: Kawaii Plush / Mascot / Candy / Cozy Pet + `sculpt-forge` OpenVDB SDF
- **Silhouette:** puffy rounded with no sharp corners (`fillet 3–6 mm`), cloud-wave blade edge in `blade_loft`:
  `x_ed = base_ed + 0.0038 * abs(math.sin(t * 5.0 * math.pi))`
- **3D signature:** `sculpt_bow_3d(puffy=0.72, return_parts=True)` (3D hollow puffy loop bow + separately colored knot), `sculpt_animal_ears(style="cat"|"bunny"|"bear", return_parts=True)` (separate outer-inner pink ears), `sculpt_drip_collar` (icing/cream drips), `sculpt_bottle_vessel(style="potion")` (milk bottle/sweet potion)
- **Materials (`MaterialKit`):** sweet vinyl `gloss`, soft doll-style `satin` (Cozy Pet warm cream-tan-brown), **`pearl_iridescent`**, **`glass_shell`** (AO floor `>= 0.68` so pastels do not go dull!)
- **2-level organic workflow (OpenVDB SDF):**
  1. **Fuse within one script (`forge.put_sdf_smooth`):** combine several `sphere_prim` + `tube_along_path` + `sculpt_animal_ears` pieces into `forge.put_sdf_smooth(bms, "plush", voxel_size=0.0012, smooth_iters=4, target_tris=2000)` to melt joints into a smooth puffy mass like a vinyl figure
  2. **Sculpt full chibi mascots / 3D puffy letters at master level with `sculpt-forge`:**
     - Sculpt the hero piece with `SculptBuilder` in the `sculpt-forge` skill (OpenVDB SDF → Decimate → Triangulate → **Transfer Normals from High-Poly as the last step!** save the `.blend` with Blender 4.2.3 CLI only)
     - Load that object into `build_<id>.py` with `bpy.data.libraries.load(...)` and attach it to the weapon with **`forge.put_object(obj, mat_key, mat=wc.xform(...))`** (never run smooth/subsurf/decimate again after transferring normals, and keep the mascot poly budget `1,500–4,500 tris`)

### Domain 4: Mecha Tricolor & Sci-Fi Singularity
- **Silhouette:** clearly diagonal-cut sharp armor plates with armor grooves (`0.8–1.2 mm`), double-edged beam/energy swords (`blade_loft(..., double_edge=True, hollow_grind=0.38)`) + heat vents
- **3D signature:** `sculpt_wing_pair(style="mecha")`, `glow_spine_strip(..., placement="center"|"edge")`, `sculpt_pistol_chassis(style="scifi", has_optic=True)`, layered armor `molded_box`, `rivet_row`
- **2D graphics (`DecalCanvas`):** `rivet_seam_plate` (riveted armor plate with gleaming edge), `circuit_traces` (PCB lines at `0°/45°/90°` + glowing via dots), `grid_lines`, `micro_barcode`, `text` unit codes (`UNIT-01`, `MK-4`)
- **Materials (`MaterialKit`):** ceramic white `satin("#f4f6fa")` + tri-color primaries (`#1c54d8`, `#e0282e`, `#ffd028`) or Sci-Fi Singularity (`obsidian_veins` black-purple-cyan + `emissive_core`) + `carbon`

### Domain 5: Mythic Beast (Dragon / Demon / Kitsune / Oni / Tiger)
- **Silhouette:** curved katana (`x_shift = -0.018 * (t ** 2.1)`), broken fang edges, dragon spear, or demon-jaw knuckle
- **3D signature:** `sculpt_horn_pair(style="oni"|"dragon"|"ram")` (segmented horns or branching dragon antlers), **`sculpt_tsuka_wrap`** (a real Japanese diamond wrap woven alternately over-under!), `sculpt_flame_fin` (flame fins on spine/guard), `sculpt_animal_ears(style="fox")` (kitsune ears), `sculpt_chain_links`
- **2D graphics (`DecalCanvas`):** **`tiger_stripes`** (flowing pointed tiger stripes with a gold center line), **`petal_scatter`** (notched sakura petals), `wave_stripes`
- **Materials (`MaterialKit`):** **`damascus_steel`** (folded water-pattern steel blade), **`obsidian_veins`** (black rock cracked with lava/fire), **`velvet_lacquer`** (black-oxblood lacquer), antique gold `metal`, `emissive_core`

### Domain 6: Crystal Butterfly & Sky-Lightning Elemental
- **Silhouette:** faceted blade (`double_edge=True, hollow_grind=0.45`) or slim cue with a lightning line running along the shaft
- **3D signature:** **`sculpt_crystal_cluster`** (cluster of asymmetric slant-tipped hexagonal prisms), `sculpt_wing_pair(style="butterfly")`, `tube_along_path` zigzag lightning wrapping the shaft, `glow_spine_strip(..., placement="fuller")`
- **2D graphics (`DecalCanvas`):** `lightning_veins` (white-core blue-edge lightning branches), `edge_gleam_fade` rainbow prism shades, `star` 4–8 point stars
- **Materials (`MaterialKit`):** `crystal`, **`pearl_iridescent`**, **`glass_shell`**, silver-gold `metal`, `emissive_core` (`boost=1.30`)

### Domain 7: 3D `Kill.Prop` Finishers (`150–2,500 tris`, Hard Cap `<= 4,000 tris`)
Use `wc.finish_kill_prop(forge, mats, "w_fx_<id>_finisher", out_dir, ydr_dir=stream_dir, bake=512)` to sculpt the 3D object accompanying the kill effect (consistent with the `Kill.Prop` structure in `references/vfx-weapon-field-study.md` and the memory ceiling in `references/bone-and-memory-safety.md`):
- **Giant ground-stuck sword (`sword_drop`):** `blade_loft(0.0, 1.45, ..., steps=20, double_edge=True, hollow_grind=0.35)` + guard `sculpt_wing_pair(span=0.32, layers=1, feathers=4)` + `lathe` grip + `glow_spine_strip` (total `~1,400 tris`, tip planted at `Z=0`)
- **Singularity black hole (`black_hole`):** pitch black core `sphere_prim(0.32, seg_u=20, seg_v=14)` (`satin("#040408")`) + `beveled_ring` tilted on 2–3 planes (`emissive_core` cyan-purple) + swirl disc (total `~1,200 tris`)
- **Gothic chrome cross (`chrome_cross`):** flared cross `extrude_poly_2d` `1.6 m` tall + diagonally wrapped `sculpt_chain_links` (reduce `seg=10, tube_seg=5` to keep it light) + glow core (total `~1,800 tris`)
- **Winged emblem / giant crystal (`winged_emblem`):** `sculpt_crystal_cluster(count=5, main_height=1.1, base_r=0.22)` + `sculpt_wing_pair(span=0.65, layers=1)` (total `~1,600 tris`)
- **Paired Lua rule:** every `Kill.Prop` must have a self-delete lifetime (`DeleteEntity`), call `SetModelAsNoLongerNeeded` immediately after creation, and be limited to no more than `12` at once (see `references/bone-and-memory-safety.md`)

---

## 6. Acceptance gate and iron rules before delivery (`Mandatory Pre-Ship Gate`)

1. **Look from every angle before export:** run `--preview` → open and check `render_showcase(..., yaw_deg=0)` and `yaw_deg=55` (3/4 view) + the `DecalCanvas` sheet + the baked texture `_d.png` + paired `96×96` icons (never pass work on numbers alone!)
2. **100% 3D and binary structure check:**
   - `scripts/blender/validate_model.py` → **`RESULT fail=0`** (and no unexplained WARN)
   - `scripts/inspect-ydr.ps1 -Path <file.ydr> -Slot <slot>` → **`RESULT fail=0`** for both the main file and `_hi.ydr`
   - Purge orphan datablocks in Blender (`orphans_purge`) and save the `.blend` with **Blender 4.2.3** only
3. **Connect VFX and screen edge fully:** design `.ypt` Hold/Hit/Kill per the latest guide in `references/particles.md` (check with `ptfx.ps1 lint` until `RESULT ok`, `0 errors / 0 warnings`) and `1920×1080` screen edges via `ScreenCanvas.save_verified` or `render_clean_screens.py` (see `references/screen-sound.md`), which guarantees `center60_max_alpha == 0`
4. **Hardware constraint on this machine:** always run Blender with **`-t 10`**, no more than 3 processes at once (recommended 1 at a time sequentially to prevent the machine shutting down)
5. **100% originality:** recheck that not a single other brand/creator name/copyrighted character remains in any file name, model, texture or code
