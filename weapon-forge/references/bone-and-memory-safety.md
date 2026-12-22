# Bone Integrity & Streaming Memory Safety

This document is `weapon-forge`'s **top mandatory gate (Mandatory Gate)** to prevent the top 2 problems that destabilize FiveM servers and crash player clients:
1. **Bone Bugs**: weapon twisted `~78°` wrong in the hand, `Bottle` slot model not sticking to the hand, vertices stretching into lines across the map to `(0, 0, 0)`, bone-attached effects spraying the wrong way with arm swing, or passing `boneIndex = -1` into a native and crashing the game
2. **Client Memory Leaks & Pool Exhaustion**: loading `.ypt` / `.ydr` / `Kill.Prop` cumulatively without freeing RAM (`ERR_MEM_EMBEDDEDALLOC_ALLOC` / missing roads), leaving looped PTFX handles until the whole game's effect quota dies, or leaving Blender datablocks around while sculpting a large set

Every skin created or edited **must pass all 3 contracts below 100%** before delivery

---

## 1. 3D skeleton and `.ydr` binary contract (`crSkeletonData` & Skinning Contract)

### 1.1 Bone hierarchy and `Gun_Root` / `Gun_GripR` rules per weapon slot

The `[1nfx]` weapon skin system equips every slot's model as a Component (`COMPONENT_SKIN_<SLOT>_<ID>`) onto the base weapon's `<AttachBone>gun_root</AttachBone>`, so **every slot including `Bottle` must always have an Armature and a `Gun_Root` bone** (never export as a static mesh without a skeleton)

| Weapon slot (`slot`) | Bone count | Required bone hierarchy (`Parent -> Child`) | Slot-specific rule |
| --- | ---: | --- | --- |
| `bottle`, `knife`, `machete`, `knuckle`, `bat` | **3** | `Gun_Root (0)` → `Gun_GripR (1)` → `Gun_Main_Bone (2)` | All vertices weighted to `Gun_Main_Bone` (`idx = 2`) |
| `poolcue` | **4** | `Gun_Root (0)` → `Gun_GripR (1)` → `Gun_Main_Bone (2)` and `Gun_Root (0)` → `Gun_GripL (3)` | `Gun_GripL` at `(0, 0, 0.412707)` so the left hand holds the cue/spear shaft |
| `revolver` | **10** | `Gun_Root (0)` → `Gun_GripR (1)` → `Gun_Main_Bone (2)` → `gun_crane (3)` [→ `gun_cylinder (4)` → `Gun_VFX_Eject (5)`, `WAPClip (6)`], `Gun_Muzzle (7)`, `Gun_Trigger_Pr (8)`, `Gun_Hammer (9)` | Muzzle points `+X`, `Gun_Muzzle` at `(0.246804, 0, 0.038900)` so muzzle flash and bullet path line up with the barrel |

**3 iron rules of bone matrices in `.ydr`:**
1. **`Gun_Root` must always be Identity at world origin**: `trans = (0, 0, 0)`, `rot = (0, 0, 0, 1)`, `scale = (1, 1, 1)`, `parent = -1`, `BoneTag = 0`. Never move `Gun_Root`'s origin
2. **`Gun_GripR` must never have Identity rotation `(0, 0, 0, 1)`**:
   - **Melee & Poolcue**: `Gun_GripR` must have `rot = (0.61895925, -0.10611998, 0.01775410, 0.77801865)`, `trans = (-0.045597, 0.002018, 0.012259)`, and `Gun_Main_Bone` must have the inverse rotation `(-0.61895937, 0.10611984, -0.01775388, 0.77801860)`, `trans = (0.04245601, -0.019481, -0.007166)`
   - **Revolver**: `Gun_GripR` must have `rot = (0.6552223, -0.00313912, 0.03807334, 0.7544696)`, `trans = (-0.094846, -0.016669, -0.061423)`, and `Gun_Main_Bone` the inverse rotation `(-0.6552227, 0.00313903, -0.03807351, 0.7544692)`, `trans = (0.09881397, 0.05718302, -0.00352000)`
   - *Engineering reason:* this pairing makes `Gun_Main_Bone`'s World Matrix and `TransformationsInverted[2]` cancel back to **exactly the Identity Matrix**. If `Gun_GripR.qw = 1.0` slips in, the weapon tilts `~78°` wrong the moment a player holds it (`inspect-ydr.ps1` flags it `FAIL` immediately)
