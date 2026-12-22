# Poly Haven CC0: PBR textures and preview HDRIs for map-forge

Pull free CC0 PBR textures from Poly Haven for **World-Scale Tiled PBR** map surfaces (`normal_spec.sps`) with `scripts/blender/fetch_polyhaven.py`, which runs on Blender 4.2.3's own Python (pure stdlib `urllib`: no add-on, no second MCP, no sockets opened). License, ToS terms and every number in this file were checked against the live API and website on **2026-11-24**.

## 1. What Poly Haven is and which parts map-forge uses

- A free library of HDRIs, textures and 3D models. Every item is **CC0**, made by people, no generative AI (per the site's `llms.txt`).
- Public API at `https://api.polyhaven.com`: no key, no signup. Actual files are served from `https://dl.polyhaven.org`.
- As of 2026-11-24 there are **871 sets** of textures; **634 sets** of them have a real size of 1.5–4 m (short side ≥ 1.5 m and long side ≤ 4 m), and **349 sets** of this group have `surface_use` set to `floor`, `paving` or `ground`.
- map-forge uses only 2 things: **PBR textures** (shipped into the Shared `.ytd`) and **HDRIs** (preview lighting in Blender only). The script refuses 3D models, because map-forge decorates with genuine GTA V props per golden rule 1.

| Endpoint | What the script uses it for | Script cache |
| --- | --- | --- |
| `/assets?type=textures` (+ `category`, attribute) | full asset list + metadata in one call | 12 h |
| `/search?q=...&t=textures` | semantic + keyword search (the API says any language works), sorted by relevance | 12 h |
| `/taxonomy/textures`, `/taxonomy/hdris` | category tree and filterable values of each attribute | 12 h |
| `/info/<id>` | real size (`dimensions` in mm), category, authors | fetched live every time |
| `/files/<id>` | URL, file size, md5 per map, resolution and format | fetched live every time |

## 2. Asset license and API terms (checked live 2026-11-24)

### 2.1 The assets are CC0 (page `https://polyhaven.com/license`)

- Every asset is CC0, equivalent to public domain even in countries whose law does not support public domain.
- **Usable for any purpose, including commercial** (servers with revenue or donations are fine).
- **No credit required** (they just appreciate it). Redistribution is allowed, including inside our work and inside sold products, so embedding into the `.ytd` of a distributed or sold map is fine.
- Request (optional): if you benefit financially or use it often, consider supporting via Patreon.
- Caution: the logo, text and sample images on the site (asset example renders) are **not** CC0 (Website ToS section 4). Only the downloaded asset files are usable.

### 2.2 API Terms of Service (`ToS.md` in repo `Poly-Haven/Public-API`, same link as the `terms-of-service` header the API returns)

| Section | Gist | What the script does |
| --- | --- | --- |
| 2.1–2.3 | API free for everyone for any purpose, including commercial and revenue; never charges money, licences or keys | no key, no account |
| 2.4 | every call **must** send a unique User-Agent or Referer matching the software name, so they can group requests of one app | sends `map-forge-fetch-polyhaven/1.0` on every request, including file downloads; no person name, email, server name, machine name or repo URL, and no flag to change it |
| 2.5 | credit required **only** when the live API is used to show content to users: a label, menu or button naming Poly Haven, or the text "Powered by Poly Haven". It must be unobtrusive and must not imply our work belongs to or is endorsed by Poly Haven. Downloaded assets never need credit | every command that calls the API prints a credit line starting with `Poly Haven (https://polyhaven.com)` and the asset page link on each row |
| 2.6 | no use that disrupts or slows the API (DoS, spam, malicious) | cache, backoff, one file at a time (see section 2.3 below) |
| 2.7 | companies relying on the API in production may optionally sponsor | - |
| 3 | Poly Haven holds the rights to the API, data and content (the assets remain CC0) | - |
| 4 | the API may change, be suspended or closed without notice, no uptime guarantee | whenever an endpoint changes, the script ends with `POLYHAVEN_FAIL` and does not guess |
| 7–8 | South African law; ToS may change at any time | reopen and recheck the ToS link before the next skill publish |
| Website ToS 3.2 | no web scraping or data mining of the site without permission; use the API instead | reads only JSON from the API, never touches HTML |
| page `our-api` | if the API is embedded in a client-side tool, they ask to be told (a request, not a condition) | an option when publishing the skill publicly |

### 2.3 Rate etiquette

- ToS and spec publish no rate limit numbers for the main endpoints or file downloads, and the inspected API endpoints return no rate-limit headers.
- OpenAPI spec 1.0.0 states `/search` returns **429** with `Retry-After` when too frequent; **503** means do keyword matching yourself. Send `q` trimmed and lowercased to share the cache, and `/v2/search` is limited to 150 requests per minute per IP.
- `/assets`, `/search`, `/info`, `/files` respond with `Cache-Control: max-age=43200` (12 h) and can send gzip JSON.
- What the script does automatically:
  - Caches `/assets`, `/taxonomy`, `/search` for 12 h at `work\<map>\source\polyhaven\.cache` (without `--work`, in the system temp). `/info` and `/files` are fetched live so md5 is current.
  - Requests gzip JSON and retries up to 3 times on 429/5xx or timeout, waiting per `Retry-After` (max 60 s) or 2/4/6 s. `/search` retries only on 429; on 503 it matches words against names, tags and categories itself.
  - Downloads one file at a time (1 MiB chunks), checking md5 while writing; a mismatch is deleted immediately. An existing file with matching md5 is not downloaded again.
  - Rejects URLs that are not `https` or not in domain `polyhaven.com`/`polyhaven.org`, including after redirects.
- Do not write loops that pull the whole library; 6–10 sets per map is enough (VRAM budget in section 6).

## 3. Choosing textures for World-Scale Tiled PBR

**Core rule: 1 UV = the scan's real size** (`dimensions` in the API, shown as column `size_m`), which must be within **1.5–4 m** (column `1.5-4m` = `ok`). Then set `"UVMap 0"` so 1 UV unit equals `tile_m` in the manifest on both axes.

- A scan under 1.5 m (e.g. `brown_planks_03` 1.00 m, `corrugated_iron` 1.12 m) shows a grid-like repeat every meter on 60–120 m lots, and stretching the UV makes planks or corrugations grow out of proportion. Only for small parts or short walls.
- A scan over 4 m (aerial photos such as `aerial_asphalt_01` 30 m) has px/m too low for walkable floors.
- Image sizes by tier from `references/studio-benchmarks.md`:

| Tier | Size | Use for |
| --- | --- | --- |
| Primary Architectural Tiled | `512x512` | paving stone, wood slats, architectural concrete, marble, grass |
| Secondary Tiled | `256x256` | planter soil, plaster, roofs, curbs, and auxiliary Normal/Spec |
| Hero Surface | `1024x1024` max | hero floor in the middle of the lot only, no more than 1–3 per map |

- Texel density targets: walkways **200–340 px/m** (`512` covering 1.5–2.5 m), walls/columns `512` covering 1.5–3 m. Simple formula: px/m = image size ÷ real size.

| Real scan size | at `512` px | at `1024` px | Good for |
| --- | --- | --- | --- |
| 1.5 m | 341 px/m | 683 px/m | close-range walking floor |
| 2.0 m | 256 px/m | 512 px/m | main lot floor (most common size in the library, 239 of 871 sets) |
| 2.5 m | 205 px/m | 410 px/m | wide lot floor |
| 3.0 m | 171 px/m | 341 px/m | walls, columns, or hero floor at `1024` |
| 4.0 m | 128 px/m | 256 px/m | tall walls, soil or distant ground |

- Filter to the job before browsing sets: `--attr surface_use=floor` (or `paving`, `ground`, `wall`, `roof`), `--attr setting=outdoor`, `--attr condition=worn,weathered` (multiple values in one key are OR, different keys AND), `--category stone/cobblestone-paving` (use the slug path from the `categories` command; covers all children) and `--min-m 1.5 --max-m 4`.
- `/search` always returns the closest results even with no exact match; always also check columns `size_m`, `use` and `category`.
- For wide lots pick `condition` of `clean` or `worn` with even patterns. Sets with one prominent crack or stain (`cracked`, `damaged`) reveal repetition over large areas; keep them for small zones.
- Example output of `list --query "concrete floor" --min-m 1.5 --max-m 4` from the real API:

```text
id                      size_m     1.5-4m  px/m@512  use    setting  condition                       category
concrete_floor          2.08x2.08  ok      246       floor  outdoor  weathered,worn                  Concrete/Cast Walls & Floors/Bare Cast
concrete_floor_worn_02  2.00x2.00  ok      256       floor  outdoor  weathered,cracked,damaged,worn  Concrete/Cast Walls & Floors/Bare Cast
concrete_floor_01       2.00x2.00  ok      256       floor  outdoor  weathered,worn                  Concrete/Cast Walls & Floors/Exposed Aggregate
```

- **Spec class is automatic from category** (override with `--spec-class`):

| category starts with | spec class | `_s.png` value range |
| --- | --- | --- |
| `Metal/` | `metal` (with map `Metal`, base is `matte` then the mask pushes metal pixels into the metal range; without it, treated as painted metal using `varnish`) | 0.65–0.90 |
| `Ceramic/Glazed`, `Ceramic/Terrazzo`, `Stone/Slabs & Tiles/Marble`, `.../Polished`, `.../Granite` | `glazed` | 0.45–0.70 |
| `Wood/Boards & Planks/Finished`, `.../Parquet`, `.../Painted`, `Wood/Veneer`, `Wood/Engineered Wood/Laminate`, `Plastic & Rubber/Plastic`, `.../Vinyl` | `varnish` | 0.25–0.45 |
| everything else (concrete, brick, soil, stone, rotten wood, fabric) | `matte` | 0.12–0.28 |

## 4. Converting to what the GTA V shader needs (`normal_spec.sps`)

| Poly Haven map | What the script does | File in `build/textures` | Sampler |
| --- | --- | --- | --- |
| `Diffuse` (sRGB) | multiply AO in linear light (`--ao-strength 0.42`), darken metal pixels 35% (`--metal-darken 0.35`), pow2 downscale | `<stem>.png` | `DiffuseSampler` |
| `nor_gl` (OpenGL `+Y`) | downscale by vector averaging then renormalize; **keep as OpenGL** | `<stem>_n.png` | `BumpSampler` |
| `nor_dx` | used only when there is no `nor_gl`; flipped back to OpenGL before writing PNG | `<stem>_n.png` | `BumpSampler` |
| `Rough` (or G channel of `arm`) | gloss = 1 − rough, then mapped into the spec class range | `<stem>_s.png` (grayscale) | `SpecSampler` |
| `AO` (or R channel of `arm`) | multiplied into Diffuse (large-scale AO still uses Vertex Color `Color 1` per `references/shaders-lighting-vcol.md`) | - | - |
| `Metal` (or B channel of `arm` if value > 0.02) | metal pixel mask | - | - |
| `Displacement`, `Bump`, `spec`, `spec_ior`, `anisotropy_*`, `blend`, `gltf`, `mtlx` | not downloaded (`normal_spec.sps` has no height channel, and map-forge controls spec from roughness to keep all sets in the same range) | - | - |

- **Normal (DirectX `-Y`):** RAGE uses DirectX, but `_n.png` must be **OpenGL** because `scripts/blender/export_map.py` inverts the green channel `G = 1.0 - G` for every file ending in `_n.png` during DDS encoding (`references/pipeline.md` item 2), and Blender's Normal Map node also requires OpenGL. Never rename `nor_dx` to `_n.png` yourself: it gets inverted twice and ridges become dents. Tested: feeding the script's `_n.png` into `export_map.py`'s encoder gave G = 0.302 from an OpenGL source of 0.70, i.e. correctly inverted once.
- **Roughness becomes Spec:** `spec = lo + (hi - lo) × (1 - rough)` over the class range in the section 3 table (matches the spec table in `references/shaders-lighting-vcol.md` item 3). Without roughness you get flat spec at gloss 0.4.
- **Material values** to set as custom properties on the Blender material (the script writes them in the manifest field `material`):

| Custom property | Value |
| --- | --- |
| `map_forge_shader` | `normal_spec.sps` |
| `map_forge_bumpiness` | `1.0` |
| `map_forge_spec_int` | matte `0.15`, varnish `0.30`, glazed `0.45`, metal `0.65` (use metal when the metal mask covers ≥ 50%) |
| `map_forge_spec_falloff` | `25 + 75 × ค่าเฉลี่ย gloss` (within 25–100) |
| `map_forge_spec_fresnel` | matte `0.80`, varnish `0.85`, glazed `0.90`, metal `0.95` |

- **Pow2 downscale:** long side equals `--size` (128/256/512/1024), short side rounded to the pow2 closest to the true aspect, never upscaled beyond the source. Area filter: Diffuse averaged in linear light (true sRGB), Normal vector-averaged then normalized, Spec/AO/Metal averaged directly. Defaults: Diffuse `512`, Normal `min(size, 512)`, Spec `min(size, 256)`. If the aspect changes by more than 3% or the pixel aspect does not match the real size (e.g. `beige_wall_002` is 32767x8192 px but declared 3x3 m), the script emits `note`: check the asset page.
- **Downloaded resolution and format:** Poly Haven resolution labels count by **width** (`japanese_cedar_bark` max 8192x16384; its `1k` label is 1024x2048). Default `--res 1k` as `jpg` suffices for `512` output (2x extra pixels to downscale). Use `--res 2k` when making `--size 1024`. `--format png` is lossless 16-bit but many times larger than jpg (`bi_stretch` Diffuse 1k: jpg 0.63 MB, png 5.6 MB) even though the target is DXT1 anyway.

## 5. DXT1/DXT5 and full mip chains

| Size | DXT1 + full mips | DXT5 + full mips |
| --- | --- | --- |
| `1024x1024` | 682.7 KiB | 1365.4 KiB |
| `512x512` | 170.7 KiB | 341.4 KiB |
| `256x256` | 42.7 KiB | 85.4 KiB |
| `128x128` | 10.7 KiB | 21.4 KiB |

- Opaque surfaces on all channels (Diffuse, Normal, Spec) use **DXT1 (BC1, 4 bpp)**. The default 512/512/256 set costs **384 KiB** per set.
- **DXT5 (BC3, 8 bpp)** only for genuinely transparent sheets (`decal`, `cutout`, `glass_env`, `emissive_alpha`). Poly Haven PBR textures are all opaque, so the script always writes DXT1. If a Diffuse has alpha it emits `note`: turn it into `cutout.sps`/`decal.sps` via `export_map.py` (that path picks DXT5 when it finds alpha). The Glass category must use `glass_env.sps`, not this path.
- **Mips must go down to 1x1** (`512` = 10 levels, `256` = 9 levels). Without mips, distant views shimmer with moire. Pair with `hdTextureDist = lodDist` in `.ytyp` per `references/pipeline.md` item 2 so the game does not drop mips into blur.
- `--dds` writes `<stem>.dds`, `<stem>_n.dds`, `<stem>_s.dds` next to the PNGs with a PCA DXT1 encoder and the header writer of `scripts/blender/dds_codec.py`, but builds mips per map type: Diffuse averaged in linear light + light unsharp at mips 1–3 like the codec, Normal vector-averaged + normalized + flipped to DirectX `-Y`, Spec averaged directly. Tested with alternating ±X stripe normals: mip 2 gave an upright normal (R 0.516, the RGB565 value closest to 0.5; B 1.0), while the old gamma-space path gave R 0.645, B 0.903, i.e. tilted about 20 degrees and not normalized.
- `export_map.py` re-encodes every PNG in `--textures` each time and overwrites the same-named `.dds`. So `--dds` is for checking VRAM/look, or for hand-packing a `.ytd` (e.g. adding to an existing `.ytd` in CodeWalker). The files actually shipped come from `export_map.py`.

## 6. Merging into the Shared `.ytd`

1. The script puts PNGs in `work\<map>\build\textures\`, the same folder passed to `export_map.py --textures`.
2. In Blender set the material of parts using this surface: Image Texture nodes named **`DiffuseSampler`**, **`BumpSampler`**, **`SpecSampler`** pointing to `<stem>.png`, `<stem>_n.png`, `<stem>_s.png` (Diffuse sRGB, the other two Non-Color), add the custom properties from the manifest's `material` field, and unwrap `"UVMap 0"` so 1 unit = `tile_m` meters.
3. Run `export_map.py` (without `--factory-startup`). It encodes DXT1 + mips, merges every channel into one `<shared_ytd>.ytd` file and sets `embedded = False` on every `.ydr`.
4. Check VRAM, mips and format with `scripts/blender/inspect_map.py` until `MAP_INSPECT_PASS fail=0` passes.

**Size caps of `export_map.py`** (set in `texture_rules` of `map-spec.json`; see `templates/map-spec.example.json`):

| Rule | Value when unset | Effect on Poly Haven textures |
| --- | --- | --- |
| `default_diffuse_max_res` | `512` | a `1024` Diffuse is downscaled to `512` |
| `hero_diffuse_max_res` + `hero_prefixes` | `1024` + `logo_`, `sign_`, `brand_` | a `1024` hero floor needs a prefix such as `hero_` added to `hero_prefixes`, then run with `--name hero_<ชื่อ>` |
| `normal_max_res` / `spec_max_res` | `256` (template sets `512`) | a `512` Normal is downscaled to `256` unless `map-spec.json` sets this rule (both cases tested) |
| `swatch_prefixes` | `swatch_`, `trim_` → `32` px | never name a tile surface starting with these |

- Texture names are `[a-z0-9_]`, at most 48 chars, unique within one `.ytd`, and Diffuse names **must not end in `_n` or `_s`** because `export_map.py` would read them as Normal/Spec (the script rejects such names).
- One texture set serves every `.ydr` sharing the same `.ytd` and counts VRAM once. A Shared `.ytd` budget of 0.6–5 MB fits about 6–10 sets at 384 KiB (2.3–3.8 MB). Flat colors, steel edges and trim still use `4x4`–`32x32` micro-swatches.

## 7. HDRI: Blender preview only, never shipped

- An HDRI is a 360° HDR environment image used to light and back look-dev renders in Blender (EEVEE/Cycles), to judge materials and do 6-angle Visual QA per `references/blender-live.md` under daylight close to the game.
- **Not shipped into the game:** GTA V does not light maps from HDRI files; sky and sun come from timecycle/weather, and map lighting comes from Vertex Color `Color 1` and `Drawable.lights`. `.hdr`/`.exr` files are not a GTA texture format and waste 1.4–20 MB.
- The script downloads HDRIs only to `work\<map>\preview\hdri\` and records them in manifest field `hdris` as `ship: false`. Never copy them into `build\textures`, `stream` or `.ytd`.
- Choose: `--attr time_of_day=midday --attr weather=clear` for daytime QA and `sunset`/`dusk` to view cool tones (actual in-game night light still comes from vcol channel G + `Drawable.lights`). Resolution `1k` (~1.4–1.6 MB) is enough for lighting; default `2k` (~5–6 MB) suits when the background is visible. Use `.hdr` mainly, `.exr` when needed.
- Hookup in Blender: World → Environment Texture (load `.hdr`, leave the color space as loaded) → Background → World Output. No need to pack the image into the `.blend`.

## 8. Commands

This script can run with `--factory-startup` because it needs no Sollumz (unlike `export_map.py`). The `list`, `categories`, `fetch --dry-run` commands also run on plain Python with numpy, but image conversion (real `fetch` and `convert`) must run inside Blender.

Set variables:

```powershell
$blender = 'C:\Tools\blender-4.2.3-windows-x64\blender.exe'
$skill   = '<project>\.claude\skills\infrontofx\map-forge'
$ph      = "$skill\scripts\blender\fetch_polyhaven.py"
```

View categories and filter values, search, and view a metadata-only plan (the agent may run these itself):

```powershell
& $blender -b --factory-startup -P $ph -- categories --kind textures --depth 2
& $blender -b --factory-startup -P $ph -- list --query "concrete floor" --attr surface_use=floor --min-m 1.5 --max-m 4 --limit 15 --work work\my_map
& $blender -b --factory-startup -P $ph -- list --category stone/cobblestone-paving --attr setting=outdoor --min-m 1.5 --max-m 4 --work work\my_map
& $blender -b --factory-startup -P $ph -- fetch --id concrete_floor_worn_02 --dry-run --work work\my_map
& $blender -b --factory-startup -P $ph -- list --kind hdris --attr time_of_day=midday --attr weather=clear --limit 10 --work work\my_map
& $blender -b --factory-startup -P $ph -- fetch --id kloofendal_48d_partly_cloudy_puresky --dry-run --work work\my_map
```

Download and convert (the job owner runs these, see section 9; a `1024` hero floor needs `hero_` added to `hero_prefixes` first, see section 6):

```powershell
& $blender -b --factory-startup -P $ph -- fetch --id concrete_floor_worn_02 --work work\my_map --dds
& $blender -b --factory-startup -P $ph -- fetch --id stone_floor --work work\my_map --size 1024 --res 2k --name hero_stone_floor
& $blender -b --factory-startup -P $ph -- convert --id concrete_floor_worn_02 --work work\my_map
& $blender -b --factory-startup -P $ph -- fetch --id kloofendal_48d_partly_cloudy_puresky --res 2k --work work\my_map
```

| Flag | Default | Applies to | Meaning |
| --- | --- | --- | --- |
| `--work` | - | every command | map folder such as `work\my_map` (required to download or convert) |
| `--kind` | `textures` | `list`, `categories` | `textures` or `hdris` |
| `--query`, `--category`, `--attr`, `--tags` | - | `list` | search, filter category (slug path), filter attribute (`key=v1,v2` repeatable), require every listed tag |
| `--min-m`, `--max-m` | - | `list` | filter real size in meters |
| `--limit`, `--depth` | `20`, `2` | `list`, `categories` | row count and category tree depth |
| `--id` | - | `fetch`, `convert` | asset slug (`[A-Za-z0-9_-]`) |
| `--res`, `--format` | `1k` + `jpg` (HDRI `2k` + `hdr`) | `fetch` | resolution and format to download; the closest is chosen if missing |
| `--max-mb` | `200` | `fetch` | any larger file stops the run before any download starts |
| `--dry-run` | - | `fetch` | queries only `/info` + `/files` and shows the plan; downloads and writes no file |
| `--size`, `--normal-size`, `--spec-size` | `512`, auto ≤ 512, auto ≤ 256 | `fetch`, `convert` | long-side size of each output channel |
| `--name` | slug | `fetch`, `convert` | texture name in `.ytd` |
| `--spec-class` | `auto` | `fetch`, `convert` | `matte`, `varnish`, `glazed`, `metal` |
| `--ao-strength`, `--metal-darken` | `0.42`, `0.35` | `fetch`, `convert` | AO weight in Diffuse and metal pixel darkening (`0` = off) |
| `--tile-m` | `2.0` | `fetch`, `convert` | fallback real size when the asset size is unknown |
| `--dds` | - | `fetch`, `convert` | write DDS DXT1 + full mips next to PNGs |
| `--src`, `--offline` | - | `convert` | folder of self-downloaded files, and do not query `/info` |

Final output line: `POLYHAVEN_LIST`, `POLYHAVEN_CATEGORIES`, `POLYHAVEN_DRYRUN`, `POLYHAVEN_FETCH_PASS`, `POLYHAVEN_CONVERT_PASS` (exit 0) or `POLYHAVEN_FAIL` (exit 1)

## 9. The job owner downloads

- Claude may only run `categories`, `list` and `fetch --dry-run`, which read metadata JSON only and download no image files, then report to the job owner: id, real size, px/m, file size MB, URL, md5 and VRAM to be used.
- Real downloads (`fetch` without `--dry-run`) are **run by the job owner** after picking sets. The agent does not run them for them until the owner clearly approves which set to download.
- Downloading from the website also works: open `https://polyhaven.com/a/<id>`, put the files in `work\<map>\source\polyhaven\<id>\` keeping Poly Haven's original names such as `<id>_diff_1k.jpg`, `<id>_nor_gl_1k.jpg`, `<id>_rough_1k.jpg` (`_ao_`, `_metal_` or `_arm_` may also be present; png and jpg supported), then run `convert`.
- `convert` downloads no files. If the manifest lacks this set it queries `/info/<id>` (metadata) for real size and category; with `--offline` it skips that and uses `--tile-m` and `--spec-class` instead.

## 10. Source manifest

The script records every set in `work\<map>\source\polyhaven\manifest.json` (paths inside are relative to `--work`, so no user name or machine path, unless `--src` is on a different drive). Keep this file with the map source as proof the surfaces are CC0. It does not go in `stream`.

| Field | Content |
| --- | --- |
| top level | `source`, `site`, `license` (`CC0-1.0`), `license_url`, `api_terms`, `attribution`, `textures`, `hdris` |
| `asset_id`, `name`, `page`, `credit` | slug, name, asset page and credit line (optional for CC0) |
| `authors`, `category`, `tags`, `dimensions_mm`, `files_hash` | metadata from `/info` |
| `downloads` | per file: `role`, `map`, `res`, `format`, `url`, `md5`, `bytes`, `file` |
| `tile_m`, `uv`, `source_px`, `spec_class`, `metal_share`, `ao_in_diffuse` | real size per axis, UV rule, source image size and conversion values |
| `material`, `samplers` | material custom properties and the PNG to bind to each Sampler |
| `outputs` | per channel: `file`, `width`, `height`, `px_per_m`, `dxt1_kb` (+ `dds` with `--dds`) |
| `vram_kb`, `ship` | set VRAM as DXT1 + mip and `true` for textures (always `false` for HDRI) |
| `fetched_utc` / `converted_utc` | UTC time of download or conversion |

## 11. Common errors and fixes

| Symptom | Cause | Fix |
| --- | --- | --- |
| ridges inverted in game (raised reads as dents) | used `nor_dx` as `_n.png` or flipped G yourself before export | use the script-written `_n.png` (OpenGL) so `export_map.py` flips once |
| grid-like repetition on wide lots | scan under 1.5 m or one prominent mark | pick a set with `1.5-4m` = `ok` and even `condition`, then break it up with decals or Vertex Color |
| floor blurry like jelly | px/m under 200, or `export_map.py` downscaled `1024` to `512` | use `--size 1024` + a prefix in `hero_prefixes` and set `hdTextureDist = lodDist` |
| floor shiny like plastic | spec class does not match the real surface | add `--spec-class matte` and reconvert |
| `POLYHAVEN_FAIL ... must not end with _n or _s` | `--name` set ending in `_n` or `_s` | rename |
| `POLYHAVEN_FAIL ... HTTP 429` | API called too often until all 3 tries failed | wait and rerun (the 12 h cache already prevents repeat calls); do not loop many sets back to back |
| `POLYHAVEN_FAIL ... md5 mismatch` | file corrupted in transit | rerun (the failed file is already deleted) |
| `POLYHAVEN_FAIL ... conversion runs inside Blender` | ran real `convert` or `fetch` on plain Python | run via `blender -b --factory-startup -P` |
| `.ytd` over VRAM budget | many `1024` sets or oversized Normal/Spec | go back to `512`/`256`, set `normal_max_res`/`spec_max_res` to `256`, and use micro-swatches for flat colors |
