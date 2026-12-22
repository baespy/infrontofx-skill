# Integration

## Files needed in game

| File | From |
| --- | --- |
| `<id>.ydr` | `export_prop.py` (mesh + texture + embedded collision) |
| (embedded in `.ydr`) | palette texture or DXT5 atlas that `export_prop.py` embeds |
| `<id>.ytyp` | the piece's archetype (`lodDist`, `textureDictionary` = `<id>`), one file per prop |
| `<id>.ycd` (if any) | animation such as marker spin/float, bound via `clipDictionary` in ytyp |

## Resource

The server already has `resources\[resources]\[1nfx]\1nfx_prop` (airdrop, blackout, pumpkin, waterpipe with `.ydr` `.ytd` `.ytyp` `.ycd`); a new set can go in two ways:

- Small set or single piece: add files to `1nfx_prop\stream` then add a `data_file` line in its `fxmanifest.lua` (back up first)
- Large brand set: a separate new resource `1nfx_prop_<set>`, so the whole set can be turned off/on

```lua
fx_version "cerulean"
game "gta5"
lua54 "yes"

files {
    "stream/*.ytyp",
}

data_file "DLC_ITYP_REQUEST" "stream/1nfx_goo_garage.ytyp"
data_file "DLC_ITYP_REQUEST" "stream/1nfx_goo_atm.ytyp"
```

Every PowerShell command referring to `[resources]` or `[1nfx]` must use `-LiteralPath` and copy with `robocopy` or `[IO.File]::Copy` (see `../weapon-forge/references/blender-mcp.md`)

## Spawn

Spot props (Garage sign, ATM, craft table) are client-side, non-network-synced props: use `lib.spawn.pointProp` of `1nfx_lib`, which creates on approach, deletes on leaving, loads the model with a timeout, calls `SetModelAsNoLongerNeeded` and deletes everything on `onResourceStop` for you

```lua
local scriptname = GetCurrentResourceName()

local PropPoints = {
    Points = {},
}

function PropPoints:Start()
    for index, prop in ipairs(Config.Props) do
        self.Points[index] = lib.spawn.pointProp({
            model = prop.model,
            coords = prop.coords,
            heading = prop.heading,
            distance = prop.distance or 60.0,
            collision = prop.collision ~= false,
        })
    end
end

function PropPoints:Stop()
    for index, point in pairs(self.Points) do
        point:remove()
        self.Points[index] = nil
    end
end

CreateThread(function()
    PropPoints:Start()
end)

AddEventHandler("onResourceStop", function(resourceName)
    if resourceName ~= scriptname then
        return
    end
    PropPoints:Stop()
end)
```

Systems that already have interaction (garage, impound, ATM, shop, stash, crafting): change only the model name in that resource's config; do not write a duplicate interaction point. First open that resource's config to see whether it accepts a model name

## Spinning and floating markers

- Best: make the animation a `.ycd` (rotate 360 degrees about Z in 4 s + float up and down 8 cm) and bind it in ytyp the way `1nfx_airdrop` does; no script cost
- Lua fallback: rotate only while the player is near (in the point's `onEnter`/`onExit`), call `SetEntityRotation` every frame only on that entity, stop the thread on leaving the point, set `collision = false`
- Slime drips floating around a box can be a particle using weapon-forge's `ptfx` tool (`../weapon-forge/references/particles.md`); load with `lib.requestNamedPtfxAsset` and call `StopParticleFxLooped` + `RemoveNamedPtfxAsset` on leaving the spot

## In-game QA (for the owner to do)

1. `ensure` the resource then spawn pieces one by one with a test command; check textures exist (not purple-black = ytd not loaded or wrong dictionary name)
2. Walk into every side; the player must not clip through (except markers)
3. Check the front direction: if a sign faces the wrong way, fix heading in code or config (+180), do not rotate the mesh
4. Walk far away then back; check the prop disappears and returns per `lodDist` and `distance` with nothing left behind
5. `restart` the resource three times in a row; check no stacked props remain in the world
6. Open `resmon` while standing amid several props; the resource must not keep consuming time when nobody is near

## What has been proven

| Date | Subject | Result |
| --- | --- | --- |
| 2026-11-19 | `forge_prop.py` built the 9-piece sample set on Blender 4.2.3 and `validate_prop.py` passed `fail=0` on every piece | passed (Blender only) |
| 2026-11-19 | `export_prop.py` exported all 9 to CodeWalker XML via Sollumz 2.9.1 (`RESULT ok=9`), giving ydr.xml, ytyp.xml and DDS | passed (not yet converted to binary) |
| 2026-11-19 | native export of all 9 (PyMateria 0.2.1) gave `.ydr` and `.ytyp` with complete RSC7 headers, ytyp 535-563 bytes close to the existing `1nfx_prop`; importing `1nfx_goo_atm.ydr` back into Sollumz gave 9754 tris + 2 collision parts + 2 shaders + DDS 256x256 | passed (outside game) |
| 2026-11-19 | `ycd_rsc7.py` compiled/decompiled `.ycd` (RSC7 v46), round-trip checked against all 4 real files in `1nfx_prop/stream/` (`1nfx_airdrop`, `1nfx_blackout`, `1nfx_waterpipe`, `1nfx_pumpkin`) giving `xml_match=True`, and every file imported into Sollumz 2.9.1 | passed (outside game) |
| 2026-11-19 | set `1nfx_prop_extreme` V3 AAA + Animation, 9 pieces (`1024x1024` Cycles AO + `default_spec.sps` + 8 `.ycd` native + hollow safe with opening door showing gold/silver): `validate_prop.py` `fail=0 warn=0`, `export_prop.py --format native` `ok=9 fail=0` (26 RSC7 files), round-trip `.ydr`/`.ycd`/`.ytyp` passed in Sollumz, `lint-resource.mjs` 0 error | passed (outside game) |
| 2026-11-19 | **Real FiveM in-game test (`1nfx_prop_extreme` V6.1):** models and `.ycd` animation (e.g. safe door opening) work in game at 550 FPS but **every piece renders pitch black**. PyMateria check found the 100% cause: `export_prop.py` did not rename `"UVMap"` to `"UVMap 0"` and did not create `"Color 1"` `(255,255,255,255)`, so Sollumz 2.9 dropped `TEXTURE0` and `DIFFUSE` from the vertex buffer. Fixed in `export_prop.py` (`prepare_mesh_attributes` + `verify_native_ydr`), removed `stream/*.ydr` and `stream/*.ycd` from `files {}` in `fxmanifest.lua` to avoid duplicate caching, and changed `cl_main.lua` to `lib.spawn.pointProp` + `SetModelAsNoLongerNeeded` + `RemoveAnimDict` on `onExit`/`Clear`/`onResourceStop` to release memory every time | fixed and binary checks passed (waiting for the owner's in-game test of the color fix and memory release) |
