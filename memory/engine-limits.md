# Engine Limits

Numbers and behaviors of FXServer and the client that explain "it sometimes does not work". Provenance is marked on each entry: (local) was read in this server's own files, (external) comes from public outside notes (checked there against FXServer 35945) and is not re-verified here. Confirm a (external) number against the artifact in use before building on it.

### Per-client rate limiters

- Date: 2026-11-27
- Game build: FXServer 35945 (external)
- Symptom: an event "sometimes does not fire", or a player is kicked with `Reliable network event overflow.`
- Cause: FXServer keeps a token bucket per client; over the limit the event is dropped or the client is kicked. Tune with `set rateLimiter_<name>_rate` and `_burst` only after fixing the sender.
- Limits (rate per second / burst):

| Limiter | Rate / burst | Over the limit |
| --- | --- | --- |
| `netEvent` | 50 / 200 events | event silently dropped |
| `netEventFlood` | 75 / 300 | kick `Reliable network event overflow.` |
| `netEventSize` | 128 KiB / 384 KiB of name plus payload | kick `Reliable network event size overflow: <event>` |
| `stateBag` | 75 / 125 updates | update dropped |
| `stateBagFlood` | 150 / 175 | kick `Reliable state bag packet overflow.` |
| `stateBagSize` | 128 KiB / 256 KiB | kick |
| `latentEventFlood` | 150 / 175 fragments of 2047 bytes | kick `latent event packet overflow.` (`latentEvent` 75 / 125 exists but limits nothing) |
| `netGameEvent` | 200 / 300 engine game events | kick `Reliable netGameEvent overflow.` |
| `http_<resource>` | 10 / 25 per IP, per `SetHttpHandler` endpoint | request rejected |

- Fix: the overflow kick counts events, not bytes. Find the event in `netEventLog` and stop the flood at the source; a per-frame `TriggerServerEvent` is the usual cause (`skills/common/networking.md` -> Rate Limits).

### Latent event sizes

- Date: 2026-11-27
- Game build: FXServer 35945 (external)
- Facts: `bps` is bytes per second per recipient (`0` or negative means 25000), so a latent event to `-1` sends about `bps x players`; values near 10,000,000 defeat the purpose. Latent events ride on net event reassembly (`sv_enableNetEventReassembly`, default on). A client-to-server event is capped at 384 KiB per packet; a server-to-client event above 32 MiB is thrown away silently, and a large one below that can stall the client until it times out, which is what latent events are for. From 1,000,000 bytes the console prints `Warning: sending large event`, which does not mean that it arrived.

### OneSync pass cadence

- Date: 2026-11-27
- Game build: FXServer 35945 (external)
- Facts: one OneSync pass runs every 24 ms (48 ms with `sv_useAccurateSends 0`) and each per-entity delay rounds up to whole passes, so a 12 ms delay sends every 24 ms. Clients send their own state about 61 Hz (measured), so a faster server pass carries no newer data. These are compiled constants. Close-range desync at these rates is the engine; fix it with server authority over the outcome, not a faster sender loop. `set onesync_logFile <path>` writes a per-client packet-rate log; it grows fast, so capture for 1-30 s.

### Culling radius and player slots

- Date: 2026-11-27
- Game build: FXServer 35945 (external)
- Facts: default culling radius 424 m in 2D; a client holds at most 127 other players on FiveM and a further in-scope player is never created there, with no error. Details and the rule: `skills/common/networking.md` -> Scope And Culling.

### Event source and net safety

- Date: 2026-11-27
- Game build: any (local)
- Facts: `fxserver/citizen/scripting/lua/scheduler.lua` sets `_G.source = eventSource` (a string) for every event, converts it with `tonumber` for `net:` and `internal-net:` origins only, drops a `net:` event whose name was not registered with `RegisterNetEvent` (prints `event <name> was not safe for net`), runs each handler through `CreateThreadNow`, and restores the previous `source` when the handler first yields. Rules built on it: `skills/common/security.md` -> Event Exposure, `skills/common/runtime.md` -> Source Lifetime.

### Enforceable game builds

- Date: 2026-11-27
- Game build: fivem-docs table checked 2026-09 (external)
- Facts: `sv_enforceGameBuild` accepts `1` (base game) and `1604, 2060, 2189, 2372, 2545, 2612, 2699, 2802, 2944, 3095, 3258, 3407, 3570, 3751, 3889`, each including all earlier content; it is startup-only. Re-check against the live artifact, new builds are added over time. Current artifacts default to 3889 when nothing is set (external, 2026-12-16). This server uses 3095 in its notes. Server `GetGameBuildNumber()` returns 0; read `GetConvarInt("sv_enforceGameBuild", 0)`.

### Lua 5.3 removed

- Date: 2026-11-27
- Game build: June 2025 onward (fivem-docs via external)
- Facts: Cfx removed Lua 5.3, so every script runs Lua 5.4 and `lua54 "yes"` is deprecated (house manifests keep it for older artifacts). An old resource that never set it now gets `print` through `__tostring`, a different `math.random` sequence for a fixed seed, and, from about server artifact 37346, no `<=` emulation for tables (`memory/common-errors.md`).

### More rate limiters

- Date: 2026-12-25
- Game build: FXServer source, not measured here (external)
- More limiters, per IP: `http_info` and `http_players` 4 per second (burst 10), `http_perf` 2 (5), `getstatus` 1 (5). The three for client commands (`netCommand`, `netCommandFlood`, `netCommandSize`) are missing from the table too: numbers in `skills/common/server-facts.md`.
- Changing `rateLimiter_<name>_rate` or `_burst` for events, commands, state bags or latent events does nothing after the first packet of that kind: set it in `server.cfg`, before players join.
