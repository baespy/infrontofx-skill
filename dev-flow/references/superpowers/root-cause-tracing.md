# Root Cause Tracing

Adapted for FiveM from [obra/superpowers](https://github.com/obra/superpowers), MIT, Copyright (c) 2025 Jesse Vincent. Where it conflicts with the pack's SKILL.md, SKILL.md wins.

## Overview

Bugs often manifest deep in the call stack (money paid twice, entity spawned in the wrong place, query run with a nil identifier). Your instinct is to fix where the error appears, but that's treating a symptom.

**Core principle:** Trace backward through the call chain until you find the original trigger, then fix at the source.

## When to Use

```dot
digraph when_to_use {
    "Bug appears deep in stack?" [shape=diamond];
    "Can trace backwards?" [shape=diamond];
    "Fix at symptom point" [shape=box];
    "Trace to original trigger" [shape=box];
    "BETTER: Also add defense-in-depth" [shape=box];

    "Bug appears deep in stack?" -> "Can trace backwards?" [label="yes"];
    "Can trace backwards?" -> "Trace to original trigger" [label="yes"];
    "Can trace backwards?" -> "Fix at symptom point" [label="no - dead end"];
    "Trace to original trigger" -> "BETTER: Also add defense-in-depth";
}
```

**Use when:**
- Error happens deep in execution (not at entry point)
- Stack trace shows long call chain
- Unclear where invalid data originated
- Need to find which code triggers the problem

## The Tracing Process

### 1. Observe the Symptom
```
SCRIPT ERROR: attempt to index a nil value (local 'player')
```

### 2. Find Immediate Cause
**What code directly causes this?**
```lua
player.addMoney(price)
```

### 3. Ask: What Called This?
```text
Name:Pay(src, price)
  → called by Name:Sell(src, item)
  → called by the :SV:sell handler
  → called by a thread after Wait(5000)
```

### 4. Keep Tracing Up
**What value was passed?**
- `src` of a player who left during the wait
- `Core.GetPlayerFromId(src)` returns nil
- The player was never checked again after the wait

### 5. Find Original Trigger
**Where did the stale value come from?**
```lua
local src = source
Wait(5000)
self:Sell(src, item)
```

## Adding Stack Traces

When you can't trace manually, add instrumentation:

```lua
print("[DEBUG-pay]", src, price, GetInvokingResource(), debug.traceback())
```

**Critical:** Print right before the dangerous operation, with a tag you can search for

**Run and capture:** reproduce, then read the server console or F8 and search `[DEBUG-pay]`

**Analyze stack traces:**
- Look for your resource's file names
- Find the line number triggering the call
- Identify the pattern (same player? same parameter?)

## Key Principle

```dot
digraph principle {
    "Found immediate cause" [shape=ellipse];
    "Can trace one level up?" [shape=diamond];
    "Trace backwards" [shape=box];
    "Is this the source?" [shape=diamond];
    "Fix at source" [shape=box];
    "Add validation at each layer" [shape=box];
    "Bug impossible" [shape=doublecircle];
    "NEVER fix just the symptom" [shape=octagon, style=filled, fillcolor=red, fontcolor=white];

    "Found immediate cause" -> "Can trace one level up?";
    "Can trace one level up?" -> "Trace backwards" [label="yes"];
    "Can trace one level up?" -> "NEVER fix just the symptom" [label="no"];
    "Trace backwards" -> "Is this the source?";
    "Is this the source?" -> "Trace backwards" [label="no - keeps going"];
    "Is this the source?" -> "Fix at source" [label="yes"];
    "Fix at source" -> "Add validation at each layer";
    "Add validation at each layer" -> "Bug impossible";
}
```

**NEVER fix just where the error appears.** Trace back to find the original trigger.

## Stack Trace Tips

**Before operation:** Print before the dangerous operation, not after it fails
**Include context:** source, values, invoking resource, timestamps
**Capture stack:** `debug.traceback()` shows the call chain inside one Lua state; across events, print on both sides
**Clean up:** remove every debug print (`references/debug.md`)
