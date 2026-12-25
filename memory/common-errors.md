# Common Errors

Recurring mistakes with the exact symptom and the fix. Every entry has `Date:` and `Game build:`. Entries marked (external) were imported from public outside notes and not reproduced here.

### Lua not precedence in comparisons

- Date: 2026-11-27
- Game build: any (pure Lua)
- Symptom: `if not attach[tostring(i)] == true then` never behaves as intended.
- Cause: `not` binds tighter than `==`, so it reads `(not attach[...]) == true`.
- Fix: `attach[tostring(i)] ~= true`, or `not (a == b)`. Lint rule `not-precedence` flags `not x ==` and `not x ~=`.

### Comparing tables with <= after the 5.3 compatibility option was dropped

- Date: 2026-11-27
- Game build: server artifact 37346 or a little later, and newer (external, corrected 2026-12-16)
- Symptom: `attempt to compare two table values` from `a <= b` on objects that compared fine on an older artifact.
- Cause: the metatable defines `__lt` only; the server no longer emulates `a <= b` as `not (b < a)`.
- Fix: define `__le` next to `__lt` on every metatable that sorts or compares objects.

### Server-sent framework event never reaches a plain AddEventHandler

- Date: 2026-11-27
- Game build: any (external, FiveM 3095)
- Symptom: a client resource never reacts to `esx:playerLoaded` or `1nfx_core:playerLoaded` on join; it works after restarting that resource.
- Cause: net-event safety is per resource runtime. An event sent with `TriggerClientEvent` reaches only resources that called `RegisterNetEvent` for that name themselves; the provider registering it does not cover others.
- Fix: `RegisterNetEvent(name, ...)` in every listening client resource, and keep a start-time `Core.IsPlayerLoaded()` check for the restart case.

### Per-frame step tied to FPS

- Date: 2026-11-27
- Game build: any (external, FiveM 3095)
- Symptom: a marker fade or hold timer runs faster or slower with the player's FPS.
- Cause: a `Wait(0)` loop adds a fixed step per frame (`remaining -= 10`); `GetGameTimer()` is milliseconds, so ms-based sine inputs flicker.
- Fix: scale by `GetFrameTime()` (seconds): `remaining = remaining - GetFrameTime() * 1000.0`, sine inputs from `GetGameTimer() / 1000.0`. A loop that can `break` also resets its running flag.

### Asset wait with no timeout

- Date: 2026-11-27
- Game build: any
- Symptom: a thread hangs forever and the prop or animation never appears.
- Cause: `while not HasModelLoaded(model) do Wait(0) end` with a hash that never loads.
- Fix: validate the hash (`IsModelValid`, `IsModelInCdimage`), bound the wait with a deadline, or use `lib.requestModel(model, 5000)`. Lint rule `asset-wait-unbounded`.

### Player existence checked with GetPlayerIdentifiers

- Date: 2026-11-27
- Game build: any
- Symptom: an admin grant to an invalid id passes the existence check.
- Cause: `GetPlayerIdentifiers(id)` returns a table, which is truthy even when empty.
- Fix: `GetPlayerName(id)` or `DoesPlayerExist(id)`, and `id > 0`.

### Export that returns nil first

- Date: 2026-11-27
- Game build: any (external; local `scheduler.lua` packs and unpacks export returns)
- Symptom: the caller of `return nil, "reason"` gets neither value.
- Cause: returns travel packed and unpacked, so a `nil` first value leaves a hole.
- Fix: `return false, "reason"`.

### Semicolon in a cfg comment

- Date: 2026-11-27
- Game build: artifact 38781 (external)
- Symptom: `No such command the.` at every boot, or a comment that runs a real command.
- Cause: the console splits commands on `;` before it strips comments, so the text after `;` is a command.
- Fix: no `;` in `.cfg` comments. Find them with `grep -n ';' *.cfg | grep '#'`.

### ensure of a generic category name

- Date: 2026-11-27
- Game build: artifact 38781 (external)
- Symptom: `ensure [maps]` also starts cfx-server-data's `[gamemodes]/[maps]` resources, which then throw script errors.
- Cause: `ensure [name]` starts every resource under any folder with that name at any depth.
- Fix: give an ensured category a project-unique name.

### Missing entity guards

- Date: 2026-11-27
- Game build: any
- Symptom: natives called on a handle that no longer exists (deleted by the game, streamed out, removed by another resource).
- Fix: `DoesEntityExist(entity)` before reading, attaching, detaching or deleting, especially in cleanup and reattach loops.

### Smoothing that depends on the frame rate

- Date: 2026-12-25
- Game build: any
- A smooth approach in a frame loop also needs the frame time: `value = value + (target - value) * (1 - (1 - speed) ^ (GetFrameTime() * 60.0))` instead of `* speed`.
