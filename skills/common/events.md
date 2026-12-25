# Events, Callbacks, Exports

## Naming

```lua
scriptname .. ":SV:execute"
scriptname .. ":SV:getShop"
scriptname .. ":CL:syncState"
scriptname .. ":CL:removeEntity"
```

- `:SV:` = handled on server, `:CL:` = handled on client. Action in camelCase.
- Always build from `scriptname` (`local scriptname = GetCurrentResourceName()`); never hardcode the resource name, so a renamed resource keeps working and names never collide.
- Events the server or the framework raises (`playerDropped`, `onResourceStop`, `1nfx_core:playerLoaded`, `txAdmin:events:*`) are listened to with `AddEventHandler`, never `RegisterNetEvent`; a client could fire them (`skills/common/security.md` -> Event Exposure). The opposite holds on the client: an event the server sends with `TriggerClientEvent` reaches only resources that called `RegisterNetEvent` for that name themselves, so every client resource that listens to `1nfx_core:playerLoaded` or another server-sent name registers it.
- Third-party events keep their own names (`pNotify:SendNotification`). Framework events use the `1nfx_core:*` names (`1nfx_core:playerLoaded`, `1nfx_core:setJob`); legacy `esx:*` names still fire locally for old resources but new code listens to `1nfx_core:*`.

## Request / Response - lib.callback

Client:

```lua
local ok, result = lib.callback.await(scriptname .. ":SV:buy", false, {
    shopId = shopId,
    item = itemName,
    amount = amount,
})
```

Server:

```lua
lib.callback.register(scriptname .. ":SV:buy", function(source, payload)
    local src = source
    return TemplateServer:Buy(src, payload)
end)
```

- Callback bodies stay one line: capture `src`, delegate to a module method that returns `success, data`.
- Use `lib.callback.await` inside threads/NUI callbacks; avoid nested callback pyramids.
- Request/response uses `lib.callback`, not a pair of events going back and forth.

## Fire-and-forget Server Events

```lua
RegisterNetEvent(scriptname .. ":SV:setTarget", function(entityId)
    local src = source
    if type(entityId) ~= "number" then
        return
    end
    NameServer:SetTarget(src, entityId)
end)
```

## Server -> Client

```lua
TriggerClientEvent(scriptname .. ":CL:syncState", src, payload)
```

- Target a source or a session set. `-1` only for rare global announcements, and coalesce those into rounds (debounce).
- For many recipients loop `self.ServerState.playerSessions` (players that actually need the data).
- Large snapshots: encode with the dictionary wire (`memory/patterns.md` -> Wire Encoding).

## Validation Order In Every Server Handler

1. `local src = source` (first line, before any yield). Where the handler is meant for real clients only, reject a non-number or `<= 0` source (`type(src) ~= "number" or src <= 0`): a server-side `TriggerEvent` arrives with `source == ""`.
2. Throttle: `if self:IsThrottled(src, "buy", Config.General.throttle_ms.buy) then return false end`.
3. Shape: `type(payload) == "table"`, each field type, string length, numeric range, integer.
4. Lookup in server catalog (`Config.Shops[shopId]`) - reject unknown ids.
5. Player state: alive, distance to the interaction, routing bucket, job/permission.
6. Owner gate: a module method such as `self:CanPurchase(src, ...)` when the owner needs a veto point.
7. In-flight lock -> check balance/inventory -> mutate -> release lock.
8. Respond / notify / log.

Full hardening detail: `skills/common/security.md`.

## Throttle Method

```lua
function NameServer:IsThrottled(src, key, limit)
    local now = GetGameTimer()
    local bucket = self.ServerState.throttle[src]
    if not bucket then
        bucket = {}
        self.ServerState.throttle[src] = bucket
    end
    if now - (bucket[key] or 0) < limit then
        return true
    end
    bucket[key] = now
    return false
end
```

Clear `self.ServerState.throttle[src]` on `playerDropped`.

## Exports

```lua
exports("GetZoneState", function(zoneId)
    return NameServer:GetZoneState(zoneId)
end)
```

- Declare the export inline with `exports("Name", function(...) ... end)` delegating to a module method. Do not leave a global wrapper function behind (`function Name() ... end` followed by `exports("Name", Name)`); convert it to the inline form.
- Several exports can sit together at the bottom of `core/sv_main.lua` / `core/cl_main.lua`.
- Validate export input like a net event; other resources are not trusted to pass correct types.
- Return `false, reason` for a failure, never `nil, reason`: returns are packed and a `nil` first value can drop the rest.
- Return plain data (no module tables, no functions).
- Never rename an export that other resources or JS call through `exports[scriptname]`.

## Commands

```lua
RegisterCommand(Config.General.commands.save, function(source)
    local src = source
    if src ~= 0 and not IsPlayerAceAllowed(src, scriptname .. ".save") then
        return
    end
    NameServer:SaveAll()
end, true)
```

- Restricted (`true`) for admin commands, plus an ACE check on an object of your own, granted with `add_ace group.admin <resource>.save allow`. Never test `command.<name>`: an unrestricted registration of that name gives it to `builtin.everyone`, and `true` is ignored when the name was already registered open.
- Command names come from `Config.General.commands` so owners can rename them.

## Client Key Binds

Use `lib.addKeybind` or `RegisterKeyMapping` + command so players can rebind; read `IsControlJustReleased` only inside `point:nearby()` or an active-state loop. A mapping cannot be unregistered: register each once at load, never inside a loop or an event that can refire. For press-and-hold register a `+command` / `-command` pair and keep a flag between them instead of polling. A control that must be rebound is disabled with `DisableControlAction` each frame while active and read with `IsDisabledControlJustPressed`.

## Commands, Vetoes, Silent Events

Read from the FiveM source or measured outside this server; not tested here.

- Command arguments are strings. Read a count or an id with `args[1] and args[1]:match("^%d+$") and math.tointeger(tonumber(args[1]))` and then a range check, so that a sign, a space, hex or an exponent is refused.
- Register a command for everybody with `false`. An `add_ace builtin.everyone command.<name> allow` line in `server.cfg` is no replacement: the server deletes that entry together with the command, so after the first restart of the resource nobody may use it.
- `TriggerEvent` returns `false` when a handler called `CancelEvent()` and the number `2146290430` when nobody did. A veto point tests `if not TriggerEvent(name, data) then`; never compare the result with `true`.
- For an event that may run only between two server resources, compare `GetInvokingResource()` with a list of known names, and read it before the first yield. It is no protection for a name that is net-registered.
- When a name could be handled by a stopped resource or misspelled, the console stays silent: there is no message for an event without a handler. Print in the receiving handler to prove that it arrived.
