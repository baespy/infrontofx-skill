# Review Checklist

Review in this order: authority -> boundaries -> lifecycle -> performance -> style.

## Authority

- [ ] Every value (item, money, price, reward, cooldown, ownership) decided on the server.
- [ ] Recipient is always `src`.
- [ ] Give-value actions pass the checklist in `skills/common/security.md` -> Give-Value Checklist.
- [ ] A command or export that gives value to another player is ACE-gated on the caller (`command-no-permission`), the target is confirmed with `GetPlayerName` or `DoesPlayerExist`, and both identifiers are logged.
- [ ] A reward, claim, craft or transfer that can be retried carries a request id or a claimed flag; a cooldown alone is not replay protection.
- [ ] Value that moves between two owners is written in one transaction, and no save is decided by a client-sent lifecycle flag.
- [ ] Money and item amounts never come from the client payload (`give-client-value`).

## Boundaries

- [ ] Each `RegisterNetEvent` / `lib.callback.register` captures `local src = source` first and never reads `source` after a yield (`source-after-yield`).
- [ ] Events the server or framework raises (`playerDropped`, `onResourceStop`, `1nfx_core:playerLoaded`, `txAdmin:events:*`) are listened to with `AddEventHandler`; `RegisterNetEvent` only for deliberate public endpoints (`net-event-lifecycle`).
- [ ] A handler that only real clients may trigger rejects `type(src) ~= "number" or src <= 0` (a server-side `TriggerEvent` arrives with `source == ""`).
- [ ] Client tables are bounded in key count and depth, client JSON is decoded inside `pcall`, a wrong type is rejected instead of coerced.
- [ ] Built-in client events (`weaponDamageEvent`, `explosionEvent`, `startProjectileEvent`, `ptFxEvent`) are validated per `tonumber(sender)` and rate limited; `CancelEvent()` is not the only control.
- [ ] `SetHttpHandler` endpoints allowlist method and path, bound the body, require a server-held token and rate-limit (`http-handler`).
- [ ] The manifest lists no secret-named or `*.server.*` file, or a glob that matches one, in `shared_scripts`, `client_scripts` or `files` (`secret-surface`).
- [ ] Payload fields that reach server logic are type-checked, range-checked or looked up in a registry (`unvalidated-payload`).
- [ ] Payload type, length, range, integer checks before use.
- [ ] Unknown ids rejected via server config/registry lookup.
- [ ] Distance + routing bucket checks for world interactions.
- [ ] Throttle on spammable handlers; in-flight lock on value handlers.
- [ ] NUI callbacks validate and call `cb` once; UI cannot choose shop/target ids.
- [ ] No secrets in shared config / UI; secret files are in `server_scripts` only and never reach `files`.
- [ ] SQL parameterized.

## Lifecycle

- [ ] `onResourceStop` removes points, zones, blips, local entities, DUI, focus, text UI.
- [ ] `playerDropped` clears every `[src]` map (throttle, inFlight, sessions, caches); every module table keyed by player id has a clearing statement (`player-table-leak`).
- [ ] Scheduled restart: dirty state is flushed on `txAdmin:events:scheduledRestart`, and `onResourceStop` does not yield or await.
- [ ] Re-validation after every yield before mutating RAM.
- [ ] Restarting the resource twice leaves no duplicates.

## Performance

- [ ] Before/after captures use the same scenario, player count, duration, and profiler/resmon method.
- [ ] No idle `Wait(0)` loops; points/zones used for proximity.
- [ ] `cache.ped` / `cache.coords` instead of repeated natives in loops.
- [ ] Indexes instead of list scans in hot paths.
- [ ] Inventory indexes preserve array consumers, zero-count/unknown-item behavior, persistence, and provider semantics; no name-only map for distinct metadata slots.
- [ ] Event counts, encoded bytes, recipient counts, and latency measured separately; batching has bounded bytes and delay.
- [ ] Prepared batches are not assumed atomic; zero affected rows cannot grant a purchase, and saves have one persistence owner.
- [ ] No generic full-pool sweeps or unregister/delete of entities the resource does not own.
- [ ] No awaited query per row/player; queries select required columns and use matching indexes.
- [ ] Scoped `TriggerClientEvent`; snapshots only on join/bucket change; no `-1` broadcast or `GetPlayers()` rescan inside a loop or interval (`broadcast-in-loop`, `players-poll`).
- [ ] Every `while true` yields (`loop-no-yield`) and every asset wait has a timeout (`asset-wait-unbounded`).
- [ ] No `TriggerServerEvent` from a per-frame or short-wait loop (the `netEvent` limiter allows 50 per second, `memory/engine-limits.md`).
- [ ] State bag keys are small and granular; no repeated large-table getter in a hot loop.
- [ ] External HTTP/stream queues, retries, callbacks, and NUI buffers are bounded and cleaned up.
- [ ] NUI messages only on change; no large `backdrop-filter` / blur areas in the page.

