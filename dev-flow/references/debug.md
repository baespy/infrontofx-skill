# Debug

Always find the root cause before fixing; fixing symptoms without knowing the cause is guessing. First open the symptom/cause table in infrontofx's `skills/common/debugging.md`; if a row matches, start with that row's cause. For stutter, FPS or network bugs, measure a baseline per the Measuring section in infrontofx's `skills/common/performance.md` before changing anything

## Order

1. **Reproduce the symptom.** Write the fewest steps that break it: which side (client, server, NUI), every time or sometimes, since when
2. **Read the first error**, not the last; later ones are usually fallout of the first
   - client: F8
   - server: server console or txAdmin Live Console; find the first `SCRIPT ERROR` after `ensure`
   - NUI: devtools (`nui_devtools` in F8 or `http://localhost:13172`), Console and Network tabs
   - Lua errors say `@<resource>/<file>.lua:<line>`; copy that line verbatim into the report
3. **See what changed recently**: compare with the latest backup using `git -c core.autocrlf=false diff --no-index <backup> <resource>`, and with a similar working [1nfx] resource; chase every difference
4. **Build a fast test loop** that reruns with one command; pick the fastest that works:
   - `restart <resource>` then follow the steps in item 1
   - A temporary debug command in server console or F8 that fires the broken path directly and prints the result
   - A node script replaying a captured NUI or HTTP payload
   - Blender headless asset check (`prop-forge/scripts/blender/validate_prop.py`, `map-forge/scripts/blender/inspect_map.py`)
   - Steps needing a human in game: write as numbered items, one action each, for the owner to do and paste results back
   The loop is usable once running it shows the original symptom at least once
5. **Form 3-5 hypotheses**, most likely first, each written as `if X is the cause, viewing or changing Y must show Z`. Test one at a time, change one thing at a time
6. **Add as few prints as possible**, one per seam of the path in the next section; find the first point where the value is wrong, then trace back to where it originates
7. **Write the root cause before fixing**, one sentence `<อาการ> เพราะ <ต้นเหตุ> ที่ <file:line>` (symptom because cause at file:line), then fix at the cause. Never scatter nil checks or `pcall` to hide the symptom. Client values are checked once on the server at the event entry with throttle, not in multiple layers
8. **Close out**: the loop no longer shows the symptom, all prints removed, lint `0 error(s)`, then write the cause into the report. If it is engine or native behavior that any server can hit, record it in infrontofx's `memory/` per `references/handoff.md`

## Path to trace

```text
JS fetch -> RegisterNUICallback -> TriggerServerEvent or lib.callback.await -> server handler -> DB
-> TriggerClientEvent -> client handler -> SendNUIMessage -> JS
```

The first point where the value is wrong shows the cause is before it

## Temporary prints

- Only under `Config.General.debug`; if the resource lacks this key, add it temporarily and remove it with the prints; if it exists, restore it to the backup value
- Every line carries the same tag, unique in the project, e.g. `dbg7f3a`, so removal finds them all
- Write `if` multi-line per lint rules

```lua
if Config.General.debug then
    print("[dbg7f3a]", "SV:claim", src, json.encode(data))
end
```

View state bag values with a permission-restricted temporary command (same tag, removed together); client side uses `LocalPlayer.state`, entities use `Entity(entity).state`, global values use `GlobalState`

```lua
RegisterCommand("dbg7f3a", function(src, args)
    ModuleServer:DebugState(tonumber(args[1]) or src)
end, true)

function ModuleServer:DebugState(target)
    print("[dbg7f3a]", target, json.encode(Player(target).state.inZone))
end
```

After removal the search must find nothing:

```powershell
Get-ChildItem -LiteralPath "<project>\resources\[resources]\[1nfx]\<resource>" -Recurse -File -Include *.lua, *.js | Select-String -SimpleMatch "dbg7f3a"
```

## Three-attempts rule

1. Count only fixes actually written to files, tested, with the symptom still present
2. After three, stop patching and restore the tried files to their pre-attempt state
3. Briefly write what three failures say, e.g. wrong layer, race during await, start order in `server.cfg`, DB data differing from what code assumes, or that part's structure being wrong from the start
4. Pick one way: redesign that part per `references/plan.md`, or report to the owner where you are stuck with evidence; this counts as truly stuck and you may ask
5. For stream, prop or map symptoms (falling through ground, black textures, flipped normals, load stutter), build or use a headless checker that fails on that symptom before the second fix round

## Tools

| Tool | Finds | Command |
| --- | --- | --- |
| F8 | client errors and prints | Read the first error |
| server console, txAdmin | server errors, start order, cleanup on stop | `refresh`, `ensure <resource>`, `restart <resource>` |
| NUI devtools | JS errors, payloads in/out, hanging timers | `nui_devtools` |
| resmon | client ms and memory per resource | `resmon 1` |
| profiler | spikes by thread, file and line | `profiler record 500` then `profiler view` or `profiler saveJSON <file>` |
| restart twice | duplicates from missing cleanup (blip, point, prop, handler) | `restart <resource>` twice, then count in game |
| state bag | values actually synced | temporary command `dbg7f3a` above |
| diff with backup | what changed recently | `git -c core.autocrlf=false diff --no-index --stat <backup> <resource>` |
| lint | unclosed blocks, leftover comments, structure rules | infrontofx's `scripts/lint-resource.mjs` |

## Symptoms not in infrontofx's table

| Symptom | Common cause |
| --- | --- |
| `source` is another player or nil after `Wait` or await | `local src = source` not saved as the handler's first line |
| `xPlayer` nil after await | Player left while waiting; refetch and check after every yield |
| handler runs twice after `restart` | Registered repeatedly in a loop or inside another event, or not cleaned on stop |
| client does not see new state bag value | Edited a table inside without re-setting the top-level key |
| export unusable after provider restart | Export reference cached at load; must call at use time |
| Fine with few players, breaks or stutters with many | per-player query in loop, frequent broadcast to `-1`, `[src]` table not cleared in `playerDropped` |
