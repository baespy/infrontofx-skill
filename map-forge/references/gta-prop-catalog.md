# Native GTA V Vanilla Prop Catalog (Verified from 12 Production Maps)

Placing genuine GTA V props in `.ymap` gives a map **realistic leaves, wind, lamps that turn on automatically at night, and 0 MB extra VRAM**. Every entry below was decoded from Joaat hashes in the real `.ymap` of all 12 production maps

## 1. Standing trees (`v_trees`)

Sizes are crown width x height in metres, read from the game files on 2026-12-31 (earlier sizes here were estimates, some 3 times too small). Use the crown for spacing: `clean-yards.md`.

| Model name | Look and rough size | Suits zone | Frequency in real work |
| --- | --- | --- | --- |
| `prop_tree_birch_03` / `prop_tree_birch_03b` / `prop_tree_birch_04` | airy green-leaf birch, clean white trunk; `03` 5 x 8, `03b` 5.4 x 6.2, `04` **10.6 x 12.9** | **star of Sky AFK / Lobby / Park / Campus** (bright, easy on the eyes, does not block views) | very high (used in 7/12 maps) |
| `prop_tree_cedar_s_04` / `prop_tree_cedar_s_06` / `prop_tree_cedar_s_01` | pretty conical cedar; `s_06` **2 x 6.4** (smallest), `s_01` 5 x 10.5, `s_04` 4 x 17.8 (1.2 of it below the origin) | AFK island edges, European gardens, Roman plazas | very high (used in 6/12 maps) |
| `prop_tree_olive_cr2` / `prop_tree_olive_01` | wide-canopy olive, **18 x 17**: a large tree, one per yard | marble plazas, garden pavilions, courtyards | high (used in AFK/Lobby/Airdrop) |
| `prop_tree_lficus_02` / `prop_tree_lficus_03` / `prop_tree_lficus_06` | dense round ficus; `03` 8 x 9.5, `06` 13.6 x 15.5, `02` **18 x 16.6** | parking lots, city roadsides, lobbies | high (used in Garage/Lobby) |
| `prop_palm_sm_01a` / `prop_palm_huge_01a` | short palm 6 x 7.7 / tall palm 7.5 x **48** | casinos, resorts, seaside/summer plazas | medium–high |
| `prop_tree_jacada_01` / `prop_tree_eng_oak_01` | purple-flowering tree (Jacaranda) 14.5 x 14.3 / large oak 16.6 x 17.5 | garden centerpiece, beside schools/parks | accent |

## 2. Shrubs, flowers and landscaping plants (`v_bush` / `h4_prop_h4_bush`)

| Model name | Look | Suits | Note `ityp` |
| --- | --- | --- | --- |
| `prop_bush_neat_02` / `06` / `07` | trimmed bush, solid base; `02` is a 1.4 wide, **2.7 tall** column, `06` 3.6 x 2.3, `07` 3.8 x 2.7: none is low | planter edges, beside stairs, around pavilions, flat lawn | `v_bush` (Base game) |
| `prop_bush_neat_04` / `05` | hillside bush, **open base** | only on soil mounds/slopes (on flat grass it shows a floating shadow and looks tilted; use `prop_bush_med_02` / `prop_bush_neat_02` + ferns instead) | `v_bush` (Base game) |
| `prop_bush_med_01` / `02` / `03` / `05` / `06` / `07` | medium natural bush, nicely fluffy | cluster at garden corners, tree bases | `v_bush` (Base game) |
| `prop_bush_lrg_01` / `01b` / `01c` / `02` / `02b` / `03` | large thick bush for screening edges/backdrops | outer plaza, forest/Outpost | `v_bush` (Base game) |
| `prop_plant_fern_01a` / `01b` / `02a` / `02b` / `02c` | garden fern; placing it against a trunk base adds depth instantly | birch/ficus bases, fountain edges | `v_bush` |
| `prop_plant_cane_01a` / `01b` / `02a` / `02b` | bamboo/ornamental cane in rows | garden screens, Roman/Asian plazas | `v_bush` |
| `prop_plant_paradise` / `prop_plant_flower_01` / `02` / `03` | tropical flowers (Bird of Paradise) & flower clumps | beside walkways, planters in front of shops/schools | `v_bush` |
| `prop_plant_group_01` / `02` / `05c` / `prop_plant_palm_01a` / `01b` / `01c` | mixed ornamental clumps and dwarf palms | filling large soil planters | `v_bush` |
| `prop_veg_grass_01_b` / `prop_grass_dry_03` | green grass tuft / natural dry grass | beside rocks, Rebel/nature zones | `v_bush` |
| `h4_prop_bush_bgnvla_med_01` / `h4_prop_bush_bgnvla_lrg_01` | **vivid pink-magenta bougainvillea bush** (very pretty!) | pastel gardens, floating AFK, schools | **Cayo Perico DLC** (see warning below) |
| `h4_prop_bush_olndr_white_lrg` | **large white-flowered oleander bush** | luxury gardens, marble plazas, cream-toned schools | **Cayo Perico DLC** (see warning below) |

