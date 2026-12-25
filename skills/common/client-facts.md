# Client Facts

What the client runtime really does, for code that already follows the house rules. Read from the source (citizenfx/fivem `7ed0acb0`, Legacy client) and reworded for this pack.

## Start And Frames

- Joining players: `onResourceStart` fires before any client script is loaded. Start in `onClientResourceStart` or a thread. `GetResourceState(x) == "started"` is already true then, before `x` registered its exports.
- The first body of a `CreateThread` runs after the files of all resources: it needs no startup `Wait` to see them.
- Keep file-level code light: one slow file blocks the frame for everybody.
- Pace movement by `GetFrameTime()` or a `GetGameTimer()` difference, never by loop count.
- `onResourceStop` does not run when the player leaves the server: write KVP when the value changes.

## Players And Entities

- `GetPlayerFromServerId(id)` is `-1` outside your scope and `GetPlayerPed(-1)` is your own ped. Check for `-1`, or the code acts on the player itself.
- Send and store server ids, never player indexes: indexes are reused.
- `onPlayerJoining` and `onPlayerDropped` on the client mean entered and left my scope.
- Wait for a net id by polling `NetworkDoesEntityExistWithNetworkId`, with a timeout. `NetToVeh` and the others return 0 and print a warning on every miss.
- A net id sent right after creation can be unknown on the server: wait there, bounded, then check type, model, owner and distance.
- `NetworkGetEntityOwner` returns a player index on the client. Every `NetworkRequestControlOfEntity` loop has a timeout and a failure path.
- Keep the net id of a created vehicle, not only the handle: when another client takes it over, the creator's copy can disappear although the vehicle still exists.

## State Bags

- A handler can run before the entity exists here (`GetEntityFromStateBagName` is 0) and does not run again: wait, bounded, and drop the result when a newer value came.
- Leaving scope removes the bag without a call, and coming back sends every key again: handlers must give the same result twice.
- `replicated` is true only for this client's own writes. `if not replicated then return end` throws every server value away.
- On an entity this client just made, write each replicated key once with its final value: the queue keeps the first.
- Fetch `Entity(entity).state` again whenever the entity is resolved again; an old proxy can point at another entity.

## Storage (KVP)

- KVP is one database for all servers, by resource name: put a server name in every key, and never store tokens or admin flags. Other resources can read it.
- Use `SetResourceKvpNoSync`; the plain one flushes the disk each time. `GetResourceKvpInt` gives 0 for a missing key, so use a string key when "not set" matters.
- Always reach `EndFindKvp`: 64 handles for all resources, freed by nothing else.

## Keys And Commands

- A default key is saved on the player's side at the first registration, by resource and command name. A new default never reaches them, and renaming loses their rebind: choose it before release.
- Register `-name` with every `+name`, and read `-name` as stop, not as key released: NUI focus ends a held key.
- With NUI focus, mappings do not fire: close the menu from a key listener in the page.
- Two resources with one command name: the later handler wins, and stopping the first removes the command for both.

## NUI

- Messages sent before the page has its listener are gone, and calls to `SendNUIMessage` or `SetNuiFocus` at file level do nothing. The page sends `uiReady`; answer each one, not only the first, because a renderer crash reloads the page while Lua keeps running.
- `RegisterNuiCallback` is not another name for `RegisterNUICallback`. A missing `cb` never times out, and `cb()` with no argument sends no answer: always `cb({ ok = true })`.

## Reading resmon

- `CPU msec` is an average of 64 frames: a 6.4 ms stall every 64 frames reads as 0.10. Record a profile for loops that sleep.
- Time inside an export is charged to its owner. `Memory` is the script heap only. The NUI page is not in resmon.
- An entity made inside an export belongs to the resource that owns the export.

## Storage, Frames, Bags In Detail

- `SetResourceKvp` takes text only: `0` or `false` raise `Argument at index 1 was null`. Use `json.encode(value)`, `tostring(value)` or `SetResourceKvpInt`.
- Read a KVP key with the getter that belongs to its setter; another one raises an error. A setting that changes its type needs a new key.
- `FlushResourceKvp` exists only on the server.
- `StartFindKvp` returns `-1` when no handle is free, and `FindKvp(-1)` then looks like an empty store: test the handle.
- `Wait(17)` usually takes two frames at 60 FPS. To save CPU, wait clearly longer than a frame.
- Your own replicated write comes back from the server: the handler runs twice, and fast writes jump back for a moment. Keep a counter in the module, not in the bag.
- `NetworkDoesNetworkIdExist` says yes too early, before the entity has a handle here: it does not replace `NetworkDoesEntityExistWithNetworkId`.
- Remove props drawn from a state bag when the player or entity is gone from this client, not only when the key changes: leaving the scope calls no handler.
