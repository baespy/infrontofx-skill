# Networking And OneSync

## Sides

- Server: authority, registries, routing buckets, persistence.
- Client: rendering, input, local props, UI.
- Networked entities migrate owners; ownership is not authority.

## Handles Vs Net IDs

- Entity handles are local to one machine. Send net IDs across the network: `NetworkGetNetworkIdFromEntity(entity)` / `NetworkGetEntityFromNetworkId(netId)`.
- Prefer your own stable ids (`entity.id` from DB/registry) for gameplay objects; render them as local props on each client.
- A recovered handle can be `0` or invalid: re-check `DoesEntityExist`. Net ids are recycled after the entity is deleted, so never keep one as an identity; keep the id in a server registry and re-resolve.
- A client-sent handle or net id is validated before use: existence, entity type, model, owner, routing bucket, distance.

## Local Vs Networked Props

| Use local props (`CreateObject(..., false, false, false)`) | Use server-created networked entities |
| --- | --- |
| world props, decorations, markers, previews, attached cosmetics | vehicles, pickups that must collide for everyone, mission peds |
| anything rebuilt from server state | anything whose physics must be shared |

Local props are cheaper (no sync) and cannot be abused as network entities. The server keeps the state; each client renders.

## Server-created Entities

```lua
local entity = CreateObjectNoOffset(model, coords.x, coords.y, coords.z, true, true, false)
if entity == 0 or not DoesEntityExist(entity) then
    return false
end
SetEntityRoutingBucket(entity, bucket)
self.ServerState.spawned[NetworkGetNetworkIdFromEntity(entity)] = { owner = identifier }
```

`CreateObjectNoOffset`, `CreatePed` and `CreateVehicleServerSetter` make the entity on the server, so the handle works on the next line. Only `CreateVehicle` and `CreateObject` go through a client: test for `0`, then wait with a deadline.

Delete with `DeleteEntity` on cleanup and drop from the registry.

## Routing Buckets

- Store `bucket` on every server entity and session.
- Filter syncs by bucket: players only receive entities in their bucket.
- On bucket change, resend the snapshot for the new bucket.
- Validate `GetPlayerRoutingBucket(src)` against the entity bucket in every interaction.
- An entity inherits its creator's bucket and ignores a later `SetPlayerRoutingBucket` (only the player's ped moves): move owned vehicles and props with `SetEntityRoutingBucket`, right after creation once `DoesEntityExist` is true, because RPC creation can run on a nearby client in another bucket.
- Buckets do not survive a reconnect: keep the intended bucket in server state and re-apply it on join. Clear it on instance end, `playerDropped` and `onResourceStop` so nobody is left alone in an empty world.
- `TriggerClientEvent(name, -1)` ignores buckets: players in other instances receive it too.

## Sending To Clients

- One player: `TriggerClientEvent(name, src, ...)`.
- Interested players: iterate `self.ServerState.playerSessions` (players who have the feature loaded / are near).
- Everyone: `-1`, only for rare global events, coalesced into rounds (debounce). Lint rule `broadcast-in-loop` flags `-1` inside a loop or interval.
- Batch small updates from one short window into one event; never batch or throttle hits, shots or anything whose arrival order decides the outcome. Arguments are packed with msgpack, so do not `json.encode` first; send only the fields the receiver reads.
- `TriggerLatentClientEvent(name, src, bps, ...)` for big one-off payloads (initial snapshot) so the net thread is not flooded.
- Latent bandwidth is per target. Sending a large payload to `-1` multiplies total transfer by the player count; build an interest set first.
- Prefer a small initial snapshot followed by versioned deltas. If a version is missed, request a fresh snapshot instead of replaying an unbounded history.
- Coalesce replaceable updates by stable id. Preserve order only for actions whose sequence changes the result.

## State Bags

- Server writes: `Player(src).state:set("isVip", true, true)`; entity: `Entity(entity).state:set("owner", identifier, true)`.
- Client reads: `LocalPlayer.state.isVip`, `AddStateBagChangeHandler("isVip", nil, fn)`.
- Enable `setr sv_stateBagStrictMode true` so clients cannot write replicated bags.
- Keep values small (flags, ids, short strings). A client-side write is local unless set with the replicate flag; strict mode refuses the replicated ones (F8: `StateBags can't be modified from the client`) and leaves local ones alone. React with `AddStateBagChangeHandler` instead of polling a bag.
- State bag access is shallow: each getter deserializes the whole stored value and nested mutation does not replicate. Use granular keys such as `garage:locked` and set the complete key value.
- Do not read the same state bag key repeatedly inside a frame loop. Cache it from a change handler and invalidate it on change.
- State bags replicate state, not authority. Validate every action again on the server.

## Ownership And Migration