3. **`TransformationsInverted` (at `skel + 0x28`) must have column `w = 0.0` in every row (`3x4` affine columns in a `0x40`-byte block)**: junk in the `w` slot stretches and warps the skin into screen-filling polygon shards

### 1.2 16-bit `BoneTag` formula (`ElfHashUpperCase`)

GTA V does **not use `joaat`** to turn bone names into `BoneTag`; it uses `ElfHashUpperCase(name) % 0xFE8F + 0x170` (except the root bone `Gun_Root`, always `0`):

| Bone name (`crBoneData.Name`) | `BoneTag` (uint16) | Hex | Used in slot |
| --- | ---: | --- | --- |
| `Gun_Root` | `0` | `0x0000` | All slots (must also be in `BoneHashTable` at `idx=0`) |
| `Gun_GripR` | `18308` | `0x4784` | All slots |
| `Gun_Main_Bone` | `3360` | `0x0D20` | All slots |
| `Gun_GripL` | `18302` | `0x477E` | `poolcue` |
| `gun_crane` | `18771` | `0x4953` | `revolver` |
| `gun_cylinder` | `3562` | `0x0DEA` | `revolver` |
| `Gun_VFX_Eject` | `28405` | `0x6EF5` | `revolver` |
| `WAPClip` | `1477` | `0x05C5` | `revolver` |
| `Gun_Muzzle` | `17833` | `0x45A9` | `revolver` |
| `Gun_Trigger_Pr` | `56099` | `0xDB23` | `revolver` |
| `Gun_Hammer` | `24730` | `0x609A` | `revolver` |

### 1.3 Preventing client crashes in `crSkeleton::Update()` (`ChildParentIndices` SIMD Lanes)

RAGE computes bone matrices **4 pairs in parallel with SIMD** (`4 × (child_u16, parent_u16) = 8 uint16 = 16 bytes` per depth level of the bone tree):
- The `ChildParentIndices` pointer at `skel + 0x40` must not be `NULL`
- Bone count `NumBones` must be written at offset **`skel + 0x5E`** (`uint16`)
- Field `ChildParentIndicesCount` at `skel + 0x60` stores the **`uint16` count (`= pair count × 2`)**, which must always be divisible by `8` (`16` for 3–4 bone weapons = 8 pairs; `40` for the 10-bone `revolver` = 20 pairs, repeating the last pair to fill the SIMD lane)
- Every `(child, parent)` pair must be within `0 .. NumBones - 1` and match `ParentIndices[child]` exactly. If the count at `+0x60` exceeds the real data, `crSkeleton::Update()` overreads into the following `BoneHashTable` and writes matrices over heap memory, crashing the game as soon as the skin is equipped

### 1.4 Mesh Skinning, Applied Transforms, Normals, Bounds & Blender RAM contract

1. **Applied Transforms (`loc=0, rot=0, scale=1`)**:
   - Both `Armature` and `Mesh` must have `location` and `rotation_euler` error `< 1e-5` and `scale` equal to `(1.0, 1.0, 1.0)` before every bake and export
   - Negative scale (`negative scale`) from mirroring parts flips `normal` inward, leaving holes in the weapon surface in game. Always `Apply All Transforms` then `Recalculate Outside`
