# CFX Runtime

Read this file for threads, yields, `source`, dependency restarts, and resource lifecycle.

## Threads And Waits

- Every long-running loop must yield. A loop without `Wait` stalls its Lua runtime.
- Client: `Wait(0)` resumes on the next frame and is reserved for active drawing or control reads; `Wait(1)` to about `Wait(15)` cost the same at 60 FPS. Server: the main thread ticks every 50 ms, so `Wait(0)` is 20 times a second and `Wait(50)` can take about 100 ms. Idle work sleeps or stops.
- `ClearTimeout(id)` works only inside the handler run or thread step that called `SetTimeout`; later the callback still fires. Cancel with a generation counter the callback checks.
- Client Lua has no `os` and no `io`: check this first when code moves into `core/sh_*.lua`.
- Start loops only when needed and give them an explicit state-based exit path.
- Do not create one thread per event, entity, player, delayed message, or retry. Use one bounded scheduler or queue when work shares a lifecycle.
- Threads and event handlers only call methods; the logic lives in the module.
- Do not yield inside `entityCreating`. Move slow work outside the creation gate.
- A thread that never yields freezes the whole client or server tick, not only its own resource (resources have separate Lua states but share one main thread). Lint rule `loop-no-yield` flags a `while true` with no `Wait`, await, `break` or `return`.
- `GetGameTimer()` is a live clock, not a per-tick stamp: two reads in one handler can differ, so never pair or deduplicate events by timer equality. Compare against a window, or bump a counter once per pass and match on it.
- Bound every asset wait with a timeout (`lib.requestModel`, `lib.requestAnimDict`, `lib.requestNamedPtfxAsset`); a bad hash never loads and `while not HasModelLoaded(m) do Wait(0) end` hangs the thread. Lint rule `asset-wait-unbounded`.
- CfxLua runs a generational GC in every resource's Lua state, and a major collect runs inside whichever frame allocated, so a bulk save that allocates heavily can stall the tick (200+ ms at a ~700 MB heap, external). Allocate less on bulk paths: reuse encoded rows that did not change and share methods through one metatable instead of per-object closures.

## Source Lifetime

- `source` is meaningful only inside the current event/callback handler. Capture `local src = source` before a yield.
- A server ID can be recycled after a disconnect. Before a valuable mutation following `Wait`, `MySQL.*.await`, `lib.callback.await`, or another async call, confirm the player still exists and the current identifier matches the identifier captured before the yield.
- Identity comes from runtime `source` and server-side framework state (`Core.GetPlayerFromId(src)`), never from the client payload.
- Resolve `xPlayer` once per job and nil-check it before use; do not keep it across a yield.
- The scheduler sets `source` before it runs the handler and puts the previous value back as soon as the handler first yields (checked in `fxserver/citizen/scripting/lua/scheduler.lua`, 2026-11-27), so a bare `source` after a `Wait` or await is stale or nil. Lint rule `source-after-yield`.
- Server ids come from a 16-bit counter that wraps, so on FiveM Legacy reuse needs about 65k more joins; Cfx documents that GTAV Enhanced can give a freed id to the very next player, so always compare the identifier after a yield. The other risk is a per-`src` table that `playerDropped` never clears. In `playerConnecting` the id is temporary (65536 and up) and is replaced when the player joins, so never key state by it past the handshake.
- `GetPlayerIdentifiers(src)` is not an existence check (it returns a table for an invalid id): use `DoesPlayerExist(src)` or `GetPlayerName(src)` and confirm `src > 0`.

## Dependencies And Exports

- Load order comes from `server.cfg` (the house manifests declare no `dependencies`); do not hide a race with arbitrary waits, check `GetResourceState` and connect on the start event.
- An object returned by an export can become stale when its provider restarts. Re-acquire restart-sensitive objects or handle the provider start/stop events.
- Reconnect to a provider from `onServerResourceStart` (client: `onClientResourceStart`), never from `onResourceStart`: there an export used before the restart still points into the dead instance and throws. Save and clean up only in `onResourceStop`.
- Client start code goes in `onClientResourceStart` or a thread, never in `onResourceStart`: that event has already fired for a joining player, and it passes every `ensure` test.
- Call an export through its runtime proxy at use time (`exports["1nfx_processbar"]:...`). Cache immutable data, not opaque provider state.
- Use `GetResourceState` only for optional integrations. Mandatory dependencies should fail clearly.
- `exports["name"]` is never nil, so `if exports["name"] then` guards nothing: indexing a method on a provider that has not started throws `No such export <method> in resource <name>`. Check `GetResourceState(name) == "started"`, `pcall` the call, or call from that resource's start event.
- Export results are packed and unpacked, so a `nil` first return leaves a hole and can drop the values behind it: return `false, reason`, never `nil, reason`. An error inside an export reaches the caller as a bare `SCRIPT ERROR` with no message; the real message and traceback print under the provider resource, so read its console lines.

## Yield Boundaries

