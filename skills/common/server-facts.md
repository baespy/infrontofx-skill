# Server Facts

What FXServer really does, for code that already follows the house rules. Read from the FXServer source (citizenfx/fivem `7ed0acb0`, Legacy server) and reworded for this pack.

## Natives That Only Ask A Client

- Really on the server: `DeleteEntity`, routing buckets, `SetEntityOrphanMode`, culling radius, state bag writes, `CreateVehicleServerSetter`, `CreatePed`, `CreateObjectNoOffset`.
- Forwarded to the client that owns the entity: `SetEntityCoords`, `SetEntityHeading`, `FreezeEntityPosition`, `SetPedArmour`, `GiveWeaponToPed`, `RemoveAllPedWeapons`, every `Task...`, `SetVehicleNumberPlateText`, `SetVehicleDoorsLocked`, `CreateVehicle`, `CreateObject`. The server does not read the new value back and a modified client can ignore it, so the true value stays in `ServerState`.
- An entity nobody owns queues the request. Do not move an unowned vehicle: delete it and create it at the new place. Never loop a setter on one.
- `CreateVehicle` needs a client nearby and returns `0` without one. Use `CreateVehicleServerSetter`; its handle works on the next line, with nobody online.
- Do not use `CreatePedInsideVehicle`: `CreatePed`, then `TaskWarpPedIntoVehicle`. Create map blips on clients.
- A resource with `server_only "yes"` must not call forwarded natives: clients drop the packet silently.

## Getters That Mislead

- `GetEntitySpeed` and `GetEntityVelocity` are 0 for peds and players. Read the vehicle, or compare positions over time.
- `GetEntityCoords` never raises: for a dead handle it returns old or random coordinates. `DoesEntityExist` first, always.
- A server-created vehicle no client has synced yet reads health 0. A cleanup loop deletes for low health only after it once saw health above 0.
- `GetPlayerMaxHealth(src)` is 100 but `GetEntityHealth(ped)` counts to 200: compare with `GetPedMaxHealth(ped)`.
- `GetVehicleNeonEnabled` is always `false` and headlight colour always 0: read vehicle mods on the owning client.
- `GetAllVehicles`, `GetAllPeds`, `GetGamePool` and `GetEntitiesInRadius` return every routing bucket: filter by bucket. The model filter takes signed hashes (backticks) only; names are ignored silently and everything comes back.

## Events

- A net event can run after `playerDropped` of the same player, and state made there is never cleaned. Keep a roster (`playerJoining` in, `playerDropped` out) and stop when the player is not in it.
- What the server sends from start code or `onResourceStart` is lost on players already online: the client asks with `:SV:ready` when it loads. Events to a player still in `playerConnecting` are lost too.
- Two normal events from one client keep their order. Nothing else does: a state bag write and an event of the same tick arrive in any order, and a small latent event overtakes a large one. Dependent steps go into one event.
- Limits: client to server 384 KiB per event and 128 KiB per second refill (kick); a state bag write above 128 KiB never reaches a client, silently; client commands 7 per second.
- Latent uploads: keep the sum of `bps` under 250000 per player, always set a timeout, and version each snapshot, because an old transfer can arrive after a restart.
- An event sent just before `DropPlayer` may not arrive: put the text in the drop reason.

## Restart, Refresh, Manifest

- `restart` runs stop and start in one command. After it the **new** instance receives `onServerResourceStop` with its own name: never clean up there.
- `ensure [category]` can leave a dependent resource stopped: run `start [category]` after it. `restart [category]` does not exist.
- After an edit of `fxmanifest.lua` run `refresh`. A syntax error prints nothing: the next `ensure` says started and runs no script. Check `GetResourceMetadata(name, "fx_version", 0)`.
- `server_scripts "a.lua"` with a plural key and a plain string is stored under a name nobody reads. Plural keys take a table.
- One `*` in a folder part matches nothing (`modules/*/sv.lua`): use `**`.
- Two folders with one resource name: the one higher up wins, often the old copy. Two `stream/` files with one base name become one.
- `provide` redirects `GetResourceState` and `ensure`, not exports.

## Convars And Commands

- All convars of the `server.cfg` tree are read before the first resource starts. A wrong value is a wrong name or path, not the order.
- A name once written with `setr` or `sets` stays public until the server restarts, even after `set`: never reuse it for a secret.
- Read engine booleans with `GetConvarInt(name, 0) == 1`.
- When a command name is taken, `RegisterCommand` swaps the handler but keeps the old `restricted` value, so an admin command can inherit open access. Prefix names and check an ACE object of your own inside (`<resource>.admin`), never `command.<name>`: that one is open to everybody after an unrestricted registration. A command and a convar never share a name.

## What Things Cost

Timed on FXServer 38435 (Linux), not on this server. Another CPU moves the numbers, hardly the ratios.

| Operation | Time |
| --- | --- |
| local function call | 0.02 us |
| new two-value table | 0.12 us |
| native such as `GetGameTimer` | 0.1-0.4 us |
| `TriggerClientEvent`, four values, before recipients | 2 us |
| `CreateThread` | 4 us |
| `TriggerEvent` with one handler | 14 us |
| export call | 29 us |
| `json.encode` of 40 rows with four fields | 21 us |