2. **`BlendWeights` & `BlendIndices` Normalized 100%**:
   - In the 44-byte weapon vertex layout (`Position float3` + `BlendWeights u8[4]` + `BlendIndices u8[4]` + `Normal float3` + `Colour u8[4]` + `TexCoord float2`), the 4 `BlendWeights` must sum to **exactly `255`** on every vertex (e.g. `(0, 0, 255, 0)` with `BlendIndices = (0, 0, 2, 0)` for binding to `Gun_Main_Bone`)
   - **No unweighted vertices (`0 unweighted vertices`)**: a vertex with total weight `0` is pulled to world origin `(0, 0, 0)` and becomes a long spike across the map
   - Every index in `BlendIndices` must be `< NumBones` and within the geometry chunk's skinning matrix palette ceiling (each chunk max `65,535` indices / `21,845` tris; `export_ydr.py` splits chunks automatically)
3. **No `NaN` or zero-length vectors in `Normal` / `UV`**:
   - Zero-area triangles (`degenerate triangles` from heavy boolean or decimate) make `loop.normal` `(0, 0, 0)` or `NaN`, causing flickering black lighting blowouts on screen. Weld coincident points (`Merge by Distance 0.0001m`), delete zero-area faces and always check `normal.length_squared > 1e-6` before writing the buffer
4. **Accuracy of Bounding Box, Bounding Sphere and `phBoundBox`**:
   - Always recompute `bmin`, `bmax`, center `bc` and sphere radius `br` from real vertex coordinates (**never read `ob.bound_box` in Blender right after editing `bmesh`/`mesh.transform`**, since Blender has not updated the depsgraph). If the radius is smaller than the real weapon, the game hides the weapon as soon as the camera turns at an angle (`frustum culling bug`)
   - At `phBoundBox + 0x4C` write `MaterialId` as an integer `uint32` (`55` = metal or `69` = wood); never write a `float` there
5. **Purging Orphan Datablocks in Blender (prevents Blender holding RAM)**:
   - Deleting `bpy.data.objects` in a script or via Blender MCP **does not delete** the bound `Mesh`, `Image`, `Material` or `Armature` datablocks. When building or rendering many pieces in one session, run the command below before saving every `.blend`:

```python
import bpy

for block_collection in (bpy.data.meshes, bpy.data.materials, bpy.data.images, bpy.data.armatures):
    for block in list(block_collection):
        if block.users == 0:
            block_collection.remove(block)

bpy.ops.outliner.orphans_purge(do_local_ids=True, do_linked_ids=True, do_recursive=True)
```

---

## 2. FiveM Lua bone attachment contract (`Ped BoneTag` vs `BoneIndex` Contract)

### 2.1 Keep `BoneTag` (16-bit ID) and `BoneIndex` (array index `0 .. N-1`) strictly separate!

The number 1 cause of broken effect scripts or client crashes with custom characters (`addon ped`) is passing **`BoneTag` (`57005`)** to a function wanting **`BoneIndex` (`0 .. GetEntityBoneCount(ped)-1`)**, or passing **`-1`** from an unfound bone into a native unchecked!