## Style

- [ ] Header & manifest: `@1nfx_lib/init.lua` first in `shared_scripts` (no legacy `@ox_lib/init.lua`, `@er_lib/init.lua`, or standalone `cfxlua-require`), followed by `@1nfx_core/imports.lua` for global `Core` (no `exports["es_extended"]:getSharedObject()`); file header contains only `local scriptname = GetCurrentResourceName()` and the module table.
- [ ] Single module table per side, PascalCase without prefix, every function a method (`function Module:Name()`).
- [ ] No top-level `local function`; closures inside a method are allowed.
- [ ] No file-level constants (`local NAME = value`); literals written at the use site, shared tables are module fields.
- [ ] No adapter or wrapper tables; integration code (notify, money, items, logs) lives in `core/` methods.
- [ ] Zero comments in Lua, JS, CSS and HTML.
- [ ] No abbreviated resource-name variables; `exports["1nfx_processbar"]:...` written in full.
- [ ] Handlers, callbacks and threads only call methods.
- [ ] Events `scriptname .. ":SV:x"` / `":CL:x"`; legacy `esx:*` names are not used in new code (`1nfx_core:*`).
- [ ] No single-line `if`; 4 spaces; double quotes.
- [ ] No forbidden UI bridge calls in gameplay scripts (`lib.notify`, `lib.progressBar`, `lib.progressCircle`, `lib.showTextUI`, `lib.hideTextUI`, `lib.registerContext`, `lib.inputDialog`, `lib.alertDialog`); call server UI exports directly.
- [ ] Player strings in `Config.Text`.
- [ ] `lua54 "yes"` in the manifest.
- [ ] Shared pure logic used by both client and server lives once in `core/sh_<domain>.lua` under `shared_scripts` (`<Module>Shared` inherited via `__index`); zero copy-pasted `cl_<x>.lua` + `sv_<x>.lua` twins and zero single-side helpers placed in `sh_*.lua`.
- [ ] `Config = {}` declared once in `config/config.lua` with direct sub-table assignments (`Config.General = { ... }`); no `Config.X = Config.X or {}`, no `if not Config.X then Config.X = {} end`, and no default-merging loops in config files.
- [ ] Zero dead or fake configs: every `Config` key and file is read by `core/` (no unused keys, no orphaned dataset files, and no separate preview/internal constant dumps).
- [ ] No redundant standalone micro-resources for single-caller helpers and no duplicate individual `ensure <resource>` in `server.cfg` when covered by an ensured `[category]` folder (unless strict pre-category boot order requires it).

## Verdicts And Severity

Every finding has a verdict: `confirmed` (complete trace, bounded observed result, the only one with a severity), `needs_validation` (grounded in source, blocked on a fact the repo cannot settle, no severity) or `rejected` (disproved, kept so it is not raised again). Severity is likelihood times demonstrated impact: critical (unbounded money or items, arbitrary SQL, admin action with no gate), high (one real control defeated: ownership bypass, cross-player theft, stored XSS that drives another player's callbacks, remote crash), medium (real boundary violation, narrow blast radius), low (non-secret disclosure or sustained effort for small gain), informational. A best practice with no reachable violation, or a gap that another layer already stops, is a hardening note and not a finding. Full schema and rubric: `references/audit-findings-schema.md`.

## Full Audit

For an audit (not a normal review) list the boundaries first: `node scripts/audit-tools.mjs ledger <resource>`. Each unit is read to its sink and closed as covered, candidate or blocked; the ledger is the coverage claim. Procedure and report: `dev-flow/references/review-audit.md`.

Automate the mechanical part: `node scripts/lint-resource.mjs <resource>`. Besides the style rules it flags give-value and trust problems (`give-client-value`, `unvalidated-payload`, `source-after-yield`, `net-event-lifecycle`, `command-no-permission`, `sql-concat`, `secret-surface`, `http-handler`) and hot-path and lifecycle problems (`broadcast-in-loop`, `players-poll`, `loop-no-yield`, `asset-wait-unbounded`, `player-table-leak`, `not-precedence`). Each match is a candidate: open the handler and confirm the real case before reporting it.
