# Security

Every client is hostile. A mod menu can call any `RegisterNetEvent`, any `lib.callback`, any NUI callback, with any arguments, at any rate. The server is the only authority.

## Contents

- Trust Boundary
- Event Exposure
- Give-Value Hardening
- Give-Value Checklist
- Payload Bounds
- Entity, Coords, And Buckets
- Permissions
- Identifiers
- Secrets
- Atomicity And Yields
- Built-in Client Events
- Logging
- Abuse Handling
- Third-party Resources

Server hardening (`server.cfg` convars, operator access, HTTP handlers, restarts) is in `skills/common/server-hardening.md`; the audit method and severity rubric are in `checklists/review.md`.

## Trust Boundary

| Untrusted (validate) | Trusted (server-held) |
| --- | --- |
| net event / callback args | `source` |
| NUI callback data | `Config` read on the server |
| export args from other resources | framework player via `Core.GetPlayerFromId(src)` |
| client-sent coords, net IDs, entity handles | server registries (`ServerState.entities`) |
| state bag writes from clients | identifiers from `GetPlayerIdentifierByType(src, "license")` |

- Recipient of any value is `src`. Never accept a target id from the client unless the action is admin and ACE-gated.
- A server-side `TriggerEvent` reaches a `RegisterNetEvent` handler with `source == ""` (a string; the scheduler sets it from the event origin), a client-sent event carries the numeric player id, and a client handler sees `65535` for a normal server-sent event and `0` for a latent one (a guard that accepts only `65535` throws every latent event away). Where only a real client may trigger the handler, test `type(src) == "number" and src > 0`; `src <= 0` alone throws on the empty string.
- Server checks position, items carried, and cooldown itself and throttles every event a client can fire.

## Event Exposure

- `RegisterNetEvent` makes the name callable by every client with any arguments (`RegisterServerEvent` is its deprecated alias). Register a net event only for a deliberate public endpoint.
- Exposure is per resource and per event name, not per handler: once any script of the resource calls `RegisterNetEvent(name)`, every `AddEventHandler(name, ...)` in that resource is client-callable too. Server-only logic is a method or a name the resource never net-registers.
- Events raised by the server or the framework use `AddEventHandler` (local as long as nobody net-registers the name): `playerDropped`, `playerConnecting`, `onResourceStart`, `onResourceStop`, `1nfx_core:playerLoaded`, `1nfx_core:playerDropped`, `txAdmin:events:*`. Registering one of them with `RegisterNetEvent` lets a client fake "character loaded" or "restart warning" (lint rule `net-event-lifecycle`).
- A net-origin event whose name the resource did not register with `RegisterNetEvent` is dropped with `event <name> was not safe for net` in the console; the fix is the registration on the receiving side, never a wider trust.
- No dispatcher that runs an export, event, function or `Config` key named by a client string; the client sends an id the server looks up in its own registry.
- `GetInvokingResource()` names the calling resource for local events and exports; it is never the gate for an event a client can also fire.
- An export that takes a player `src` verifies the player exists and may do the action, like a net event.

## Give-Value Hardening

Applies to buy, sell, craft, harvest, reward, trade, drop, pickup, payout.

Vulnerable:

```lua
RegisterNetEvent(scriptname .. ":SV:buy", function(item, price)
    local src = source
    local xPlayer = Core.GetPlayerFromId(src)
    xPlayer.removeAccountMoney("money", price)
    xPlayer.addInventoryItem(item, 1)
end)
```

Hardened (integration calls are methods of the same module, see `skills/common/core-api.md`):

```lua
function TemplateServer:Buy(src, payload)
    if self:IsThrottled(src, "buy", Config.General.throttle_ms.buy) then
        return false
    end
    if type(payload) ~= "table" or type(payload.shopId) ~= "string" or type(payload.item) ~= "string" then
        return false
    end
    local amount = payload.amount
    if math.type(amount) ~= "integer" or amount <= 0 or amount > Config.General.max_amount then
        return false
    end
    local shop = Config.Shops[payload.shopId]
    local item = shop and shop.itemIndex[payload.item]
    if not item then
        return false
    end
    if #(GetEntityCoords(GetPlayerPed(src)) - shop.coords) > Config.General.interact.distance + 3.0 then
        return false
    end
    if not self:CanPurchase(src, shop, item, amount) then
        return false
    end
    if self.ServerState.inFlight[src] then
        return false
    end
    self.ServerState.inFlight[src] = true
    local cost = item.price * amount
    if self:GetMoney(src, item.account) < cost then
        self.ServerState.inFlight[src] = nil
        return false, Config.Text.not_enough_money
    end
    if not self:CanCarryItem(src, item.name, amount) then
        self.ServerState.inFlight[src] = nil
        return false, Config.Text.inventory_full
    end
    self:RemoveMoney(src, item.account, cost)
    self:AddItem(src, item.name, amount)
    self.ServerState.inFlight[src] = nil
    self:Log(src, "Shop", ("%s x%d (%d %s) @ %s"):format(item.name, amount, cost, item.account, payload.shopId))
    return true
end
```

