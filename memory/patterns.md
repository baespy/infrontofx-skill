# Patterns

Proven implementations for high-performance FiveM resources. Copy the shape, keep house style.

## Contents

- Wire Encoding
- KVP Snapshot With Signature
- Owner Name TTL Cache
- Player Sessions And Scoped Sync
- Server Time Offset
- DUI Pool
- Exports Wrapper
- Gated Actions
- World-anchored prompt without per-frame NUI (2026-11-14)
- Skip NUI resend when data is unchanged (2026-11-14)
- Sorted Texture Override Catalog Slices (2026-11-15)
- Build-Aside Reload
- Linked Trade Save
- Save Sequence Guard
- State Bag Render

## Wire Encoding

Large snapshots repeat the same keys thousands of times. Replace string keys with negative indexes plus a key dictionary; decode on the client. Falls back to plain events when encoding is not smaller.

- Use when: snapshot of 100+ entities with identical shape.

```lua
ResourceWire = {}

function ResourceWire:Encode(value)
    local keys, indexes = {}, {}
    local function encode(node)
        if type(node) ~= "table" or getmetatable(node) then
            return node
        end
        local result = {}
        for key, child in pairs(node) do
            local encodedKey = key
            if type(key) == "string" then
                local index = indexes[key]
                if not index then
                    index = #keys + 1
                    keys[index], indexes[key] = key, index
                end
                encodedKey = -index
            end
            result[encodedKey] = encode(child)
        end
        return result
    end
    return encode(value), keys
end
```

Server sends `scriptname .. ":wireSnapshot"` with `(event, encoded, keys)`; client decodes and re-fires the original event locally, accepting only events prefixed with `scriptname .. ":"`.

## KVP Snapshot With Signature

Fast restart without a full table scan.

1. On change, encode all entities to JSON and `SetResourceKvp(KVP_SNAPSHOT, encoded)` only if the string changed.
2. Store a signature `count:stateSum:maxTimestamp` when every entity is clean, otherwise `"dirty"`.
3. On start: if signature is `"dirty"`, trust the snapshot. Otherwise compare against `SELECT COUNT(*), SUM(state), MAX(timestamp)`; equal -> load snapshot, different -> full SELECT.

## Owner Name TTL Cache

```lua
function NameServer:GetOwnerName(identifier)
    local cache = self.ServerState.ownerNameCache
    local now, cached = GetGameTimer(), cache[identifier]
    if cached and now < cached.expires then
        return cached.name
    end
    local name = self:ResolveOwnerName(identifier)
    cache[identifier] = { name = name, expires = now + 30000 }
    return name
end
```

Persist last known names in KVP so offline owners still show a name.

## Player Sessions And Scoped Sync

- `ServerState.playerSessions[src] = { identifier, bucket }` created on `:SV:ready`, removed on drop.
- All pushes iterate sessions (and filter by bucket) instead of `-1`.

## Server Time Offset

Server sends `os.time()` with the snapshot; client stores `serverTimeOffset = serverTime - GetCloudTimeAsInt()` and computes countdowns locally with `GetCloudTimeAsInt() + offset`.

## DUI Pool

See `skills/ui/dui.md`.

## Exports Wrapper

```lua
exports("GetZoneState", function(zoneId)
    return NameServer:GetZoneState(zoneId)
end)
```

An export declared with `exports("Name", function(...) ... end)` needs no global function and no manifest entry.

## Gated Actions

Owner-customizable decisions are methods of the server module, written directly in `core/`; the action asks them before and after it runs:

```lua
function NameServer:Execute(src, entity)
    if not self:CanExecute(src, entity) then
        return false
    end
    local rewards = self:RollRewards(entity)
    self:OnExecuted(src, entity, rewards)
    return true
end
```

Keep the owner-tunable values in `Config`; the methods hold the logic.

## World-anchored prompt without per-frame NUI (2026-11-14)

`1nfx_textui` hologram prompts (`ShowHologram`) draw from one shared DUI (`html/hologram.html`, 1024x128, created on first use, removed after 60 s idle) with `SetDrawOrigin` + `DrawSprite` every frame. The DUI gets a message only when text/key changes (`set`) or when a hold starts/ends (`hold` with `elapsed`/`duration`, `release`); the ring animates in JS. Readiness comes from NUI callback `duiReady` (page posts to `https://<resource>/duiReady`, resource name passed in the query string) with a 2 s fallback. The old `1nfx_statushud` hub module for the hologram was removed. Use this pattern for any marker that follows a world position instead of sending screen X/Y to NUI each frame.

## Skip NUI resend when data is unchanged (2026-11-14)

`1nfx_allmenu` `AllMenu:ReplaceData(key, value)` compares `json.encode` of old/new before pushing a fetched section (events, gangsList, cooldowns, gangStory, playtimeLeaderboard). Only use it for sections that every other writer pushes or marks dirty; `MyGangData` is excluded because `ResolveCurrentPlayerGang` writes it silently.

## Sorted Texture Override Catalog Slices (2026-11-15)

