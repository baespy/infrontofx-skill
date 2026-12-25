# Debugging

## Flow

1. Reproduce with the smallest steps; note side (client F8 / server console / NUI devtools).
2. Read the first error, not the last. Lua errors print `@resource/path.lua:line`.
3. Check load order in `fxmanifest.lua` (nil `Core` / `Config` / module table = wrong order or missing `@1nfx_core/imports.lua`).
4. Verify event names match exactly on both sides (`scriptname .. ":SV:x"`).
5. Add temporary prints guarded by `Config.General.debug`; remove before shipping (house rule: no debug noise, no comments).
6. Fix, then re-run `node scripts/lint-resource.mjs <resource>`.

## Common Failures

| Symptom | Cause |
| --- | --- |
| `attempt to index a nil value (global 'Core')` | `@1nfx_core/imports.lua` missing from `shared_scripts`, or `1nfx_core` not started before this resource |
| `attempt to index a nil value (global 'Config')` | config file not listed or listed after core |
| `attempt to call a nil value (method 'X')` | method defined in a file that loads later, or typo in `:` vs `.` |
| callback never returns | server handler errored; check server console; `lib.callback.register` name mismatch |
| UI blank | `ui_page` path wrong, file missing from `files`, JS error (open `http://localhost:13172` NUI devtools) |
| cursor stuck after close | missing `SetNuiFocus(false, false)` on a close path |
| entity flickers / respawns | no retain distance hysteresis, or delete+create on every sync |
| works for host, not others | client-only state, missing server sync, wrong routing bucket |
| export returns nil | provider resource not started before consumer call; export not declared |

## Message To Cause

| Console text | Cause |
| --- | --- |
| `No such export <name> in resource <res>` | provider not started yet, wrong side, or the export is not declared; `exports[...]` itself is never nil |
| a bare `SCRIPT ERROR` from an export call with no message | the error is inside the provider; its message and traceback print under the provider resource |
| `event <name> was not safe for net` | the event came from the network and this resource never called `RegisterNetEvent` for it |
| `attempt to yield across a C-call boundary` | an await or `Wait` inside a `table.sort` comparator or `__gc` |
| `attempt to compare two table values` on `<=` | the metatable defines `__lt` only; add `__le` (server artifact 37346 and later) |
| `attempt to compare string with number` in a handler | `src <= 0` on a server-triggered event whose `source` is `""` |
| `Reliable network event overflow.` / `...size overflow: <event>` / `...state bag packet overflow.` | the client passed a rate limiter (`memory/engine-limits.md`); find the event in `netEventLog` and stop the sender |
| `ERROR 1054` on a join | a migration column was not added (missing grant); see `skills/common/database.md` -> Failure Modes |
| `server thread hitch warning` | the 50 ms server tick ran late: slow handler or synchronous loop, profile the server |
| `network thread hitch warning` | the send loop fell behind: event and state bag volume or host load, check `netEventLog` |
| a handler that sometimes does not fire | the sender is over `netEvent` (50 per second, 200 burst), the event is silently dropped |

## Tools

- `resmon 1` (client ms), `profiler record 500` + `profiler view`.
- `restart <resource>` and `ensure <resource>` in server console; watch for stop/start cleanup leaks (doubled blips/points = missing cleanup).
- NUI devtools: `nui_devtools` or remote debugging port in the FiveM client.

## What A Message Means

Read from the FiveM source or measured outside this server; not tested here.

- `Access denied` for `resmon`, `profiler` or `netEventLog` in F8: these are developer commands. Start the game with `+set moo 31337`. `cl_drawPerf` works without it.
- `FiveM has stopped responding (script deadloop)`: a client loop ran 45 seconds without a yield. Ask the player for the script stack in that message, it names the resource and the event.
- `native <16 hex digits>: exception at address ...`: a native crashed on a wrong argument. It ends only that thread or handler. Look the hash up with `node scripts/natives.mjs` and fix the argument instead of hiding it with `pcall`.
- `Tried to access invalid entity: N`: a server getter on a deleted handle. For handle `0` it returns 0 without this line.
- `Invalid ref call attempt`: a function that came from another resource is gone, because that resource stopped or the function was kept in a state bag.
- `Execution of function reference in script host failed`: the provider had just restarted and your `onResourceStart` handler used the old export. Move the call to `onServerResourceStart`.
- `Keeping existing #typ <name> as it is in use`: a changed `.ytyp` was not taken over by this client. It needs a reconnect.
- `unknown font file`: the `.gfx` was not streamed yet when `RegisterFontFile` ran. That name is lost until the player reconnects.
- `makeWheelFunction: No such entity` and `makeTrainFunction: ...` in F8: a wheel or train native got a dead vehicle.
- A blank error from an export means that it failed before its first yield. After a yield the real message does reach the caller.
- `netEventLog` is written before the size check and before the server's limiter: a `C->S` line proves only that the script called the native. `TriggerLatentServerEvent` never appears. Print in the server handler.
- Log the whole reason in `playerDropped`. After a timeout it can list up to 7 of the largest packets that were not confirmed, by event name and size: the largest is the first suspect.
- A state bag update dropped by the limiter is logged on the channel `sbag-update-dropped`.
- "Works for me, not for others" on a networked entity: compare the routing bucket and the scope of both players first, and print `NetworkGetEntityOwner` at the moment of use, not at creation.