> [!IMPORTANT]
> **`h4_*` caution (Cayo Perico DLC):** props starting with `h4_` (e.g. `h4_prop_bush_bgnvla_med_01`, `h4_prop_bush_olndr_white_lrg`) need a server on game build >= `2189` (Cayo Perico) and their real `.ytyp` in `_manifest.ymf`: `h4_prop_h4_ground_cover` for the bougainvillea, `h4_prop_h4_trees` for the white oleander (read from the game files) (servers on newer builds `2699`/`2802`/`2944`/`3095` work directly). For a 100% guarantee on every build without DLC use `prop_bush_*`, `prop_plant_flower_*`, `prop_plant_paradise` from `v_bush`

## 3. Genuine GTA V lamps and lamp posts (turn on automatically at night!)

| Model name | Look | Real use |
| --- | --- | --- |
| `prop_streetlight_11c` | **classic black garden lamp post** (most popular #1 for AFK/Park!) | place along walkways every 10–14 m, equal steps, for automatic night light (the game: 11.5 / 13.5 / 15.6 m, quarter / middle / quarter) |
| `prop_streetlight_11a` / `11b` / `09` | tall garden/public plaza lamp post | wide plazas, garages, front-of-building gardens |
| `prop_streetlight_01b` / `03` | standard city street lamp post | roads around town, garages |
| `prop_wall_light_15a` / `03a` / `05c` / `08a` / `01a` | **wall lamp/pavilion post lamp** | on pavilion posts, entrance walls, around buildings |
| `prop_ind_light_03c` / `03b` / `02b` / `01a` / `01b` | spotlight/factory lamp | lighting wide plazas, Warzone, Hangar, under awnings |

## 4. Plaza, park and garage furniture

| Category | Field-tested names |
| --- | --- |
| **Benches & tables** | `prop_bench_06` (most popular #1 for AFK/Lobby!), `prop_bench_01a`, `prop_bench_02`, `prop_bench_07`, `prop_table_01`, `prop_picnictable_01`, `prop_chair_01b`, `prop_parasol_05` |
| **Bins & amenities** | `prop_bin_01a`, `prop_bin_05a`, `prop_phonebox_03`, `prop_busstop_02`, `prop_postbox_01a`, `prop_news_disp_02a` |
| **Bollards, fences, barriers** | `prop_bollard_01a`, `prop_bollard_02b`, `prop_bollard_03a`, `prop_bollard_04`, `prop_fnclink_01c`, `prop_fnclink_02b`, `prop_fnclink_04c`, `prop_fncwood_09c`, `prop_fncwood_09d`, `prop_barier_conc_02a`, `prop_barier_conc_05a`, `prop_barrier_wat_01a` |
| **Rocks & nature** | `prop_rock_1_a`, `prop_rock_1_b`, `prop_rock_1_c`, `prop_rock_1_d`, `prop_rock_1_f`, `prop_rock_5_a..d` |
| **Building services (Garage/Hospital)** | `prop_aircon_m_02`, `prop_aircon_l_03`, `prop_aircon_s_05a`, `prop_roofvent_16a`, `prop_solarpanel_03`, `prop_elecbox_05a`, `prop_cctv_cam_07a`, `prop_dumpster_02a`, `prop_sign_road_03e`, `prop_sign_road_05a` |

## 5. Z placement rules and `_manifest.ymf`

- **Sinking tree/shrub bases (Z-Seating):** GTA V trees (`prop_tree_*`) and shrubs (`prop_bush_*`) often have roots or bottom edges floating slightly on a flat planter; press `z` down **`-0.08m` to `-0.18m`** below the planter soil so roots do not float. Benches (`prop_bench_*`) and lamp posts (`prop_streetlight_*`) sit at `z = 0.00m` flush with the floor. On flat lawns sinking shrubs and ferns `-0.05m` is enough
- **Check by raycast, not by eye:** shoot `.ybn` under every entity (`scripts/blender/probe_floor.py --ymap`); must give `NO_FLOOR = 0`, `REAL_FLOAT = 0`. A pot straddling a stair step once sank `-210mm`; move it out onto flat floor
- **Do not block the warp point:** lamp posts/pot pairs in front of the warp plaza block the player's first view; move them along the plaza edge and keep the entrance open
- **Variety (Organic Placement):** randomize `yaw_deg` (`0–360°`) and mix 2–3 species in one planter (e.g. 1 birch + 2 trimmed bushes + 2 ferns at the base); turn the trees of a row differently, but keep one kind and equal steps in it (`clean-yards.md`)
- **Declaring `itypDepArray` in `_manifest.ymf`:**
  - Always list the map's custom `.ytyp` first
  - Followed by the vanilla `.ytyp` of props actually used, e.g. `v_trees`, `v_bush`, `v_rooftop`, `v_fences`, `v_rubbish`, `v_traffic_lights` (street and garden lamps), `h4_prop_h4_ground_cover` / `h4_prop_h4_trees` (if `h4_*` is present)
  - `export_map.py` reads field `"vanilla_ytyps"` from `map-spec.json` and writes `_manifest.ymf` automatically

## 6. Real radius table against shrubs poking past planter edges & 4-seat café table recipe (Verified from GTA V RPFs)

- **Banned in narrow planters (BANNED: real radius 8–11m, will certainly poke past the planter edge!):** `prop_plant_flower_01`, `prop_plant_flower_02`, `prop_plant_flower_03` (`R = 8.3m`), `prop_plant_group_01` (`R = 11.0m`)
- **Safe to use (Zero-Overhang Compact Palette):**
  - tiny flower clumps (`R = 0.48m`): `prop_plant_fern_01a` (cream), `prop_plant_fern_01b` (sakura pink), `prop_plant_01b` (pastel blue)
  - medium bushes (`R = 0.79–1.19m`): `prop_plant_fern_02a` (`0.79m`), `prop_bush_med_02` (`0.80m`), `prop_bush_neat_02` (`0.83m` trimmed shape), `prop_cs_plant_01` (`1.02m` lavender flowers), `prop_bush_med_01` (`1.19m`)
  - wide bushes (`R = 1.58–1.83m`, only in the center of planters `>= 2.2m` from the edge): `prop_bush_neat_04`, `prop_bush_neat_05` (pink rose, open base: sink the stem into planter soil, never on flat grass)
- **Café parasol table recipe without chairs overlapping the table:** `prop_table_para_comb_04` (table top radius `1.118m`) + `4× prop_chair_04a` (half depth `0.295m`) placed at radius **`r = 1.48m`** angles `45°/135°/225°/315°` with **`yaw = (ang_deg - 90) % 360`** so every chair faces the table exactly `6.7cm` from its edge!
