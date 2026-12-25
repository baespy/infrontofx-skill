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

## Calls By Hash, Vectors, Silent Limits

Read from the FiveM source or measured outside this server; not tested here.

- A native that returns nothing gives `false` or the number `2146290430` in Lua. Never branch on it.
- Text returns can be `nil`: check before joining or hashing them.
- Pointer outputs come back as extra return values, in order, after the normal one, and are not in the argument list: `local found, z = GetGroundZFor_3dCoord(x, y, z, false)`. When the only pointer is the last parameter, a start value can still be passed there.
- By hash the outputs are asked for: `Citizen.PointerValueInt()`, `Citizen.PointerValueFloat()`, `Citizen.PointerValueVector()`. With one of them only the outputs come back; add `Citizen.ReturnResultAnyway()` to get the return value first.
- Other return types by hash: `Citizen.ResultAsFloat()`, `Citizen.ResultAsString()`, `Citizen.ResultAsVector()`, `Citizen.ResultAsLong()`.
- `Citizen.PointerValueFloatInitialized(v)` ignores `v` and starts at 0.0.
- Count the arguments. Missing ones at the end become `0`, one left out in the middle moves all later ones, and `nil` counts as `0`: a misspelled variable gives no error. Write defaults out.
- A string in an integer parameter is passed as an address, never read as a number: `tonumber` ids from `GetPlayers()`, from commands and from the page first. `bucket / 2` is a float, so use `//`.
- Whole numbers above 32 bits lose their upper half in natives the runtime does not know and in arguments behind the known ones. Pass them as text or in two halves.
- `IsDuplicityVersion()` is `1` on the server and `false` on the client: `if IsDuplicityVersion() then`, never `== true`.
- The parts of a vector are float32: `vector3(0.1, 0.0, 0.0).x == 0.1` is false. Compare positions with a tolerance, `#(a - b) < 0.01`.
- `v.x = 5.0` raises `attempt to mutate a vector value`: vectors are values, so make a new one. `a * b` works part by part and is no dot product, and `<` between vectors is an error.
- A vector works as a table key by value, after rounding to float32; a NaN part raises an error.
- With `use_experimental_fxv2_oal` a float in an integer parameter is cut off instead of misread, and a Cfx getter that ends early can return the bits of its first argument instead of 0: check indexes yourself.
- The game silently skips calls with an index that is too large and returns 0 or `false`: component above 11 in `SetPedComponentVariation` and its getters, window above 7, hour above 23 or minute and second above 59 in `NetworkOverrideClockTime`. Midnight is `0`.
- `SetBit`, `ClearBit`, `SetBitsInRange`, `StringToInt` and `SetInstancePriorityMode` are switched off in FiveM and return 0. Use `|`, `&`, `~`, `<<` and `math.tointeger`.
- Server natives that create something take the model hash directly: no `RequestModel` on the server.