## Give-Value Checklist

1. Identity = `src` only.
2. Item, price, account, limits come from server `Config` / DB, never from the payload.
3. Quantity = positive bounded integer (`math.floor`, reject `<= 0`, NaN, `> max`).
4. Proximity / state check (distance, alive, bucket, job, cooldown).
5. Affordability and carry checks right before the mutation.
6. In-flight lock or single DB transaction around check + mutate.
7. Throttle per source; one-shot rewards stored server-side as claimed.
8. Audit log through the module's `Log` method.

## Payload Bounds

- Strings: `type(s) == "string" and #s > 0 and #s <= 64` (or the documented max).
- Counts, ids and money: `math.type(value) == "integer"` plus a minimum and a maximum. `tonumber` with `% 1` lets `"0x10"`, `" 10 "` and `5.0` through. Real numbers: `type(value) == "number"`, `value == value` (NaN), finite bounds.
- Money is an integer in the smallest unit from end to end: `/` always gives a float and `math.floor(19.99 * 100)` is `1998`. A percentage is `price * pct // 100`; the second share of a split is `total - share`.
- Tables: check `type`, cap list length (`#list <= 50`), never iterate an unbounded client table. msgpack allows huge and deeply nested payloads, so cap key count and nesting depth before iterating, `json.encode`-ing, forwarding or storing one; reject an oversized payload, never truncate it silently.
- A wrong type is rejected, not coerced: a table where a string was expected ends the handler instead of becoming `tostring(value)`. A client table with a metatable is a function reference that throws on index: reject `getmetatable(value) ~= nil` before reading it. An array with a hole arrives as a map, so read `t[i]` up to a bounded count, never `#t` or `ipairs`.
- `json.decode` does not throw on bad input, it returns `nil`, so `pcall` alone lets `nil` through: check `type(text) == "string"` and a length cap, decode, then reject `nil`.
- Reject unknown enum values: `if not Config.Shops[shopId] then return false end`.

## Entity, Coords, And Buckets

```lua
local entity = NetworkGetEntityFromNetworkId(netId)
if not entity or entity == 0 or not DoesEntityExist(entity) then
    return false
end
if GetEntityRoutingBucket(entity) ~= GetPlayerRoutingBucket(src) then
    return false
end
if #(GetEntityCoords(GetPlayerPed(src)) - GetEntityCoords(entity)) > 5.0 then
    return false
end
```

- Prefer server ids from your own registry (`self.ServerState.entities[id]`) over client net IDs.
- Never trust client-sent coords for rewards; read the ped coords on the server.

## Permissions

