# CLAUDE.md - infrontofx

This repo, and any FiveM workspace it is installed in, uses `infrontofx` as the standard for FiveM Lua resources and NUI/DUI. Read `SKILL.md` first: its Auto-route table says which skill each task loads, without waiting for the owner to name one. Then open only the files that task needs. Reply to the owner in Thai; write skill docs in English.

## Rules that never bend

1. Client and server files start with `local scriptname = GetCurrentResourceName()` (when used) and one module table `local Name = {}`, or one global module name when it spans files. Pure logic both sides need goes to `core/sh_<domain>.lua` in `shared_scripts` as `<Name>Shared = {}`, inherited with `setmetatable(..., { __index = <Name>Shared })`; never twin `cl_<x>.lua` + `sv_<x>.lua` copies. `shared_scripts` loads `"@1nfx_lib/init.lua"` first, then `"@1nfx_core/imports.lua"`. The framework is the global `Core`, never `es_extended` directly, never `@ox_lib/init.lua` or `@er_lib/init.lua`.
2. OOP only: every function is `function Module:Method()`. No file-level `local function`, no file-level constants (`local X_Y = 1`), no alias for a resource name. Event handlers and threads only call methods.
3. No `FC` table and no `config/function/`: exports and events are called directly inside methods in `core/`.
4. `Config` lives in `config/config.lua` (`Config.General`, `Config.Text`), read directly without a file-level local. `Config = {}` once, then direct sub-tables; never `Config.X = Config.X or {}`, `if not Config.X then Config.X = {} end` or merge loops. No global state, no dead keys or config files that `core/` does not read.
5. No comments in any language (Lua, JS, CSS, HTML).
6. Events: `scriptname .. ":SV:action"` / `scriptname .. ":CL:action"`; the first line of a server handler is `local src = source`.
7. `1nfx_lib` is the only shared runtime (`lib`, `cache`, `require`, `SetInterval`, `ClearInterval`; details in `skills/common/1nfx-lib.md`). Gameplay scripts never call `lib.notify`, `lib.progressBar`, `lib.progressCircle`, `lib.showTextUI`, `lib.hideTextUI`; they use the server's UI exports.
8. The server decides every value (items, money, prices, rewards, cooldowns, distance, routing bucket), validates payloads, throttles and blocks duplicates.
9. NUI: `{ action, data }`, `uiReady` handshake, `cb` once per callback, `textContent`, `--px` scaling on 1920x1080.
10. Clean up fully in `onResourceStop` and `playerDropped`.
11. Secrets stay in server-only files and never enter a repo.
12. Manifests have no `dependencies`/`dependency` and no `escrow_ignore`. No micro-resource for what a main module already owns, and no `ensure <resource>` in `server.cfg` for something inside an ensured `[category]`, unless order must be forced.
13. No fixed UI look: colours, fonts, shapes, layout and motion are designed per page from what the page is about (`ui-forge/references/direction.md`). Fixed is only what makes a page work in the game (`skills/ui/foundation.md`).

## Working on this pack

- Budgets: root `SKILL.md` 10 KB, each sub-skill 8 KB, descriptions 450 characters; long text goes to `references/`.
- Before saying done: `node scripts/validate-skill.mjs` and `node scripts/test-pack.mjs`.
- Routing words live in `hooks/skill-routes.tsv`; add a case to `tests/hooks/cases.tsv` with every change.