- Date: 2026-11-15
- Game build: 3095
- Symptom: Streaming texture overrides flickered across LOD transitions when 3D drawable meshes and their `+hi`/`+hidr` dictionaries landed in different scanner slices, and native call ring-buffer tracing wasted frame time when left enabled in production.
- Cause: Grouping drawables separately from texture dictionaries placed paired base and high-detail entries hundreds of indices apart, and native call tracing defaulted on.
- Fix: Sort compiled catalog entries by target source name during startup catalog compilation so paired drawables and `+hi`/`+hidr` dictionaries sit in the same scan slice, free the raw config table (`Config.<Catalog> = nil`) once Structure-of-Arrays tables are populated, and default native call tracing to `false`.

## Build-Aside Reload

- Date: 2026-11-27

Rebuild a shared catalog into a local table and swap it in with one assignment, so no reader ever sees an empty or half-built table (an empty inventory saved over real data is the failure; ESX `RefreshItems` clears before its SELECT returns).

- Use when: reloading items, jobs or shops from the database while players are online.

```lua
function ItemServer:Reload()
    local rows = MySQL.query.await("SELECT name, weight FROM items")
    if not rows or #rows == 0 then
        return
    end
    local items = {}
    for i = 1, #rows do
        items[rows[i].name] = rows[i]
    end
    for name, item in pairs(self.ServerState.pendingItems) do
        items[name] = item
    end
    self.ServerState.pendingItems = {}
    self.ServerState.items = items
end
```

Push the change to online players as one shared diff, not each player's full inventory (300 items to 50 players measured 1.04 MB against 3.3 KB, external).

## Linked Trade Save

- Date: 2026-11-27

When value moves between two owners, build both rows in the same frame and write them in one transaction; saving the sides separately leaves a crash window (`memory/security-exploits.md` -> Trade saved as two separate rows).

```lua
function TradeServer:Commit(giver, receiver)
    local linked = self.ServerState.linked
    linked[giver], linked[receiver] = true, true
    local ok = MySQL.transaction.await({
        { query = self.SaveQuery, values = self:BuildRow(giver) },
        { query = self.SaveQuery, values = self:BuildRow(receiver) },
    })
    linked[giver], linked[receiver] = nil, nil
    if not ok then
        self.ServerState.dirty[giver], self.ServerState.dirty[receiver] = true, true
    end
    return ok
end
```

No yield between building the two rows. Keep both players out of the solo autosave lane until the pair is written, or a solo lane commits half of it. Framework-owned money and items stay with the framework's own persistence.

## Save Sequence Guard

- Date: 2026-11-27

Every saved row carries a monotonic `save_seq BIGINT NOT NULL DEFAULT 0` and a write refuses to land behind a newer one.

- Use when: saves of one row can overlap (a retry, a late autosave, a second writer). Skip it when exactly one writer touches the row.

```lua
function SaveServer:Write(identifier, data, seq)
    local affected = MySQL.update.await("UPDATE users SET data = ?, save_seq = ? WHERE identifier = ? AND save_seq < ?", { json.encode(data), seq, identifier, seq })
    if affected == 0 then
        self.ServerState.superseded = self.ServerState.superseded + 1
    end
end
```

Seed the sequence from the larger of the database value and a KVP copy plus one, and store it before the write goes out so a crash never reuses it. `NOT NULL DEFAULT 0` matters: with NULL, `save_seq < ?` is never true and the row never saves. Zero affected rows means superseded, not failed: count it and never retry it.

## State Bag Render

- Date: 2026-11-27

The server sets a small visual state on `Player(src).state`, each client renders local non-networked props from it. Never create the replicated state from the client, and never use a local prop handle as proof of ownership or reward.

```lua
function AttachClient:OnState(bagName, value)
    self:ClearBag(bagName)
    local token = {}
    self.PlayerState.latest[bagName] = token
    if type(value) ~= "table" then
        return
    end
    local deadline = GetGameTimer() + 5000
    local player = GetPlayerFromStateBagName(bagName)
    while (player == 0 or not DoesEntityExist(GetPlayerPed(player))) and GetGameTimer() < deadline do
        Wait(100)
        player = GetPlayerFromStateBagName(bagName)
    end
    if self.PlayerState.latest[bagName] ~= token or player == 0 or not DoesEntityExist(GetPlayerPed(player)) then
        return
    end
    self:Render(bagName, player, value)
end

AddStateBagChangeHandler("attach", nil, function(bagName, _, value)
    AttachClient:OnState(bagName, value)
end)
```

The handler can run before the player exists on this client and does not run again, so it waits with a limit and stops when a newer value took over. Clear by bag name first (the player may not resolve when the key is cleared), and clear again on stream-out, player drop and `onResourceStop`.

## Wire Names, Shared Limits, Imports

- Date: 2026-12-25

- Small numbers instead of long names on the wire: sort the names once at load, number them, and send the number. Without the sort the server and the client number them differently.
- A limit for every net event of the server can live in one shared file that all resources load first: it replaces `RegisterNetEvent` and `AddEventHandler` in that Lua state, so no handler changes. Guard only names that were net-registered, keep one raw handler per event, and start each real handler with `Citizen.CreateThreadNow`, or the limit is counted once per handler. JS and C# resources are not covered.
- `@other/file.lua` is read from the disk of any known resource, started or not. A changed import reaches a resource only when that resource starts again.
