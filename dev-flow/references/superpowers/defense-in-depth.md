# Defense-in-Depth Validation

Adapted for FiveM from [obra/superpowers](https://github.com/obra/superpowers), MIT, Copyright (c) 2025 Jesse Vincent. Where it conflicts with the pack's SKILL.md, SKILL.md wins.

## Overview

When you fix a bug caused by invalid data, adding validation at one place feels sufficient. But that single check can be bypassed by different code paths, refactoring, or a crafted event.

**Core principle:** Validate at EVERY layer data passes through. Make the bug structurally impossible.

## Why Multiple Layers

Single validation: "We fixed the bug"
Multiple layers: "We made the bug impossible"

Different layers catch different cases:
- Entry validation catches most bugs
- Business logic catches edge cases
- Environment guards prevent context-specific dangers
- Debug logging helps when other layers fail

## The Four Layers

### Layer 1: Entry Point Validation
**Purpose:** Reject obviously invalid input at API boundary

```lua
function Name:Sell(src, item, count)
    if type(item) ~= "string" or not Config.General.Items[item] then return false end
    if type(count) ~= "number" or count % 1 ~= 0 then return false end
    if count < 1 or count > Config.General.MaxCount then return false end
    return self:RemoveAndPay(src, item, count)
end
```

### Layer 2: Business Logic Validation
**Purpose:** Ensure data makes sense for this operation

```lua
function Name:RemoveAndPay(src, item, count)
    local player = Core.GetPlayerFromId(src)
    if not player then return false end
    if player.getInventoryItem(item).count < count then return false end
    return self:Commit(player, item, count)
end
```

### Layer 3: Environment Guards
**Purpose:** Prevent dangerous operations in specific contexts

```lua
function Name:IsAllowed(src)
    if self.busy[src] then return false end
    local coords = GetEntityCoords(GetPlayerPed(src))
    return #(coords - Config.General.Coords) <= Config.General.Distance
end
```

### Layer 4: Debug Instrumentation
**Purpose:** Capture context for forensics

```lua
function Name:Commit(player, item, count)
    print("[DEBUG-sell]", player.source, item, count, debug.traceback())
    player.removeInventoryItem(item, count)
    player.addMoney(Config.General.Items[item] * count)
    return true
end
```

Remove the temporary print after the bug is proven fixed (`references/debug.md`).

## Applying the Pattern

When you find a bug:

1. **Trace the data flow** - Where does bad value originate? Where used?
2. **Map all checkpoints** - List every point data passes through
3. **Add validation at each layer** - Entry, business, environment, debug
4. **Check each layer** - Try to bypass layer 1, verify layer 2 catches it

## Example from Session

Bug: a negative `count` paid the player for items they did not have

**Data flow:**
1. NUI input → `-5`
2. `TriggerServerEvent` with `count = -5`
3. Server handler passes it on
4. `player.addMoney` runs

**Four layers added:**
- Layer 1: handler validates type, whole number and range
- Layer 2: inventory count checked on the server
- Layer 3: distance, state and duplicate requests guarded
- Layer 4: temporary print with traceback before the payment

## Key Insight

Each layer catches bugs the others miss:
- Different code paths bypass entry validation
- Exports called by other resources bypass the event handler
- Timing and duplicate requests need environment guards
- Debug prints identify structural misuse

**Don't stop at one validation point.** Add checks at every layer.
