# Native Gotchas

### BOOL returns: what the manifest decides

- Date: 2026-12-25 (replaces three older notes that disagreed)
- Game build: any
- Symptom: `== 1` never matches in one resource, `== true` never matches in another, and `if value then` is always true in a third.
- Cause: with `use_experimental_fxv2_oal` in the manifest a named native returns a real `true` or `false`. Without it, and always with a bare `Citizen.InvokeNative`, it returns `1` or `false`. Only `Citizen.ResultAsInteger()` gives `1` or `0`, and `0` is truthy in Lua. `IsVehicleTyreBurst` gave `true` on this server on 2026-11-23, which fits a manifest with that flag (not checked).
- Fix: test with `if value then`, never `== 1` or `== true`. With `ResultAsInteger` compare `~= 0`.

### Float subtype required

- Date: 2026-10-18
- Game build: any
- Symptom: native ignores value or behaves oddly when passed `1`.
- Cause: integer subtype passed to a float param via InvokeNative.
- Fix: literal `1.0` or `value + 0.0`.

### AddBlipForArea ignores short range

- Date: 2026-10-18
- Game build: any
- Symptom: area blips visible across the map despite `SetBlipAsShortRange(blip, true)`.
- Fix: create/remove area blips by distance from the player.

### SetPedHeadBlendData + mask components crash

- Date: 2026-10-18
- Game build: any
- Symptom: client crash when applying freemode head blend and certain masks in one bulk sequence.
- Fix: apply in steps, gate risky masks, provide fallback.

### HasPedGotWeapon return type

- Date: 2026-10-18
- Game build: any
- Symptom: inconsistent truthiness.
- Fix: `owned == true or type(owned) == "number" and owned ~= 0`.

### Ptfx asset reload cost

- Date: 2026-10-18
- Game build: any
- Symptom: hitch when many world objects play effects simultaneously.
- Fix: cache loaded assets on the controller (`LoadedPtfxAssets`) and re-request only when `HasNamedPtfxAssetLoaded` is false.

### FiveM CEF full-screen backdrop-filter black screen

- Date: 2026-10-26
- Game build: 3095
- Symptom: NUI covers the entire screen with solid pitch-black when opening a menu or HUD overlay.
- Cause: CSS `backdrop-filter: blur(...)` on `body`, `body::before`, or a `position: fixed; inset: 0` wrapper samples the NUI transparent backbuffer instead of the GTA V 3D framebuffer.
- Fix: Set `backdrop-filter: none !important` on full-screen wrappers and use `TriggerScreenblurFadeIn(250)` / `TriggerScreenblurFadeOut(250)` in client Lua to blur the game world behind NUI.

### RegisterKeyMapping ignores updated default key for existing command name

- Date: 2026-10-26
- Game build: 3095
- Symptom: Changing `toggle_key` in `config.lua` (e.g. from `"K"` to `"J"`) does not respond to the new key in-game.
- Cause: FiveM caches keybindings per command name in the player's local `fivem.cfg` on first registration and ignores subsequent default key changes for that same command name.
- Fix: Append the lowercase key to the registered keymapping command name (`local keyCmd = baseCmd .. "_" .. string.lower(key)`) while keeping `baseCmd` registered for manual console/chat use.

### Named natives return Lua booleans

- Date: 2026-11-23
- Game build: any
- Symptom: `IsVehicleTyreBurst(...) == 1` was always false, so the HUD burst-tyre indicator never lit.
- Cause and fix: BOOL returns, first entry of this file. Plain truthiness is right in both modes.

### Linter crashes on paths with brackets

- Date: 2026-11-23
- Game build: any
- Symptom: `lint-resource.mjs` crashes when given an absolute path that contains `[...]`.
- Fix: run it from the category folder with the bare resource name, or with a relative path from `mainserver`.

### Wheel X offset resets every frame

- Date: 2026-11-24
- Game build: any
- Symptom: stanced wheels flicker back to stock track width when the stance loop runs slower than the frame rate.
- Cause: GTA resets `SET_VEHICLE_WHEEL_X_OFFSET` every frame (the native declaration says so).
- Fix: keep the per-frame apply, but only for cars that need it: the player's own car, and on-screen cars within about 30 m (1nfx_customshop).

### HasStreamedTextureDictLoaded has no hash form

- Date: 2026-11-24
- Game build: any
- Symptom: trying to pre-hash texture dictionary names for streaming polls gains nothing.
- Cause: the native only takes a string, passed by pointer with no allocation per call. `HasModelLoaded` already takes a precomputed `joaat`.
- Fix: cut the number of polls instead (1nfx_roadblack: skip applied entries, slower scan, fewer applies per frame).

### AddReplaceTexture overwritten by +hi / +hidr HD TXD bind

- Date: 2026-11-27
- Game build: 3095
- Symptom: a district road TXD (e.g. `koreatownrd`) stays vanilla grey right beside black `globalroads` decals after approaching or flying in fast, even though `AddReplaceTexture` ran when the base TXD streamed in at distance.
- Cause: GTA V streams `<base>+hi` / `<base>+hidr` closer to the camera and binds HD texture pointers onto the base `pgDictionary<grcTexture>` (`CHDTxdAssetBinding`), overwriting prior `AddReplaceTexture` entries while `HasStreamedTextureDictLoaded("<base>")` stays true (and `HasStreamedTextureDictLoaded("<base>+hi")` may not surface reliably). Unbinding HD when moving away also reverts pointers.
- Fix: link `<base>` <-> `<base>+hi`/`+hidr` pairs, re-apply `<base>` whenever its `+hi`/`+hidr` finishes applying or unloads, plus schedule a short post-apply HD settle (`1500 ms`) and lightweight movement/stop resync on already-loaded active pairs (1nfx_roadblack).

### GetEntityModel returns 0 inside entityCreating

- Date: 2026-11-27
- Game build: reported for FiveM artifact 30707 (client-created vehicles, citizenfx/fivem#4053), RedM 1491 (peds and objects, #2944, #2241); taken from an outside source, not reproduced on this server
- Symptom: `GetEntityModel(entity)` is `0` for a valid network entity while `entityCreating` runs, so a model allowlist rejects legitimate entities.
- Cause: creation data may not have reached the server when the event fires.
- Fix: never reject or `CancelEvent()` on a `0` model. Check what is known at creation (type, source, routing bucket) and recheck the model in `entityCreated` or a thread keyed by the handle; once the entity exists it cannot be cancelled, so delete it after `DoesEntityExist` if the recheck fails. Never `Wait` inside `entityCreating`.

### Named native BOOL returns: conflicting evidence

- Date: 2026-11-27
- Game build: any
- Symptom: two sources disagree. This server (2026-11-23, `IsVehicleTyreBurst`) saw `true` and `false` from a named native, so `== 1` never matched. an outside source reports `1` or `false` from named natives and bare `Citizen.InvokeNative`, and `1` or `0` with `Citizen.ResultAsInteger()`, where `0` is truthy.
- Cause: the manifest flag `use_experimental_fxv2_oal` (first entry of this file).
- Fix: test BOOL with plain truthiness (`if native(x) then`) for named natives, never `== true` or `== 1`; with `ResultAsInteger` compare `~= 0`. Print `type(native(x))` once on the running build before writing a stricter comparison.

### Server InvokeNative with a game hash returns nothing

- Date: 2026-11-27
- Game build: any
- Symptom: `Citizen.InvokeNative(<game hash>, ...)` on the server returns `false` or nothing and never errors.
- Cause: server natives, including the OneSync entity set, are registered under Cfx hashes; a client game hash hits no handler.
- Fix: use the named server native or move the call to the client.
