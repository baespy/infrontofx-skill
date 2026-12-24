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