- One export call costs a thousand function calls: inside a resource call methods, across resources ask once for a list. 200 export calls in one tick are 6 of its 50 ms.
- A thread is for something that waits long; short work for many goes in one loop, sliced by time (`os.nanotime()`, about 8 ms, then `Wait(0)`), not by count.
- Tables never shrink: replace one that spiked. `table.create` takes both numbers. `s = s .. x` in a loop is quadratic: `table.concat`.

## FiveM For GTAV Enhanced

Documented by Cfx, not tested here. Check before a resource moves to Enhanced.

- A freed player id can go to the next player at once: compare the identifier after every yield.
- `stream_enhanced/` replaces the whole `stream/` folder instead of adding to it.
- NUI callbacks accept only the resource's own page.
- State bag handlers fire only while the entity exists; join and leave events reach a client only for players in range.
- Send rate is `sv_syncTickRate`. Mumble needs `setr sv_mumble true`. Asset Escrow is not there yet.

## More On Server Natives

- Also only requests to the owning client: `SetEntityRotation`, `SetEntityVelocity`, `ApplyForceToEntity`, `SetPlayerModel`, `SetPlayerControl`, `SetPlayerInvincible`, `SetPlayerWantedLevel`, `SetPedIntoVehicle`, `SetPedComponentVariation`, `SetPedPropIndex`, `SetPedConfigFlag`, `SetPedToRagdoll`, `RemoveWeaponFromPed`, `SetPedAmmo`, `SetCurrentPedWeapon`, `ClearPedTasks`, `ClearPedTasksImmediately`, `SetVehicleColours`, `SetVehicleBodyHealth`.
- Pass a ped, never a server id: forwarded setters accept `src` in place of the ped, but getters raise `Tried to access invalid entity`.
- Call `GetVehicleNeonColour` only after `GetEntityType(entity) == 2`. On anything else it reads a null pointer, which `pcall` cannot catch. `-1, -1, -1` means no neon.
- `GetGamePool` on the server knows `CPed`, `CVehicle`, `CObject` and `CNetObject`. `CPickup` or a typo gives unrelated or empty results without an error; real pickups are in `CObject`.
- `TempBanPlayer` and `FlagServerAsPrivate` are documented but do nothing. Kick with `DropPlayer` and keep your own ban list for `playerConnecting`.
- Vehicle speed read on the server moves in steps of 0.0625 m/s and ends near 128 m/s per axis: a speed check needs a margin and cannot see more.

## More On Event Delivery

- From `playerJoining` on, `TriggerClientEvent` needs no `Wait`: a loading client collects its events and handles all of them together after its last script. Put `os.time()` into notices and countdowns, and let the client drop the old ones.
- An event from the client above 384 KiB is never sent. F8 prints `Serialization of the ... packet failed` and Lua gets no error.
- Server commands typed or executed by a client (also with `ExecuteCommand` in a script) are limited apart from events. Above 7 per second (burst 14) they are lost silently; above 25 per second (burst 45) or 1 KiB per second (burst 8 KiB) the player is kicked with `Reliable server command overflow.`. A single command ends at 4096 bytes. Use events for loops and held keys.
- A latent transfer is blind: no progress, no end, no failure, no way to cancel it, and it simply vanishes when the player leaves. For a progress bar send numbered parts as normal events and have the last one confirmed.
- `bps` counts for each event and each recipient: ten transfers at 25000 are 250 KB per second to one player, so queue them per player. One transfer never passes about 2 MB per second.
- Latent uploads do not get past the event limiter: each finished one counts against its own 50 per second (burst 200), and above that the complete data is lost without a message.
- `onResourceStop` on the server is too late to tell the own client script anything: it is stopped before the event runs. Client cleanup goes into `onResourceStop` on the client.

## More On Restart, Folders, Manifest

- A resource never stops or restarts itself. `StopResource` refuses its own name, but stopping something it depends on, or `ExecuteCommand("restart " .. scriptname)`, closes the Lua state in the middle of the call. Let another resource do it.
- While `server.cfg` is still running, `ensure x` does not restart a started resource, also not through `ExecuteCommand`. Use `stop x`, then `start x`.
- Moving a resource folder and running `refresh` stops the resource and everything that depends on it, and leaves it stopped at the new place: `ensure` it afterwards.
- A resource folder sits in `resources/` itself or under a `[bracket]` folder. Inside a plain folder it is never found, because that folder counts as a resource.
- `fxmanifest.lua` cannot call natives or decide anything: an unknown name there just stores metadata and gives back a function. A test such as `GetConvar("x", "no") == "yes"` never holds and prints nothing. Such choices belong in the scripts.
- Call a provider by its real name, not by one it takes over with `provide`. An export cached under the provided name is never refreshed: after a provider restart every call fails until your resource restarts too.
- `sets` values are the exception to early reading: they exist only once their line of `server.cfg` has run.
- Enhanced, also documented and not tested here: entity lockdown has a mode `full` that blocks local dummy objects of clients too, `sv_syncTickRate` is 60 (1 to 120), KVP files have to be migrated (`citizenfx/kvdb-migrator`), and C# runs on .NET 10.