| FiveM / GTA V Native | Bone value type accepted | Correct preparation, and failure when passed wrong |
| --- | --- | --- |
| `StartParticleFxLoopedOnEntityBone` | **`boneIndex`** (`0 .. N-1`) | Convert with `GetPedBoneIndex(ped, boneTag)` or `GetEntityBoneIndexByName(ent, name)` then check `>= 0 and < GetEntityBoneCount(ent)` (passing `57005` or `-1` reads matrices out of bounds; effect falls to `(0,0,0)`) |
| `StartParticleFxNonLoopedOnEntityBone` | **`boneIndex`** (`0 .. N-1`) | Convert with `GetEntityBoneIndexByName(ent, name)` then check `>= 0 and < GetEntityBoneCount(ent)` |
| `AttachEntityToEntity` | **`boneIndex`** (`0 .. N-1`) | Convert with `GetPedBoneIndex` / `GetEntityBoneIndexByName` then check `>= 0` (never pass `-1`) |
| `GetWorldPositionOfEntityBone` | **`boneIndex`** (`0 .. N-1`) | Convert with `GetPedBoneIndex` / `GetEntityBoneIndexByName` then check `>= 0` (passing `-1` returns `(0.0, 0.0, 0.0)`) |
| `StartParticleFxLoopedOnPedBone` | **`boneTag`** (`uint16` ID) | Pass the raw `boneTag` (`57005`, `28422`, `31086`), **never `boneIndex`** (passing `~71` makes the engine look for nonexistent tag `71`), but always check `GetPedBoneIndex(ped, boneTag) ~= -1` before calling! |
| `StartParticleFxNonLoopedOnPedBone` | **`boneTag`** (`uint16` ID) | Pass the raw `boneTag` (`57005`, `28422`, `31086`, `24818`) after checking `GetPedBoneIndex(ped, boneTag) ~= -1` |
| `GetPedBoneCoords` | **`boneTag`** (`uint16` ID) | Pass the raw `boneTag` (passing `boneIndex` returns the mid-body coordinate instead of the bone!) |
| `StartNetworkedParticleFxNonLoopedOnPedBone` | **`boneTag`** *(never use in skin loops!)* | Broadcasts OneSync `ptFxEvent` packets to every player on the server, risking a rate-limit kick. Always use local PTFX with statebags |

**Standard `BoneTag` table on characters (`mp_m_freemode_01` / `mp_f_freemode_01`):**
- `57005` (`SKEL_R_Hand`): main right hand (safest, present on almost every custom ped)
- `28422` (`PH_R_Hand`): right-hand prop hold point (default for `Hold` in `1nfx_weaponskin`, but may return `-1` on some custom peds, so always fall back to `57005`!)
- `18905` (`SKEL_L_Hand`) / `60309` (`PH_L_Hand`): left hand
- `31086` (`SKEL_Head`) / `12844` (`IK_Head`): victim head for `Hit.Effect`
- `24818` (`SKEL_Spine3` chest) / `24816` (`SKEL_Spine1` torso) / `0` (Root Entity, no bone specified)

### 2.2 Guard code pattern against `boneIndex == -1` and `DoesEntityExist` (Mandatory Guard Pattern)

Never pass the result of `GetPedBoneIndex` or `GetEntityBoneIndexByName` straight into a native without the filter below:

```lua
function WeaponSkin:ResolveSafePedBone(ped, requestedBoneTag, fallbackBoneTag)
    if not ped or ped == 0 or not DoesEntityExist(ped) or not IsEntityAPed(ped) then
        return nil, nil
    end
    local boneCount = GetEntityBoneCount(ped)
    if type(boneCount) ~= "number" or boneCount <= 0 then
        return nil, nil
    end
    local tag = math.floor(tonumber(requestedBoneTag) or 0)
    if tag > 0 then
        local idx = GetPedBoneIndex(ped, tag)
        if type(idx) == "number" and idx >= 0 and idx < boneCount then
            return idx, tag
        end
    end
    local fbTag = math.floor(tonumber(fallbackBoneTag) or 57005)
    if fbTag > 0 and fbTag ~= tag then
        local fbIdx = GetPedBoneIndex(ped, fbTag)
        if type(fbIdx) == "number" and fbIdx >= 0 and fbIdx < boneCount then
            return fbIdx, fbTag
        end
    end
    return 0, 0
end

function WeaponSkin:ResolveSafeWeaponBone(weaponEntity, boneName)
    if not weaponEntity or weaponEntity == 0 or not DoesEntityExist(weaponEntity) then
        return nil
    end
    local boneCount = GetEntityBoneCount(weaponEntity)
    if type(boneCount) ~= "number" or boneCount <= 0 then
        return 0
    end
    if type(boneName) == "string" and boneName ~= "" then
        local idx = GetEntityBoneIndexByName(weaponEntity, boneName)
        if type(idx) == "number" and idx >= 0 and idx < boneCount then
            return idx
        end
    end
    return 0
end
```

