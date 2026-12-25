# Platform Events

Which engine event fires when, what `source` is, and where `CancelEvent()` does anything. Read from the FiveM source or measured outside this server; not tested here.

## Order, Source, Cancelling

- Engine events come in two kinds. Triggered ones run every handler before the engine goes on: `playerConnecting`, `playerJoining`, `playerDropped`, `onPlayerBucketChange`, `onEntityBucketChange`, `onResourceStarting`, `onResourceStart`, `onResourceStop`, `onResourceListRefresh`, `entityCreating`, `entityRemoved`, `onPedHealthChanged`, `onPedDeath` and the game events with a `sender`. Queued ones wait for the next tick: client net events, scope events, `entityCreated`, `serverEntityCreated`, `onServerResourceStart`, `onServerResourceStop`, `onPlayerNameChanged`, colshape events.
- `CancelEvent()` works only in `playerConnecting` (refuses the player), `onResourceStarting` (the resource stays stopped), `entityCreating` (deletes the entity), `populationPedCreating` (no ped), the game events with a `sender` (not passed on) and `chatMessage`. In `playerJoining`, `playerDropped`, `onResourceStart` and every queued event it does nothing and says nothing.
- Cancel before the first yield of the handler. Keep permissions and limits in `ServerState`, so that the decision needs no `Wait`, query or export.
- `source` is the player only in `playerConnecting`, `playerJoining`, `playerDropped` and `onPlayerNameChanged`. Every other engine event passes ids as arguments, often as strings: `tonumber` them.

## Join And Drop

- `playerJoining` has the final id in `source` and the temporary one as its argument. When another resource drops the player inside this event, later handlers see `playerJoining` after `playerDropped`: test `DoesPlayerExist(src)` before adding a roster entry, or it stays for good.
- After `DropPlayer` the rest of a burst still arrives, because those events were queued before. The roster check (`skills/common/server-facts.md` -> Events) is what stops them.
- `playerDropped(reason, resourceName, clientDropReason)` runs before the client is removed: `GetPlayerName(src)` and the identifiers still answer until the first yield, so read them at the top.
- Branch on the number `clientDropReason`, never on the text: 1 dropped by a resource, 2 the player left, 3 server, 4 replaced by a reconnect, 5 and 6 timeout, 7 shutdown, 8 to 11 and 13 rate-limit kicks, 12 too many missed OneSync frames. `resourceName` tells who called `DropPlayer`.

## Entities And Buckets

- `SetPlayerRoutingBucket` moves the ped too but raises only `onPlayerBucketChange(player, bucket, oldBucket)`. `SetEntityRoutingBucket` on a player's ped raises only `onEntityBucketChange(entity, bucket, oldBucket)` and leaves the player's own bucket as it was. A bucket tracker listens to both and never moves a player through the ped.
- Entities made by server natives (`CreateVehicleServerSetter`, `CreatePed`, `CreateObjectNoOffset`) raise only `serverEntityCreated`, perhaps before they have an owner. `entityCreating` and `entityCreated` are for entities that clients create.
- `entityCreated` and `serverEntityCreated` are queued: the entity can be gone already, so `DoesEntityExist` comes first.
- An entity refused by entity lockdown raises none of the three events, and a cancelled one raises `entityRemoved` without `entityCreated`. Count with a set of handles filled in `entityCreated`; a plain counter lowered on every `entityRemoved` goes below zero.
- Player peds pass through `entityCreating` as well. A veto there keeps the ped alive and merely suppresses `entityCreated` for the whole server, so test `IsPedAPlayer(entity)` first and leave.
- Cancelling an ambient ped or car can make the game create it again, and the event with it. Turn the population off for that bucket instead of vetoing one by one.
- In `entityRemoved` the entity no longer "exists", so a cleanup guarded with `DoesEntityExist` never runs. Its model and net id can still be read, but only before a yield.

## Health And Damage

- `onPedHealthChanged(ped, oldHealth, health, oldArmour, armour, attacker, weaponHash)` runs on the server for every change, healing and armour included: damage is `health < oldHealth`. A ped's first health report raises nothing.
- `onPedDeath(ped, attacker, weaponHash)` runs on the server when synced health falls from above 0 to 0. `attacker` is 0 when unknown. The health comes from the client that owns the ped, so check again before a kill pays anything.
- Hashes in game events do not agree on the sign. Unsigned: `weaponDamageEvent.weaponType`, `ptFxEvent.effectHash`, `ptFxEvent.assetHash`. Signed: `startProjectileEvent.weaponHash` and `.projectileHash`, `giveWeaponEvent.weaponType`, `removeWeaponEvent.weaponType`. Send every event hash through one method (`return hash > 0x7FFFFFFF and hash - 0x100000000 or hash`) before comparing with a backtick hash.
- `weaponDamageEvent` with `damageType == 3` always has `parentGlobalId` 0: the shooter is `sender`. `hitGlobalId` can be 0 and `hitGlobalIds` empty, so handle a hit without a victim.

## Client Side

- On the client register `onPlayerJoining` and `onPlayerDropped(serverId, name, slot)` with `RegisterNetEvent`. When the second one runs, neither the player index nor the state bag of that player can be read: clean up by server id. For a real departure the server sends its own `:CL:` event from `playerDropped`.
- `gameEventTriggered` and `entityDamaged` report one tick late, so there is nothing left to cancel. The numbers in `args` are signed 32-bit integers, also where the game means a float. `baseDamage` of `entityDamaged` is always `0.0`: compare health instead.
- To swap an ambient ped, handle `populationPedCreating` with the new model already loaded and call `setters.setModel` before any yield. With an unloaded model no ped appears and no error is printed.
- A resource never receives its own `onClientResourceStop`. Client cleanup belongs in `onResourceStop`.
