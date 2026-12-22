# Condition-Based Waiting

Adapted for FiveM from [obra/superpowers](https://github.com/obra/superpowers), MIT, Copyright (c) 2025 Jesse Vincent. Where it conflicts with the pack's SKILL.md, SKILL.md wins.

## Overview

Flaky code often guesses at timing with arbitrary delays. This creates race conditions where it works on fast machines but fails under load, with many players or a slow client.

**Core principle:** Wait for the actual condition you care about, not a guess about how long it takes.

## When to Use

```dot
digraph when_to_use {
    "Code uses a fixed Wait/setTimeout?" [shape=diamond];
    "Is timing itself the behavior?" [shape=diamond];
    "State why the timeout is needed" [shape=box];
    "Use condition-based waiting" [shape=box];

    "Code uses a fixed Wait/setTimeout?" -> "Is timing itself the behavior?" [label="yes"];
    "Is timing itself the behavior?" -> "State why the timeout is needed" [label="yes"];
    "Is timing itself the behavior?" -> "Use condition-based waiting" [label="no"];
}
```

**Use when:**
- Code has arbitrary delays (`Wait(500)`, `SetTimeout`, `setTimeout`)
- Behavior is flaky (works sometimes, fails under load)
- A model, entity, control of an entity or player data is not there yet
- Waiting for async operations to complete

**Don't use when:**
- Timing is the behavior (debounce, throttle intervals, cooldowns)
- Always say WHY in the report if using an arbitrary timeout

## Core Pattern

Guessing at timing:

```lua
Wait(50)
local ped = NetworkGetEntityFromNetworkId(netId)
```

Waiting for the condition:

```lua
local ped = self:WaitFor(function()
    if NetworkDoesEntityExistWithNetworkId(netId) then
        return NetworkGetEntityFromNetworkId(netId)
    end
end, "ped not found", 5000)
```

## Quick Patterns

| Scenario | Pattern |
|----------|---------|
| Wait for model | `lib.requestModel(model)` |
| Wait for anim dict | `lib.requestAnimDict(dict)` |
| Wait for state | `self:WaitFor(function() return LocalPlayer.state.ready end)` |
| Wait for entity | `self:WaitFor(function() if DoesEntityExist(entity) then return true end end)` |
| Complex condition | `self:WaitFor(function() if self.ready and self.count > 10 then return true end end)` |

## Implementation

Generic polling method (asset loaders such as `lib.requestModel` already wait; see `skills/common/1nfx-lib.md`):
```lua
function Name:WaitFor(condition, description, timeoutMs)
    local deadline = GetGameTimer() + (timeoutMs or 5000)

    while GetGameTimer() < deadline do
        local result = condition()
        if result then return result end
        Wait(10)
    end

    error(("Timeout waiting for %s"):format(description))
end
```

## Common Mistakes

**❌ Polling too fast:** `Wait(0)` in a long wait - wastes CPU
**✅ Fix:** Poll every 10ms or slower

**❌ No timeout:** Loop forever if condition never met
**✅ Fix:** Always include timeout with clear error

**❌ Stale data:** Cache state before loop
**✅ Fix:** Call getter inside loop for fresh data

## When Arbitrary Timeout IS Correct

```lua
self:WaitFor(function() return self.progressStarted end, "progress start")
Wait(200)
```

200ms = 2 ticks at 100ms intervals - documented and justified in the report.

**Requirements:**
1. First wait for triggering condition
2. Based on known timing (not guessing)
3. The report explains WHY