- If `ResolveSafePedBone` returns `boneIndex == 0` (neither the requested bone nor `57005` found), switch to **`StartParticleFxLoopedOnEntity`** or **`StartParticleFxNonLoopedOnEntity`** on the `ped` itself. Never call `*OnEntityBone` with `-1`

### 2.3 Bone axes and particle physics (`World Gravity` vs `Local Bone Axes`)

Hand bones (`28422` / `57005`) and weapon bones (`Gun_Root` / `Gun_Muzzle`) flip almost `180°` between standing hold, running and swinging:
- **Never use `dir: "up"`, `dir: "down"` or single-axis velocity vectors on bone-attached `Hold` and `Hit`**, because emitter velocity direction rotates with the bone's local matrix: with the arm lowered, flames or bricks shoot sideways off the body like a leaking pipe!
- **Correct method**:
  1. Emit from a narrow center around the hand (`shape: "sphere"`, `radius: 0.04–0.12`, `dir: "out"`, low initial speed `0.05–0.35 m/s`, or `speed: 0` for `ribbon_trail`)
  2. Use **negative `gravity`** (rises) or **positive `gravity` / `accelKeys`** (falls to ground or bounces then falls), because `Acceleration.ReferenceSpace = 0` in RAGE always works in **world axes (`World Z`)** however the wrist twists
  3. Use `align: "camera"` for sparkle sprites/spinning pieces and `align: "ground"` for ground rings

### 2.4 `<AttachBone>gun_root</AttachBone>` rule and 12 Components ceiling in `.meta`

- In `weapon_core/data/weapons/weapon<slot>.meta` (and always also `weapons_revolver_mk2.meta` for `Revolver`), put `<Item><Name>COMPONENT_SKIN_...</Name></Item>` only inside blocks with `<AttachBone>gun_root</AttachBone>` (**never** in a `WAPClip` or `Gun_GripR` block)
- The RAGE engine limits `<Components>` entries per `<AttachPoints><Item>` block to **12**. If the existing block has 12, open a new `<Item><AttachBone>gun_root</AttachBone>...</Item>` block after it, otherwise skins from the 13th on show no model in game

---

## 3. Streaming & PTFX memory release contract (`Memory Release & Pool Budget Contract`)

### 3.1 `.ypt` Dictionary lifecycle (`RequestNamedPtfxAsset` → `RemoveNamedPtfxAsset`)

Calling `RequestNamedPtfxAsset(dict)` without releasing (or pinning `pinned[dict] = true` for the whole session after a single non-looped Hit/Kill) accumulates the `.ypt` textures of every skin the player walks past in GTA V graphics memory until map holes appear (`texture loss`) or it crashes with `ERR_MEM_EMBEDDEDALLOC_ALLOC`

**4 mandatory rules for loading and releasing `.ypt`:**
1. **Bounded Wait Timeout (`2000–8000 ms`) + Failure Cooldown**: never write `while not HasNamedPtfxAssetLoaded(dict) do Wait(0) end` with no deadline. Check expiry with `Wait(25)` and space retries (`30 s`) when the file does not exist
2. **Same-Tick `UseParticleFxAssetNextCall(dict)` iron rule**:
   - Always call `UseParticleFxAssetNextCall(dict)` on the line before `StartParticleFx*` **within the same frame (tick)**
   - **Never** put `Wait(...)`, cross-frame callbacks or any possibly yielding call between `UseParticleFxAssetNextCall` and `StartParticleFx*`, because other client scripts can change the active PTFX dictionary on the next frame
3. **Never pin Non-Looped Dictionaries permanently (`ParticleActiveUntil` Tail-Expiry Pattern)**:
   - Old scripts set `ParticlePinnedAssets[dict] = true` forever for fear `RemoveNamedPtfxAsset(dict)` would run while the tail of `Hit`/`Kill` particles still floats (turning sprites into white squares), but a permanent boolean pin leaks every `.ypt` ever played even once for the whole session, unreleased even at `onResourceStop`!
   - **Correct fix**: store the particle tail expiry (`ParticleActiveUntil[dict] = math.max(..., GetGameTimer() + 8500)`), which safely covers the maximum `Kill` lifetime (`~2.3 s` + particle tail); after `8.5 s` the idle sweeper may call `RemoveNamedPtfxAsset(dict)` as usual:

```lua
if data.isLoop ~= true then
    if not state.ParticleActiveUntil then
        state.ParticleActiveUntil = {}
    end
    state.ParticleActiveUntil[dict] = math.max(
        state.ParticleActiveUntil[dict] or 0,
        GetGameTimer() + 8500
    )
end
```

4. **Ref-Counted / Idle Garbage Collection (`RemoveNamedPtfxAsset`)**:
   - Sweep every `1000–5000 ms`: if `dict` has no active looped handle, no pending load, `GetGameTimer() >= (state.ParticleActiveUntil[dict] or 0)` and is unused for over `15–30 s`, call **`RemoveNamedPtfxAsset(dict)`** and remove it from state tables immediately (and in `onResourceStop` call `RemoveNamedPtfxAsset(dict)` on **every** `dict` in `ParticleAssets` without exception!)

### 3.2 Handling Looped PTFX Handles (`StopParticleFxLooped` + `RemoveParticleFx`)

- Always check the `StartParticleFxLooped*` return: `type(handle) == "number" and handle > 0`
- Limit total looped handles across the script (`particle_max_handles <= 20`); when full, always remove the oldest temporary effect first
- When turning an effect off, call both **stop emitting** and **remove from pool**:

```lua
function WeaponSkin:ReleaseParticleHandle(handle)
    if type(handle) == "number" and handle > 0 then
        if DoesParticleFxLoopedExist(handle) then
            StopParticleFxLooped(handle, false)
            RemoveParticleFx(handle, false)
        end
    end
    self.PlayerState.ParticleHandles[handle] = nil
end
```

### 3.3 Releasing 3D models (`RequestModel`), `WeaponAsset`, `AnimDict` and `StreamedTxd`

Every native loading a resource into RAM must have a paired release on **every code path (including timeout, mid-way cancel or errors)**:

| Load Native | Release Native (mandatory!) | When to release |
| --- | --- | --- |
| `RequestNamedPtfxAsset(dict)` | `RemoveNamedPtfxAsset(dict)` | When no looped handle / non-looped expired + idle timeout, and in `onResourceStop` |
| `StartParticleFxLooped*(...)` | `StopParticleFxLooped(h, false)` + `RemoveParticleFx(h, false)` | On weapon change, skin change, ped change, death, `duration` end, and in `onResourceStop` |
| `RequestModel(model)` | `SetModelAsNoLongerNeeded(model)` | **Immediately** after `CreateObjectNoOffset` / `GiveWeaponComponentToPed` finishes, or immediately on timeout/cancel |
| `CreateObject` / `CreateObjectNoOffset` | `if DoesEntityExist(obj) then DeleteEntity(obj) end` | When `Kill.Prop` `duration` ends, preview scene changes, target lost, and in `onResourceStop` |
| `RequestWeaponAsset(hash, 31, 0)` | `RemoveWeaponAsset(hash)` | Immediately after equipping the component or cancel in `FinishApply` / `Cancel` / `onResourceStop` |
| `RequestAnimDict(dict)` | `RemoveAnimDict(dict)` | When no `Kill.Prop` is playing an animation from that `dict`, and in `onResourceStop` |
| `RequestStreamedTextureDict(txd, false)` | `SetStreamedTextureDictAsNoLongerNeeded(txd)` | Immediately on closing the window/stopping sprite draws, and in `onResourceStop` |

### 3.4 Five state transitions requiring 100% teardown (`5 Mandatory Teardown Hooks`)