- Admin actions: `IsPlayerAceAllowed(src, "infrontofx.admin")` on the server.
- Job gates: read job on the server (`Core.GetPlayerFromId(src).getJob()`), never from the payload.
- A UI flag like `isAdmin` means nothing; the server re-checks.
- A command or export that gives value to another player is ACE-gated on the caller, resolves the target on the server, and logs both identifiers. Test a new grant with `test_ace <principal> <object>` in the server console before relying on it.
- Confirm a target with `GetPlayerName(target)` or `DoesPlayerExist(target)`; `GetPlayerIdentifiers(target)` returns a table (truthy) even for an invalid id.
- Check `IsPlayerAceAllowed` on the action path, never in a per-player timer loop (a tight poll has crashed servers, citizenfx/fivem#2547).

## Identifiers

- Identity is `GetPlayerIdentifierByType(src, "license")` (or `license2`) read on the server for the runtime `src`, never a payload field.
- Keep one primary key scheme per database (a DB keyed by `license` keeps that key). Store every identifier a player connects with next to the account key so a changed license can be matched through `fivem`, `discord` or `steam` and migrated.
- `xbl` and `live` identifiers were retired in April 2026 (Cfx notice); never key data on them. A `license` can change after the 2026-06-24 Account Security Update, and a player can set an older linked identity back as default.
- Ban and whitelist on the strongest identifiers plus `GetPlayerToken` values; `ip` is weakest (shared NAT, rotates). Run the check in `playerConnecting` through `deferrals` and call `deferrals.done()` exactly once.
- `sv_authMinTrust` is effectively a no-op (the always-present `ip:` identifier reports trust 5). `sv_authMaxVariance` below 5 rejects players with no `license` or `steam` identifier.

## Secrets

- Secrets (webhooks, tokens, passwords, API keys) live in server-only config files (`config/config.server.lua`, listed in `server_scripts` only), never in convars and never in `shared_scripts` / `client_scripts` / `files` (including globs such as `config/**`).
- If an old config was shared, split the secret into a new server-side file and leave an empty value in the shared file.
- Never send a secret to a client through an event, callback, or export.
- Never place secrets in shared config, NUI files, or client Lua.
- When a secret is found in code, do not copy it into a report; state only the location.
- Add server config files to `.gitignore` for public repos.
- Convars are not a safer place: `set` hides a value from clients but every server resource can read it with `GetConvar`, `setr` is readable by every client, and `sets` is published in `info.json` and the server list. This is why house secrets stay in server-only config files.
- Lint rule `secret-surface` fails a manifest that lists a secret-named or `*.server.*` file (or a glob that matches one) in `shared_scripts`, `client_scripts` or `files`.

## Atomicity And Yields

- `MySQL.*.await`, `lib.callback.await`, `Wait`, `Citizen.Await` yield. After a yield, re-validate the player (`self:GetIdentifier(src) == identifier`) before mutating RAM state - source ids are recycled.
- For DB economies use `MySQL.transaction.await` or conditional updates (`UPDATE ... SET money = money - ? WHERE identifier = ? AND money >= ?`).

## Built-in Client Events

`weaponDamageEvent`, `explosionEvent`, `startProjectileEvent`, `ptFxEvent`, `clearPedTasksEvent`, `giveWeaponEvent`, `removeWeaponEvent`, `removeAllWeaponsEvent` are client-originated. Validate or `CancelEvent()` them in anti-cheat resources; never use them as proof of a gameplay action.

- `sender` is the reporting player and arrives as a string: `tonumber(sender)` before comparing it or using it as a table key (so `playerDropped` cleanup finds the key). No field the sender controls (weapon hash, damage, target, owner net id) may grant money, items, kills or eligibility.
- `weaponDamageEvent` `data.weaponType` is an unsigned 32-bit hash while backtick and `joaat` hashes are signed (`2982836145` against `-1312131151` for `weapon_rpg`, citizenfx/fivem#3827); subtract `0x100000000` when it is above `0x7FFFFFFF` before comparing. `data.weaponDamage` is `0` unless `overrideDefaultDamage` is set, and `data.hitComponent` is only parsed for `damageType >= 2`.
- `CancelEvent()` stops the server routing the event on, not the other handlers of that event, and it does not reliably undo damage that already applied (citizenfx/fivem#2395); validate the outcome too.
- `removeAllWeaponsEvent` carries the net id of a ped another player owns: cancel it unless a server-authorized flow expects that sender to disarm that ped, or `block_net_game_event "REMOVE_ALL_WEAPONS_EVENT"`.
- Rate-limit per `sender` (particles, projectiles, explosions); reject, cancel or log, and never ban on one unverified event. Convars that blunt the abuse are in `skills/common/server-hardening.md`.

```lua
function GuardServer:OnExplosion(sender, ev)
    local src = tonumber(sender)
    if not src or src <= 0 then
        return
    end
    local now = GetGameTimer()
    if now - (self.ServerState.lastExplosion[src] or 0) < 250 or (tonumber(ev.damageScale) or 0) > 1.0 then
        CancelEvent()
        return
    end
    self.ServerState.lastExplosion[src] = now
end

AddEventHandler("explosionEvent", function(sender, ev)
    GuardServer:OnExplosion(sender, ev)
end)
```

`lastExplosion` is a per-player table: clear it in `playerDropped` like every other `[src]` map.

## Logging

- Log every value mutation with who, what, amount, and where via the module's `Log` method.
- Do not log secrets or full payloads from clients without truncating. Redact keys named `password`, `secret`, `token`, `apikey`, `authorization`, `cookie`, `webhook`; cap depth, string length and key count.
- Queue and batch logs instead of one request per event, with a capped queue.

## Abuse Handling

- Reject and log invalid input; do not auto-punish for it. Log the rejection with `src`, the event name, the reason and bounded key fields, and rate-limit or batch those logs so logging is not itself a spam path.
- Keep an append-only audit trail for value mutations (event, actor `src` and identifier, target, item, amount, balance after). A dupe is repaired by reconstruction, and without a trail nobody knows who to roll back.
- Add a sanity envelope for the economy: alert when a player's money or item delta in a time window passes a plausible ceiling. It catches the exploit nobody predicted; the alert comes before any punishment.
- A reward, claim, craft, payment or transfer that can be retried carries a request id or a claimed flag stored on the server; a cooldown alone is not replay protection. Make a retry return the original result instead of granting twice.

## Third-party Resources

Red flags: obfuscated Lua, `load()` of HTTP responses, `PerformHttpRequest` to unknown hosts, `os.execute`, `io.popen`, large base64 blobs. Do not run leaked resources. Do not touch an obfuscated resource's files or manifest.

- The FXServer sandbox blocks `os.execute` and `io.popen` (only an emulated `ls`/`dir`) and limits `SaveResourceFile` to the calling resource. It does not block `load()`: a resource that `load()`s a fetched string is a live backdoor, so that is the red flag to hunt.
- `server.cfg` grants widen the sandbox: `add_filesystem_permission`, `add_convar_permission`, `add_unsafe_worker_permission`, `add_unsafe_child_process_permission` (a child process escapes the sandbox entirely). Audit them before adding a resource that asks for one.
- CFX Asset Escrow encrypts Lua, `.yft`, `.ydd` and `.ydr` files; NUI (HTML, CSS, JS) is not covered, so a value in a NUI file is public. A resource that must hide something keeps the value on the server.

## Locks, Permissions, Client Claims

Read from the FiveM source or measured outside this server; not tested here.

- Hold the in-flight lock as a token and release only your own: `local lock = {}`, `self.ServerState.inFlight[src] = lock`, and after a yield clear it only when `self.ServerState.inFlight[src] == lock`. The id can belong to another player by then.
- Stock ESX money methods do not refuse an overdraft and return nothing (check the installed `1nfx_core`). Read the balance and debit in one step without a yield, compare the balance with the expected value afterwards, then add the item, compare the item count, and pay back when it did not arrive.
- Throttle floors that fit most actions: 50 ms only for cheap, coalesced state updates, 250 to 500 ms for normal player actions, 1000 ms and more for rewards, crafting, database and webhook work.
- In the ACL any matching `deny` wins and everybody inherits `builtin.everyone`: `add_ace builtin.everyone <object> deny` also locks the admins out. Give `allow` to groups and leave the rest out.
- A resource granted the bare object `command` can run every console command. Grant single ones: `add_ace resource.<name> command.add_principal allow`.
- A value put into `ExecuteCommand` can add arguments or cut the line: spaces split, and an argument that starts with `#` or `//` ends the command. Match every inserted field against `^[%w_:%.%-]+$`; quotes are not enough.
- More game events a client can send at will: `respawnPlayerPedEvent`, `fireEvent`, `vehicleComponentControlEvent`, `givePedScriptedTaskEvent`. Treat them like `weaponDamageEvent`.
- Do not cancel `explosionEvent` by default: Cfx staff advise against it because clients drift apart. Decide per `explosionType` and write the decision down. `sender` is often the victim's client and `ownerNetId` is an entity, not a player, so the owner of that entity is only a lead and never a reason to punish `sender`.
- Never call a value that came from a client. A function from another resource arrives as a table: recognise it with `rawget(value, "__cfx_functionReference")`, not with `type(value) == "function"`.
- Refuse a position report that is old or needs an impossible speed, measured against the server's own last position of the ped.
- Count refused calls per player and action. Ignore that player for a while, then alert staff, and only after that kick.
- Before a public event or export changes something, ask whether the entity was made by the server and stands in `ServerState`: a client claim that it is theirs, empty, near or damaged decides nothing. Refuse entities the server did not create for anything valuable.
- Selling a resource with Asset Escrow: upload a zip (1 GB at most) at portal.cfx.re, again for every update; there is no public API. On a server that did not buy it the start fails with `You lack the required entitlement`. Test the escrowed build itself, not only the source.
- Escrowed Lua is no place for a secret either: a cracked copy shows it. Search a build for keys, bearer tokens and webhook addresses before it leaves the server, and keep `.git`, tests and notes out of the zip.
- Protect value by keeping it on the server, not by obfuscating Lua. Obfuscation stops nobody for long, and to an honest owner it looks like a backdoor.
