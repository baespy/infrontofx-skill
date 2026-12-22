# House standard (full text)

The owner's full rule text, examples and lessons, moved here from `SKILL.md` on 2026-11-24. `SKILL.md` keeps the short form under Hard rules and loads first; this file is the long form. When a rule changes, update both.

## Principles

1. Rewrite in the best and smoothest way while the behavior players see stays the same
2. Every new lesson and order from the owner must be recorded in the skill
3. Split scripts that are bundled together and have duplicate systems, keeping behavior the same
4. No comments in code
5. No `config/function` folder and no `FC` table; write directly into `core/`
6. No variables abbreviating the resource name, no file-level `local function`, must be OOP (module methods)
7. No file-level constants; write the actual value at the point of use
8. Optimize every resource while keeping the same behavior
9. Secrets must stay server side only, never sent to the client
10. Vulnerabilities and slow spots confirmed from code may be fixed without asking, then reported after the fix with the changed behavior, except matters needing new data or a design decision (owner's order 2026-11-23)
11. Use no more than 1-2 sub agents at once, never let an agent spawn its own sub agents, and no large workflows, because the usage limit runs out mid-task (owner's order 2026-11-23)

## Per-resource steps

1. Read every file of the resource and grep for external users: resource name, exports, event names, NUI callbacks
2. Back up to `_backup/<YYYY-MM-DD>/<resource>` before editing (the project has no git)
3. Rewrite per the rules below; never change what others call: export names, event names, `Config` keys, NUI payload shape, DB table/column names
4. Optimize per the "Optimize" section
5. Delete dead things (files never loaded, callbacks nobody calls, preview/mock modes) only after confirming with grep
6. Recheck: every original event/export/callback still exists, `\bFC\b` = 0, `^local function` = 0, no `--`, count of `function|if|do|repeat` equals `end|until`, brackets balanced
7. Update the progress log, then continue with the next one

## File layout

```
fxmanifest.lua
config/config.lua     values the owner tunes
core/cl_main.lua
core/sv_main.lua
```

- For large resources split `core/` by duty (`cl_<feature>.lua`, `sv_<feature>.lua`), one topic per file
- manifest: `lua54 "yes"`, first entry in `shared_scripts` is `"@1nfx_lib/init.lua"` followed by `"@1nfx_core/imports.lua"` (replacing `ox_lib`, `er_lib`, `cfxlua-require`), `files` lists only files the web page actually references; no `dependencies`/`dependency`, `escrow_ignore`, `author`, `description`, `version` (owner's order 2026-11-27); set start order in `server.cfg`
- Pure logic truly shared by client and server (e.g. zone math, time conversion, codec, formula normalization) goes in `core/sh_<domain>.lua` under `shared_scripts` as `<Module>Shared = {}`, bound with `setmetatable(Module, { __index = <Module>Shared })` on both sides; never copy identical twin files `cl_<x>.lua` + `sv_<x>.lua`, and never put a helper used by only one side into `sh_*.lua`
- Never split lookup tables or small helpers into a separate resource when the main module already has them, and never `ensure <resource>` individually again in `server.cfg` when it is in an already `ensure`d `[category]` folder, unless it truly must start before that category
- Exports declared with `exports("name", fn)` in code need not be repeated in the manifest

## OOP only

Do not write this:

```lua
local TEXTUI = "1nfx_textui"
local HEAD_BONE = 31086

local function showHold(options)
    return exports[TEXTUI]:ShowHold(options)
end
```

Write this:

```lua
local Airdrop = {
    ServerState = {},
    PlayerState = {},
}

function Airdrop:Notify(label, notifyType)
    TriggerEvent("pNotify:SendNotification", { text = label, type = notifyType or "info" })
end

function Airdrop:Open()
    if exports["1nfx_processbar"]:getIsDoingAction() then
        return
    end
    self:Notify("...", "error")
end
```

- No variables abbreviating resource names; write the full name at the call site
- No file-level constants such as `local REFRESH_INTERVAL = 1000`; write `Wait(1000)` at the point of use
- No file-level Config abbreviation; write `Config.General.x` at the point of use; if used heavily in a loop, pull it into a local inside that method
- Data tables shared by several methods are module fields (`Module.Kinds = {...}`), not file-level `local`
- The only `local`s allowed at file top: framework variable, `scriptname`, module table
- No file-level `local function`; every function is a method called via `self:` or the module name
- One-line wrappers (calling an export or event directly) are unnecessary; write the real call where used
- Make a method when there is real logic (pcall, nil check, `GetResourceState` check, computation) used in more than one place
- `local function` nested in a method (closure) is allowed
- The main module is one table with `ServerState` (data from server) and `PlayerState` (own-side state)
- Event handlers and threads only call methods; no logic inside handlers
- In `lib.points` callbacks (`nearby`, `onEnter`, `onExit`) `self` is the point, not the module; call via the module name

## Lua rules

- No comments
- `local scriptname = GetCurrentResourceName()` and event names are `scriptname .. ":SV:<name>"` / `scriptname .. ":CL:<name>"`
- Only allowed globals: `Config` and the resource's module tables (`Module` / `ModuleServer`, and `<Module>Shared` in `core/sh_*.lua` when logic is shared by both sides)
- Declare `Config = {}` once in `config/config.lua`, then assign each subtable directly (`Config.General = { ... }`, `Config.Text = { ... }`); never write `Config.X = Config.X or {}`, `if not Config.X then Config.X = {} end` or nested default-merge loops in config files; list config files in the manifest in real load order, no globs
- Never leave dead keys or files in `config/` that `core/` does not actually read, and never create separate config files for internal tuning or simulation modes not meant for the server owner to adjust
- Format tables in `config/` for readability (owner's order 2026-11-27): a table with 3 or more members, or with a non-empty nested table, or longer than 100 characters, puts 1 member per line, opening brace at the end of the same line, closing brace on its own line, trailing comma on every member; short tables of 1-2 members (`{ 0, 24 }`, `{ admin = true, superadmin = true }`, `{ coords = vector3(...), radius = 25.0 }`) may be on one line
- Logs and rewards (owner's order 2026-11-27): log event names, colors, template text and resource names are literal values in the method that sends the log, not config keys; reward/received-item tables live in `config/config.lua` shared by both sides, no separate reward-only `config.server.lua`; `config.server.lua` may hold only secrets (webhook, token, channel id, answers the client must not see) and anti-cheat check values; if empty, delete the file and its manifest line
- No global state variables such as `itemCount = itemCount or {}` or `scriptname = GetCurrentResourceName()` in config files; keep them as module fields (`Module.PlayerState.itemCount`) and have each file that uses it declare its own `local scriptname`
- Check for file-level constants with the regex `(?m)^local [A-Z][A-Z0-9_]* = `; it must find nothing
- Fetch `xPlayer` once per task, then nil-check before use
- Remove unnecessary multi-layer fallbacks, leaving the single path the server's framework actually has
- The server always verifies itself (position, inventory, cooldown), never trusts client values, and throttles events the client can fire
- Code using `+=` or `//` needs `lua54 "yes"` in the manifest

## Optimize

Results players see must stay the same; if optimizing changes behavior, write it in the report

Client:

- Use `lib.zones` / `lib.points` / `lib.grid` (stationary-skip + squared distance) and `lib.spawn` (`prop`, `ped`, `blip`, `pointProp`, `pointPed`, `clearAll`) instead of hand-written distance loops and entity management
- `Wait(0)` only when truly needed (inside a zone, menu open, keys must be disabled); otherwise use the longest interval that gives the same result
- Heavy work in per-frame loops (inventory lookup, entity counting, export calls) needs an interval
- Send NUI only when values change, and never send the same data from two loops
- Never create a new thread for each NUI send
- Use `1nfx_lib`'s `cache` (`ped`, `coords`, `vehicle`, `seat`, `weapon`, `playerId`, `serverId`, `pauseActive`) instead of repeated native calls
- Values unchanging in a loop (config, label, hash) are fetched and stored outside the loop
- Compare distances with squared values; no `#(a - b)` in frequent loops
- After loading a model/anim use `SetModelAsNoLongerNeeded` / `RemoveAnimDict`, and delete entities on leaving the area or resource stop

Server:

- No DB queries in loops; use an in-memory cache and write back periodically
- Merge multiple `while true` into one central loop with per-topic counters, then sleep long when there is no work (`next(sessions)` is nil), waking with a `promise` from where state is created
- Call each tick of the merged loop through `pcall` and print the tick name on failure
- Broadcasts to everyone use `TriggerClientEvent(event, -1, ...)`, batched in rounds (debounce)
- Request/response uses 1-packet `lib.callback` instead of an event round-trip pair; use `lib.guard` (`throttle`, `isThrottled`, `lock`/`unlock`/`withLock`, `toAmount`, `isNear`) and `1nfx_lib` data structures (`lru`, `heap`, `ringbuffer`)
- Per-player tables must be cleared in `playerDropped`
- Before fixing FPS/network issues always measure first (`resmon`, per-resource network counters), then compare before and after in the same scenario

Files:

- Remove unreferenced images, sounds, svg from `files`
- If image names come from an owner-editable `Config`, keep the glob; never turn it into a fixed list

## Edit levels

- Small resource (core total no more than about 30KB): rewrite whole core files
- Large resource already in the standard structure: do not retype all logic; move existing code into core as methods, delete dead code, optimize truly slow or wrong spots, and state in the report which parts are unchanged
- Obfuscated resources: do not touch any file or the manifest

## FC migration

1. Find the `FC.*` that core actually calls with the regex `\bFC\.\w+`; delete those nobody calls
2. One-line wrappers: replace call sites with the real call; ones with logic become module methods
3. Before naming a method, check it does not clash with an existing one
4. When replacing by regex use `(?<![\w.:])name\(` to avoid hitting other field or method names
5. Delete the `config/function` folder and remove it from `fxmanifest.lua`

## Field lessons

- Before deleting a callback/event/export, grep the whole project, including web build files and test files
- Compare the lists of `RegisterNetEvent` / `AddEventHandler` / `RegisterNUICallback` / `lib.callback.register` / `RegisterCommand` / `exports(` against the backup before and after editing; verify every called method is defined
- If a `local function` is declared before the module table, move the table to the top first; never add a second `local X = {}`, because assigning the table later wipes the methods
- `function Name() ... end` followed by `exports("Name", Name)` can become `exports("Name", function(...) ... end)` to leave no global
- A global module name can become `local` when the module has one file and nothing references it across resources (grep `loadfile` and core file names first)
- JS exports that Lua calls via `exports[scriptname]` must not be renamed
- When counting keywords during checks, strip string literals and comments first
- Batch edits with a script that does exact `Replace` and throws if not found or count mismatches; check the text is not null before writing the file
- Lua files may mix CRLF and LF; normalize to LF before `.Replace` of multi-line text
- In PowerShell: paths containing `[ ]` always use `-LiteralPath`; never name helper functions that clash with aliases (`rd`, `mv`, `R`); use `[IO.File]::WriteAllText(path, text, [Text.UTF8Encoding]::new($false))` to avoid a BOM
- Before changing auto-loaded stream files (`stream/`), no need to put them in `files`
- Systems duplicated across resources (culling, graphics/FPS) should have one owner; before adding a new sync system, grep for the existing one first

- State that must vanish on logout (e.g. school/team choice per round) need not go to the DB: keep in `ServerState` + `Player(src).state`, clear on `1nfx_core:playerLoaded`, and at resource start read back from online players' `Player(src).state` so it survives a resource restart
- The `theme/ui.js` shared by all UIs has only `BillieSound.click`/`hover`; resource-specific sounds (tick, reveal) must be played in that page's class; calling a missing method throws and the animation freezes
- `lib.callback.register(name, function(src, ...))` receives `src` as a parameter; no `local src = source` needed (that rule applies only to `RegisterNetEvent`)
- `provide "x"` in the manifest does not make `exports["x"]:fn()` work, because Lua exports bind to the real resource name via the `__cfx_export_<resource>_<name>` event; to serve exports for another resource (e.g. `es_extended:getSharedObject`) use `AddEventHandler("__cfx_export_es_extended_getSharedObject", function(setCB) setCB(fn) end)`

## UI

- UI that needs no mouse should be hosted together in a single HUD hub, sending data via export instead of a web page per resource
- Resources that open a focused menu (`SetNuiFocus`) have their own `ui_page`
- NUI/DUI details are in `NUI_DUI.md`

## Secrets

- Files with secrets (webhook, token, password, api key) must be in `server_scripts` only, never in `shared_scripts` / `client_scripts` / `files` (including globs such as `config/**`)
- If the old config is shared, move secrets to a new server-side file and leave empty values in the shared file
- Never send secret values to the client through event/callback/export
- If you find a secret in code, never copy it into a report; give only its location
- Never store secrets in a public repo; put config files in `.gitignore`

## Database

- Check the real schema first, create only indexes that do not exist (check left prefix) with `ALGORITHM=INPLACE, LOCK=NONE`; always back up the schema first
- Keep an `indexes.sql` script in the resource using `ADD INDEX IF NOT EXISTS` for other machines

## Original intro

One complete set for `1nfx_*` family FiveM servers, with 8 parts: code standard (this file and the `skills/` folder), `dev-flow/`, `terse/`, `poster-forge/`, `weapon-forge/`, `prop-forge/`, `sculpt-forge/` and `map-forge/`
Goal of the code standard: every resource works the same in game, with shorter code, smoother, no duplicates

## Original route table

Superseded by Auto-route and References in `SKILL.md`; kept for the owner's wording.

| Task | Read this file first |
| --- | --- |
| Write/rewrite/optimize a resource | `SKILL.md` (this file), then the sections below |
| Create a new resource | `checklists/new-resource.md`, `templates/resource/`, `scripts/new-resource.mjs` |
| Check/review code | `checklists/review.md`, `scripts/lint-resource.mjs`, `rules/contracts.md` |
| Architecture, config, event, network | `skills/common/architecture.md`, `config.md`, `events.md`, `networking.md` |
| Calling the framework, notifications, log (no FC) | `skills/common/core-api.md`, `references/esx-api.md`, `references/pnotify-api.md` |
| Database | `skills/common/database.md` |
| Performance, natives, 1nfx_lib, runtime | `skills/common/performance.md`, `natives.md`, `skills/common/1nfx-lib.md`, `runtime.md`, `memory/performance-research.md`, `memory/native-gotchas.md` |
| Security, debugging, style | `skills/common/security.md`, `debugging.md`, `style.md`, `memory/security-exploits.md`, `memory/patterns.md` |
| UI (NUI/DUI) | `NUI_DUI.md`, then `ui-forge/SKILL.md` (look per page), `skills/ui/foundation.md`, `nui-bridge.md`, `dui.md`, `vanilla-ui.md`, `react-vite.md`, `vue-svelte.md` |
| MCP helper tools, memory, token saving | `TOOLING.md` |
| Think before doing, plan resource by resource, systematic debugging, verify evidence before saying done, lazy-senior review/audit, cross-session handoff summary | `dev-flow/SKILL.md` |
| Short token-saving replies (stays on for the whole session) | `terse/SKILL.md` |
| Support / Welfare / giveaway posters | `poster-forge/SKILL.md` |
| Weapon skins, models, ptfx (.ypt), screen effects, sound | `weapon-forge/SKILL.md` |
| Model props (signs, ATM, safes, boxes, chests, craft tables, markers), ytyp, stream prop | `prop-forge/SKILL.md` |
| Smooth modeling: inflated shapes, filleted blending of parts, puffy lettering/signs, slime drips, trees, clouds, figures, railings, stairs, arches, then reduce to still-smooth low-poly | `sculpt-forge/SKILL.md` |
| Model FiveM maps (Sky AFK, Lobby, Airdrop/Warzone, Garage, Outpost, MLO), ymap, ybn, lighting, CC0 textures | `map-forge/SKILL.md` |

When entering the route of `dev-flow`, `terse`, `poster-forge`, `weapon-forge`, `prop-forge`, `sculpt-forge` or `map-forge`, open that folder's `SKILL.md` and follow it entirely; paths in those skills are relative to their own folder. Modeling work that needs smooth surfaces is modeled with `sculpt-forge`, then exported through `prop-forge` or `map-forge` by work type