- Avoid yielding between validation and mutation. If a yield is required, keep the per-player in-flight lock and repeat identity, permission, state, and proximity checks afterward.
- Run `MySQL.*.await` inside a coroutine context, not a non-yieldable load path. It suspends only the calling coroutine; at file top level it defers the rest of that file until the query returns, and inside a `table.sort` comparator or `__gc` it fails with `attempt to yield across a C-call boundary`.
- `onResourceStop` cannot yield: an awaited loop there writes at most one row. Batch one non-awaited write, and flush earlier (`skills/common/server-hardening.md` -> Saving Before A Restart).
- Never block in `playerConnecting`: do asynchronous checks through `deferrals` and call `done` exactly once.

## Lifecycle

- Initialize from the resource lifecycle or a deliberate player-ready path (`Core.IsPlayerLoaded()` on the client), not timing guesses.
- On provider restart, clear pending requests and refresh dependent state.
- Every delayed task carries a session or generation id. Ignore its result when the player, UI, dependency, or resource generation changed while it was waiting.
- Bound pending callbacks and retries. Expire callback entries and cancel retry timers when their owner closes or disconnects.
- On `onResourceStop`, release focus and destroy owned entities, blips, points, zones, DUI objects, timers, and subscriptions.
- On `playerDropped`, clear every module map keyed by `src`.

## Game Builds And Lua Version

- The running build decides which natives exist and how some behave. Client: compare `GetGameBuildNumber()` with the native's minimum build. Server: `GetGameBuildNumber()` returns 0, so read `GetConvarInt("sv_enforceGameBuild", 0)`, which returns the artifact default when nothing is set. Guard a newer-build native with a build check and an explicit fallback, and record the build in `memory/` when behavior differs by build.
- Cfx removed Lua 5.3 in June 2025, so every script runs Lua 5.4 and `lua54 "yes"` is deprecated; house manifests keep the line for older artifacts. From about server artifact 37346 a metatable that defines `__lt` also needs `__le`, because `<=` on tables is no longer emulated (`memory/common-errors.md`).

## Review

- Confirm every loop yields and sleeps when idle.
- Find every yield and inspect the state used after it.
- Find cached export results and decide whether provider restart makes them stale.
- Confirm initialization and cleanup can run exactly once without relying on fixed delays.

## Joining And Identity

Read from the FiveM source or measured outside this server; not tested here.

- After `deferrals.defer()` wait one tick (`Wait(0)`) before the first `update`, `presentCard` or `done`.
- Only `deferrals.done()` without an argument lets the player in. `done(x)` refuses for any `x`: `done(false)` and `done(0)` refuse with `Unknown error`. Refuse with a text, and `return` after either call.
- Someone in `playerConnecting` gets no events, and `-1` skips them too: talk to them with `deferrals.update` or `deferrals.presentCard`.
- `DoesPlayerExist(id)` does not mean "in the game": a temporary id stays valid for up to 120 seconds for somebody who passed the deferrals and never joined, and no `playerDropped` comes for them. For "is playing" use a roster filled in `playerJoining`, or `GetPlayerPing(id) > 0`.
- `GetPlayers()` gives strings, and `t["7"]` and `t[7]` are two different keys: `tonumber` each id before it becomes a key or is compared with `src`.
- After a yield compare the object, not only the id: `self.ServerState.players[src] == entry`. A reconnect puts a new object under the same key.
- No export call inside `entityCreating`. One there was enough to slow the main and sync threads of a 300-player server.
- Register hooks at another resource from `onServerResourceStart` for both names, the provider's and your own, behind a flag that `onServerResourceStop` of the provider clears. Then it happens exactly once, also when both restart in the same tick.

## Errors And Half-Done Work

- Finish the change of your own state before you call a function that somebody else passed in: it can raise an error or call the module again.
- All or nothing: do every check first, then change state, so that no half-done action has to be undone.
- Swallow an error (`pcall`, print, go on) only where nobody waits for the result: one player in a save loop, one job, one listener. Everywhere else undo what was changed, release the locks, and pass the same error on with `error(err, 0)`.

## Lua Limits That Surprise

Read from the FiveM source or measured outside this server; not tested here.

- `pcall`, metamethods, sort comparators, `gsub` callbacks and coroutines may be nested only about 200 deep, then Lua stops with `C stack overflow`. Plain recursion goes far deeper: use a loop or a stack table for deep nesting.
- `table.sort` needs a strict comparator (`<`, never `<=`) and no NaN: equal elements with `<=` raise `invalid order function for sorting`. The order of equal rows is not kept, so end with a unique field such as the id.
- The order of `pairs` changes from one process to the next. Sort the keys before they become ids, saved data, output or a list both sides count through.
- Whole numbers overflow silently at 64 bits, and a float is exact only up to 2^53. `//` and `%` round down, not toward zero: `-7 // 2` is `-4`.
- `t[1]` and `t[1.0]` are the same key, but the values print as `1` and `1.0`, so a key built with `..` differs: `math.tointeger` first. NaN as a table key raises an error.