Weapon skin scripts must hook handle cleanup and asset release on all 5 events:
1. **Holster or switch weapon (`Weapon Switch / Holster` → `WEAPON_UNARMED`)**: stop the old weapon's `Hold` immediately
2. **Change skin / unequip / close Preview menu (`Skin Change / Unequip / Preview Exit`)**: bump `Generation` to cancel all threads waiting in `Wait()`, and delete looped handles + preview props immediately
3. **Character model change (`Ped Entity Change`, `cache.ped ~= lastPed`)**: when a player loads clothing skins or swaps body, the old `ped` is deleted but handles bound in Lua tables may remain; call `StopHoldParticles(lastPed)` as soon as the ped change is detected
4. **Character death or respawn (`IsEntityDead(ped)` / Respawn)**: stop the dead player's `Hold` immediately, and always give `Kill` / `Kill.Prop` effects a lifetime ceiling to self-delete
5. **Resource stop or restart (`onResourceStop`)**:

```lua
AddEventHandler("onResourceStop", function(resourceName)
    if resourceName ~= GetCurrentResourceName() then
        return
    end
    WeaponSkin.PlayerState.Stopping = true
    WeaponSkin:ClearParticles()
    if WeaponSkin.PropsModule then
        WeaponSkin.PropsModule:Cleanup()
    end
    if WeaponSkin.Appearance then
        WeaponSkin.Appearance:Destroy()
    end
    for dict in pairs(WeaponSkin.PlayerState.ParticleAssets or {}) do
        RemoveNamedPtfxAsset(dict)
    end
    WeaponSkin.PlayerState.ParticleAssets = {}
    WeaponSkin.PlayerState.ParticlePinnedAssets = {}
    WeaponSkin.PlayerState.ParticleActiveUntil = {}
end)
```

### 3.5 Six memory and stuck-thread traps found in real script teardowns (`Field Anti-Patterns`)

From checking over 3,700 external scripts (`ms`, `xdd`, `sc`) and real system code, never write these patterns:

1. **Load-wait loop with no deadline (`while not HasNamedPtfxAssetLoaded(dict) do Wait(0) end`):** a mistyped `dict` or slow stream file hangs the client thread forever. Always have a `3000–8000 ms` deadline + `Stopping` check + `30 s` cooldown
2. **`UseParticleFxAssetNextCall` separated by `Wait()`:** `UseParticleFxAssetNextCall` sets global state only for the frame. With `Wait(0)` or an async call before `StartParticleFx*`, the engine falls back to `"core"` or takes another script's `dict`
3. **Building rings by looping dozens of `StartParticleFxLooped*` (`Ring-Loop Handle Multiplication`):** external scripts found looping `for i = 1, 36` nested 4 layers = **144–400+ handles per 1 player** until GTA V's PTFX pool fills and clients crash. Ring layouts must be done in `.ypt` with `shape: "cylinder"` (`radiusInner` near `radius`), costing only **1 handle**!
4. **Firing `StartNetworkedParticleFx*` in client loops:** floods OneSync `ptFxEvent` across the server until players get rate-limit kicked. Always use local PTFX driven by statebags or `CEventNetworkEntityDamage`
5. **`RequestModel` / `RequestAnimDict` leaks in Fast-Path, Remote Ped and Cancellation Race:**
   - When calling `RequestModel(skinModel)` to load a nearby player's weapon skin (`EnsureRemoteSkinModel`) or preload before `Apply`, if the fast path is taken (`HasPedGotWeaponComponent` already true) or `lib.requestModel` times out, you must still collect `SetModelAsNoLongerNeeded(skinModel)` on every path!
   - When awaiting `lib.requestAnimDict(animDict, 1000)` asynchronously for `Kill.Prop`, if the player clears the scene (`generation ~= self.Generation`) during the wait, call `RemoveAnimDict(animDict)` as soon as the load function returns
