# New Resource Checklist

1. Scaffold: `node scripts/new-resource.mjs <name> --destination <resources folder>`.
2. Rename check: client module `Name`, server module `NameServer`, no author prefix. One module table per side, declared as a `local` on the first line after `scriptname`.
3. `fxmanifest.lua`: `lua54 "yes"`, `@1nfx_lib/init.lua` first in `shared_scripts` then `@1nfx_core/imports.lua` (never `@ox_lib/init.lua` or `@er_lib/init.lua`), `config/*.lua` after them (followed by `core/sh_*.lua` only when pure logic is genuinely shared across both sides), `core/cl_*` in `client_scripts`, `core/sv_*` in `server_scripts`, and `files` listing only the html files the page actually references. No `dependencies`, no `escrow_ignore`, no experimental OAL by default.
4. `config/config.lua`: `Config.General` (snake_case), `Config.Text` for every player string, commands configurable.
5. Optional split datasets in `config/config.<domain>.lua` when a dataset is large. Read `Config` directly in `core/*` without fallback chains.
6. Integration code (notify, text UI, money, items, logs) is written directly inside `core/` as methods of the module (`Module:Notify`, `Module:GetMoney`). Framework access goes through the global `Core` from `@1nfx_core/imports.lua` (ESX-compatible); never `exports["es_extended"]:getSharedObject()`.
7. Server: `ServerState` maps, throttle and in-flight lock for value actions (or `lib.guard` helpers: `throttle`, `withLock`, `toAmount`, `isNear`), `lib.callback.register` handlers that only call a method.
8. Client: `lib.points` / `lib.zones` / `lib.grid` (and `lib.spawn` for tracked local props/peds/blips), prompt shown on enter and cleared on exit, direct `PostNUI`. In `lib.points` callbacks `self` is the point, so call the module by name.
9. NUI: `nui_callback_strict_mode "true"` in the manifest, `uiReady` handshake that answers with the present state, `{ action, data }`, `cb` once on every path, ESC close, `textContent` only, `--px`, a look designed for this page (`ui-forge`). `RegisterNUICallback` handlers only call a module method.
10. Cleanup: `onResourceStop` (points, blips, entities, DUI, focus, text UI) and `playerDropped` (`[src]` maps), both handlers only calling a method.
11. Persistence (if any): `install.sql`, dirty save, save on `playerDropped` and on the first restart warning, and in `onResourceStop` one batched write without await (an await there never comes back).
12. Code style: zero comments in Lua/JS/CSS/HTML, only methods (`function Module:Name()`), no top-level `local function`, no file-level constants (literals at the use site, shared tables as module fields), no abbreviated resource-name variables, top-of-file locals limited to `scriptname` and the module table, events named `scriptname .. ":SV:<name>"` / `scriptname .. ":CL:<name>"`.
13. Run `node scripts/lint-resource.mjs <resource>` - zero errors.
14. Test: start, restart twice (no duplicate blips/points), spam the action, disconnect mid-action, wrong bucket, far distance.
15. Boundary list: `node scripts/audit-tools.mjs ledger <resource>` prints every net event, callback, NUI callback, command, export and SQL call. Each server entry validates its payload, and events the server raises (`playerDropped`, `1nfx_core:playerLoaded`) use `AddEventHandler`, not `RegisterNetEvent`.
16. Plan the `server.cfg` line (after `oxmysql`, `1nfx_lib`, `1nfx_core`, inside an ensured `[category]` when one exists) and the test on a build you have pinned; a native newer than the pinned build gets a build check and a fallback.
