# Performance

Optimize measured work, not code appearance. A skill update does not speed up running resources; a resource becomes faster only after its hot paths are changed and verified under the same scenario.

For ESX-compatible inventory behaviour, static item catalogs, event traffic accounting, and current oxmysql decisions, read `memory/performance-research.md`. Keep lookup CPU, serialization, network bytes, database work, and client frame cost as separate measurements.

## Priority

1. Remove blocking or non-yielding work.
2. Stop idle per-frame work.
3. Reduce full scans, serialization, database round trips, and network fan-out.
4. Bound queues and concurrent work so bursts cannot grow without limit.
5. Reduce allocations and localize globals only inside confirmed hot paths (as locals inside the method, never as file-level locals).

Do not claim a performance improvement without before/after evidence from the same player count, location, feature state, and capture duration. If an optimization changes the behaviour a player sees, say so in the report.

## Threads And Waits

| State | Behavior |
| --- | --- |
| inactive | no thread, event-driven, or `Wait(1000+)` |
| coarse maintenance | one scheduler with a long configurable interval |
| nearby | point/zone callbacks or `Wait(100-500)` |
| drawing or reading controls | `Wait(0)` only while active |

- Every loop yields on every path.
- `Wait(0)` is allowed only when needed (inside a zone, menu open, controls that must be disabled each frame). Otherwise use the longest interval that still gives the same result.
- Heavy work inside a per-frame loop (inventory lookups, entity counts, export calls) needs an interval guard.
- Do not start a thread per event, log entry, entity, or player when one scheduler or queue can own the work.
- Merge several server `while true` loops into one central loop with a counter per topic; sleep long when there is no work (`next(sessions)` is nil) and wake it with a `promise` from the place that creates state.
- Run each tick of a central loop through `pcall` and print the tick name on failure.
- Do not use arbitrary startup waits to solve dependency order.
- Spread large maintenance work across ticks with a batch size or time budget.
- Use generation/version fields to make delayed callbacks ignore stale state when the runtime has no cancellation handle.

## Spatial And Entity Work

- Use `lib.points`, `lib.zones`, or `lib.grid` instead of scanning every configured location (see `skills/common/1nfx-lib.md`).
- Keep `point:nearby()` limited to the native calls required for the current frame.
- `#(a - b)` on native vectors is one VM op in CfxLua; compare squared distances only where coordinates are already split into x, y, z (see `memory/performance-research.md`).
- Render decorative, preview, attached, and reconstructible props locally (`lib.spawn`). Network only entities whose shared physics or ownership matters.
- For large local worlds, index entries into grid cells (`lib.grid`) and scan nearby cells instead of the full dataset.
- Use a larger retain distance than spawn distance to prevent boundary churn.
- After loading a model or anim dict, release it (`SetModelAsNoLongerNeeded`, `RemoveAnimDict`) and delete entities when leaving the area or on resource stop (`lib.spawn.clearAll()`).
- Never add global `GetGamePool` sweeps as a generic optimization. Pool scans and unregistering entities can create cost, ownership bugs, and incompatibility; use them only for a measured, resource-owned problem.
- Systems duplicated across resources (culling, graphics/FPS) have one owner. Grep for an existing system before adding a new sync system.

## Caches And Indexes

- Prefer `cache.ped`, `cache.coords`, `cache.vehicle`, `cache.seat`, `cache.weapon`, `cache.playerId`, `cache.serverId`, `cache.pauseActive`, and `lib.onCache` over repeated player natives.
- Values that do not change inside a loop (config, labels, hashes) are read once outside the loop.
- Build maps by stable id during initialization.
- Cache reads, not authority. Invalidate on mutation, player drop, provider restart, and resource stop.
- Give remote/profile lookups a bounded TTL. Do not use a cache to hide a missing SQL index.
- Do not retain `xPlayer`, entity handles, or opaque export results across yields or provider restarts.

## Allocations And Serialization

- Do not build tables, concatenate strings, call `json.encode`, or format unchanged text every frame.
- Reuse stable payloads and recompute only the fields that changed.
- Compute hashes/digests only when cheaper than encoding or sending the payload they replace.
- Avoid copying large tables between module layers. Send ids and narrow DTOs.
- Move measured CPU-heavy browser work such as image/video encoding to a Web Worker; do not add workers to ordinary menus.

## Network And State