- Network ownership can migrate between clients. Never use the current owner as proof of permission or identity.
- Keep gameplay ownership in `ServerState` or persistence and map it to the net id only for rendering and cleanup.
- Before operating on a migrated entity, resolve the current handle from its net id and validate existence, model, bucket, and server registry entry.

## Scope And Culling

- A client only receives entities in its scope. The default culling radius is 424 m measured in 2D (XY), so a helicopter 1 km straight overhead is still near. Priority: `SetEntityDistanceCullingRadius` (per entity) over `SetPlayerCullingRadius` (per player, `0` = default) over 424 m, and only while `onesync_distanceCulling` is on. Cost grows with the radius squared (external, FXServer 35945).
- A client has a fixed number of other-player slots: 127 on FiveM. Once they are full, a further in-scope player is never created there, with no error and no way to raise it. In crowds shrink the radius so the nearest players take the slots.
- `playerEnteredScope` and `playerLeftScope` pass `data["for"]` (whose scope changed, bracket access because `for` is a Lua keyword) and `data.player`, both strings: `tonumber` them before comparing with server ids. `playerLeftScope` does not fire on disconnect: clean up in `playerDropped` too. They cost more as the player count grows; prefer state bags for scoped replication and never treat scope as authority.

## Entity Lifecycle Events

- `entityCreating(handle)` fires before a networked entity replicates and `CancelEvent()` stops it: the gate for client-spawned entities you do not want. Never yield in it (creation waits on the handler); move slow work to a thread keyed by the handle.
- `GetEntityModel` can return `0` there (`memory/native-gotchas.md` -> GetEntityModel returns 0 inside entityCreating): combine type, source and bucket checks at creation with a model recheck in `entityCreated`, and delete the entity if the recheck fails.
- `entityCreated(handle)` fires once the entity exists; `entityRemoved(entity)` on deletion, and also for a creation that was cancelled. Handles are recycled, so clear every table keyed by handle there.

## Rate Limits

- FXServer keeps per-client token buckets for net events, state bags, latent events and engine game events. A handler that "sometimes does not fire" is often a sender over its limit, and the overflow kick (`Reliable network event overflow.`) is count-based, so find the event in `netEventLog` and stop the flood at the sender. The limits are in `memory/engine-limits.md`.

## Player Sessions

Maintain on the server:

```lua
RegisterNetEvent(scriptname .. ":SV:ready", function()
    local src = source
    NameServer:AddSession(src)
end)

AddEventHandler("playerDropped", function()
    local src = source
    NameServer:RemoveSession(src)
end)
```

Clients fire `:SV:ready` after `Core.IsPlayerLoaded()` and their own init, so the server never pushes data to a client that is not ready. Per-player tables are cleared in `playerDropped`.

## Time

- Server time is authority: send `os.time()` once and keep `serverTimeOffset` on the client (`GetCloudTimeAsInt()` + offset) for countdowns.
- Never trust client time for cooldowns or timers.

## Ownership, Bags And Scope In Detail

Read from the FiveM source or measured outside this server; not tested here.

- Before turning strict mode on, search every resource for client writes with the replicate flag. They stop working and have to go through a validated `:SV:` event.
- Without strict mode a client can replicate any key on its own `player:` bag and on every entity it owns, and it can ask for ownership while `sv_filterRequestControl` is `0`, the default.
- A change handler comes too late to refuse a write, and a read of the bag inside it still gives the previous value; use the `value` argument. Undo a bad write by setting the server's value again, but not when both are equal, or the handler calls itself for ever.
- Setting a state bag key to `nil` deletes it.
- Reading a key back on the client proves nothing: a replicated write that the server refused (not the owner, rate limit) stays visible on the writer only.
- On the server `NetworkGetEntityOwner(entity)` is a server id, or `-1` when nobody owns the entity: handle `-1` first. No server native takes or gives ownership; `NetworkGetFirstEntityOwner` names the creator. For real server control refuse the client's entity in `entityCreating` and create one on the server.
- On the client the owner is `-1` for a missing or local entity and `31` for an owner outside your scope.
- `NetworkRequestControlOfEntity` reaches only players this client knows, and the request ends after 5 seconds. An owner outside the scope never hears of it: let the server decide instead of looping.
- A client has few object ids in reserve, about 4 to 9, and each round trip brings 6 more. Create networked entities a few per frame and test every handle for `0`.
- The server learns of a client-made entity from the next sync packet and can still refuse it (lockdown, a cancelled `entityCreating`). That deletes it on the creator too.
- A sync event of your own carries a counter per sender, and the receiver drops a value that is not newer.
- A versioned snapshot also carries a session number (`os.time()` at resource start), because the counter starts again with the resource. The client ignores other sessions, keeps the changes that are newer than the snapshot and applies them on top of it.
- A disconnect sends no `playerLeftScope`: `playerDropped` removes the player's own scope set and takes the player out of the set of everybody else.
