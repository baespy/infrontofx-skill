# Natives

## Name Conversion

- Docs `GET_ENTITY_COORDS` -> Lua `GetEntityCoords`.
- Leading underscore names drop the underscore.
- Hash-only natives: `Citizen.InvokeNative(0x1234ABCD, ...)`. Name the call site through a module method (`self:SetPedFlagX(ped)`) instead of a comment. A hash-only name also exists as a global, `N_0x1234abcd...`.
- The conversion is `lower`, `0x` to `n_0x`, each `_` before a letter collapses into that letter uppercased, first letter uppercased. An `_` before a digit does not collapse (`..._INDEX_2` becomes `...Index_2`); when a call is `nil`, check `type(FunctionName)` in the console. A name newer than the artifact's codegen needs `Citizen.InvokeNative` with the doc hash, on the client only.
- On the server `Citizen.InvokeNative` with a game hash hits no handler and silently returns nothing: server natives (including the OneSync entity set) use Cfx hashes.
- Official reference: https://docs.fivem.net/natives/

## Return Values

- BOOL from named natives and bare `Citizen.InvokeNative` is `1` or `false` (a real boolean in a resource with `use_experimental_fxv2_oal`): test with `if` and `not`, never `== true` or `== 1`.
- Integer, hash and handle parameters need integer-subtype numbers: a float arrives as its bit pattern, so `5.0` becomes `1084227584`.
- Some natives return `false` or `0` for missing entities; always check `entity ~= 0 and DoesEntityExist(entity)`.
- An integer return through `InvokeNative` needs `Citizen.ResultAsInteger()` so a real `0` is not read as `false`; with it a BOOL is `1` or `0`, and `0` is truthy. Named natives were reported to return `1` or `false` for BOOL in one source and `true` or `false` in another (`memory/native-gotchas.md` -> Named native BOOL returns: conflicting evidence), so test with plain truthiness (`if native(x) then`), never `== true` or `== 1`, until the call is checked on the running build.

## Floats

- Float params must be float-subtype numbers: `1.0`, not `1`. Coerce computed values: `heading + 0.0`.
- Vectors: `vector3(x + 0.0, y + 0.0, z + 0.0)` when building from integers.

## Hashes

- `` `prop_box_wood01a` `` (compile-time joaat) or `joaat("prop_box_wood01a")`.
- Compare hashes to hashes. Material hashes and model hashes can be negative ints; store them as given in config.
- Write the hash or bone index literal at the use site (no file-level constants); a table shared by several methods is a module field.

## Asset Loading

```lua
lib.requestModel(model, 5000)
lib.requestAnimDict(dict, 5000)
lib.requestNamedPtfxAsset(asset, 5000)
```

- Release after use: `SetModelAsNoLongerNeeded(model)`, `RemoveAnimDict(dict)`, `RemoveNamedPtfxAsset(asset)` when the resource no longer needs them.
- Cache loaded ptfx assets on the module to avoid re-requesting every effect.

## Entities

- Local prop: `CreateObject(model, x, y, z, false, false, false)` then `FreezeEntityPosition(obj, true)`, `SetEntityCollision` as needed.
- Ground placement: `GetGroundZFor_3dCoord(x, y, z + 1.0, false)` or a shape test; validate material against `Config` material hash sets.
- Delete: `if DoesEntityExist(obj) then DeleteEntity(obj) end` (multi-line in real code).
- Delete entities when leaving the area or when the resource stops.

## Server-side Natives

Server Lua has a reduced native set (OneSync server natives): `GetEntityCoords`, `GetPlayerPed`, `GetEntityRoutingBucket`, `SetEntityRoutingBucket`, `CreateObjectNoOffset`, `DeleteEntity`, `GetPlayerIdentifierByType`, `IsPlayerAceAllowed`. Do not call client-only natives on the server. Many setters are only a request to a client: `skills/common/server-facts.md`.

## Verify Before Use

When unsure of a native's parameters or game-build availability, check https://docs.fivem.net/natives/ and record confirmed quirks in `memory/native-gotchas.md`.