- Send an initial snapshot once, then narrow create/update/remove deltas.
- Maintain interested sessions by bucket/feature/range instead of broadcasting frequent updates.
- Use latent events for multi-kilobyte transfers. Set a deliberate per-target bandwidth and avoid `-1` because total bandwidth multiplies by player count.
- Keep state bag keys granular. Reading a nested state value deserializes the bag, and mutating a nested table does not replicate unless the top-level key is set again.
- Coalesce replaceable updates such as position, progress, or balance so only the newest unsent value remains.
- Per-player tables are cleared in `playerDropped`.

## NUI And DUI

- `SendNUIMessage` only on state change, and never the same data from two loops. Do not create a new thread each time a NUI message is sent. Batch high-frequency bridge traffic once per frame or at a feature-appropriate interval.
- Bound pre-ready and request queues. Coalesce replaceable actions instead of allowing an unlimited backlog.
- Stop timers, animation frames, media, observers, and expensive renders while hidden.
- Pool DUI instances and reuse runtime textures. Destroy them on stop.
- Use CSS transitions for ordinary motion. Profile canvas/WebGL/filters in Chromium devtools before keeping them. Blur is expensive in CEF: avoid large `backdrop-filter` areas (see `skills/ui/foundation.md`).

## Database

- Keep active gameplay state in module memory and persist dirty rows in bounded batches.
- Never run one awaited query per row in a loop. Fetch/bulk-write once or use one transaction containing the batch.
- Select only required columns. Paginate large histories with indexed ids/timestamps rather than loading all rows.
- Use prepared statements for repeated hot queries and duplicate-key upserts instead of select-then-insert races.
- Investigate slow-query warnings and query plans before adding a cache.
- Do not enable verbose SQL/debug logging in production.

## HTTP, Webhooks, And External Streams

- Keep external I/O off the gameplay mutation path unless its result is required for authority.
- Use one bounded queue per integration, a concurrency cap, and a defined overflow policy.
- Batch non-critical logs. Do not create one thread or unbounded request per event.
- Retry only transient failures with exponential backoff, jitter, and a maximum delay/attempt count.
- Apply payload, client, and buffered-byte limits. One stalled consumer must not grow server memory indefinitely.
- Close timers, sockets, workers, and pending ownership records when either the consumer or provider resource stops.

## Files

- Remove images, sounds, and svgs nobody references from `files`.
- If an image name comes from an owner-editable `Config`, keep the glob; do not replace it with a fixed list.
- Do not list auto-loaded `stream/` files in `files`.

## Measuring

1. Record the exact reproduction: player count, location, action, duration, and whether UI/entities are active.
2. Capture a baseline with `resmon true` and `profiler record 500`; use `profiler status`, then `profiler view` or `profiler saveJSON <file>`.
3. Inspect spikes, not only averages. Find the resource, thread, file, and line owning the work.
4. For NUI, use `nui_devtools` or the Chromium remote debugger and inspect Performance, Memory, Network, and listener/timer growth.
5. For database/network issues, correlate slow queries, payload sizes, recipient counts, and event frequency with the hitch timestamp.
6. Change one cause, repeat the same capture, and report the before/after observation.

Fixed universal millisecond budgets are misleading across hardware and scenarios. Treat consistent idle work, growing memory, burst spikes, and server hitch warnings as defects; use measurements to set a budget for the specific resource.

## NUI GPU readback

- In NUI WebGL/canvas capture, never call `readPixels` / `getImageData` every frame. Each call forces the GPU to finish all queued work before it returns. Check at an interval (e.g. every 500 ms) and reuse the result between checks.
- `TriggerEvent` on the client enters the runtime of every resource that registered the event. Do not fire alias events (such as `ox_lib:*` next to `1nfx_lib:*`) unless a real listener exists.

## Slices, Tests, Timings

Read from the FiveM source or measured outside this server; not tested here.

- Each `Wait(0)` on the server adds 50 ms: work cut into N slices ends after about N x 50 ms. All queued net events of a tick run in that same tick, so one slow handler delays them all.
- Test a change with an idle server, a crowd and a short burst. A version that wins on one can lose several times over on another.
- 1024 tables with the fields `x`, `y`, `z` take about 287 KB, 1024 `vector3` about 33 KB.
- More timings from the same measurement: another handler for one event 10 us, an event nobody handles 2 us, `string.format` 0.6 us, `GlobalState` write 1 us, `msgpack.pack` and `unpack` of 40 rows 34 and 69 us. Several changes for one player in one tick go into one event.
- The second opening of a menu costs no request: the client keeps the snapshot and the server sends only changes. A `SELECT` on every open is a full fetch where RAM should answer.