6. **4K junk texture and `A8R8G8B8` traps in `.ypt` files:**
   - A real file (`spakeffect3.ypt`) with only an `8 KB` spark effect embeds a `4096×4096 DXT5` texture no emitter uses, wasting **`32 MB` (`0x2000000`)** of `gfx` memory pages!
   - `xdd` family files found embedding uncompressed `A8R8G8B8` (4x larger than `DXT5`), non-power-of-two sizes (`300×300`, `500×500`, `1256×1256`), renaming the `.ypt` file without editing the inner `DICT`, and naming over standard game dictionaries (`scr_*`, `cut_*`, `des_*`), breaking explosion and cutscene effects server-wide

### 3.6 Stream file memory budgets (`.ydr`, `.ytd`, `.ypt` Budgets)

| File / system | Safe target (Target) | Hard Cap | Severe errors that must never happen |
| --- | --- | --- | --- |
| **Weapon model (`.ydr`)** | `4,500–22,000 tris` (`0.6–1.8 MB`) | `30,000 tris` (`4.0 MB`) | Raw AI model `> 50k tris`, dense LEGO studs around a shaft `37k tris`, no skeleton, or wrong `ChildParentIndices` size |
| **`Kill.Prop` 3D (`.ydr`)** | `150–2,500 tris` | `4,000 tris`, concurrent `<= 12` pieces | Leaving `CreateObject` behind after the effect, or not releasing `SetModelAsNoLongerNeeded` |
| **Weapon texture (`.ytd` / Embedded)** | `1024×1024` **DXT5** + full mipmaps (`~1.33 MB` raw) | `2048×2048` DXT1/DXT5 (`<= 5.5 MB`) | Empty `.ytd` of `66–257 bytes` (`texCount = 0`), non-power-of-two (NPOT) images, no mipmaps, or large `A8R8G8B8` |
| **Particle file (`.ypt`)** | `80–650 KB` (DXT5 POT sheets `128–512 px` + full mips) | `1.2 MB`, `<= 7 layers` per effect (`0` of `1,498` real files over 7) | Inner `DICT` name not matching the `.ypt` file name, clashing game prefixes (`scr_*`, `cut_*`, `des_*`), leftover orphan 4K textures or `A8R8G8B8` |
| **Concurrent live particles (`Active Alive`)** | Hold `<= 35`, Hit `<= 55`, Kill `<= 120` | Hold `<= 60`, Hit `<= 80`, Kill `<= 160` | `rate > 150/s` or `burst > 100` with long `life` on `Hold` until GTA V's central particle pool fills in 10v10 fights |

---

## 4. Pre-delivery acceptance checklist (Mandatory Pre-Ship Gate)

- [ ] **Blender**: `validate_model.py` passes `RESULT fail=0` for every piece (no unapplied transform, all slot bones present, no unweighted vertices, texture images power-of-two, orphan datablocks purged)
- [ ] **Binary `.ydr` / `.ytd`**: `scripts/inspect-ydr.ps1` passes `RESULT fail=0` for both main file and `_hi.ydr` (`Gun_GripR.qw != 1.0`, `ChildParentIndices` divisible by 8, `BoneTag` matching the `ElfHashUpperCase` table, `.ytd` has `texCount >= 1` with DXT5 mipmaps)
- [ ] **Binary `.ypt`**: `scripts/ptfx/ptfx.ps1 lint` gives `RESULT ok` (`0 ERROR`, `0 unexplained WARN`, `<= 7 layers`, world `gravity` used instead of `dir: "up"` on hand bones, `alive` budget within ceiling)
- [ ] **Client Lua**: every bone attach point checks `DoesEntityExist` + `boneIndex ~= -1` with fallback, `UseParticleFxAssetNextCall` sits next to `StartParticleFx*` in the same tick, no permanent pin of non-looped `.ypt`, and full release of `RemoveNamedPtfxAsset`, `StopParticleFxLooped` + `RemoveParticleFx`, `SetModelAsNoLongerNeeded`, `DeleteEntity`, `RemoveAnimDict`, `RemoveWeaponAsset` across all 5 state transitions including `onResourceStop`
- [ ] **System Check**: `scripts/check-skin.ps1 -SkinType <SkinType>` passes `RESULT fail=0`
