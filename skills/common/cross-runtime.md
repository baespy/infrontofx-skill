# Lua With JavaScript And C#

Calls between a Lua resource and a JS or C# one. Everything crosses as a converted copy. Facts read from the FiveM source.

## What Changes On The Way

| Sent | Arrives as |
| --- | --- |
| Lua `{}` | JS `[]`, never `{}` |
| Lua table keyed by id | JS object with string keys |
| JS object with number keys | Lua table with string keys: `t["5"]` |
| Lua integer above 2^53 | JS number, rounded |
| JS `Date.now()`, unsigned hash | Lua float |
| Lua `vector3` | JS `{ buffer, type }`, no `.x` |
| Lua `return a, b` | JS `[a, b]`; C# only `a` |
| JS `Date`, `Map`, `Set`, `Error` | empty Lua table, no error |
| JS `BigInt` | an error |

## Rules

- Steam, Discord and `BIGINT` ids travel as strings both ways, or two players can end up with one id.
- `math.tointeger(value)` on whole numbers from JS before a type check, a key or a save.
- Data keyed by id goes as a list of rows; the receiver builds the index. Coordinates as `{ x, y, z }`.
- An export called from JS or C# returns **one** table, `{ ok = false, reason = "no_money" }`: `return false, reason` is a filled array in JS and counts as true.
- JS always uses `await` on a Lua export: it is a promise only when the Lua side yields.
- An `async` JS export called from Lua suspends the caller for up to one 50 ms tick: capture `src` and check the player again, as after any yield.
- An `async` C# export that throws never answers: catch inside it.
- Expected failures are data, not errors: class, code and stack do not cross.
- A function sent to another resource stays in memory until it is dropped there. Never put one in a state bag or send one to clients.
- No vectors and no mixed keys in a state bag that JS reads: the value becomes `null`.
- In JS: `onNet(name, handler)`, because `RegisterNetEvent` ignores the handler; `const src = source` first; `try/catch` inside an async `setTick`, which otherwise stops for good after one rejection.

## JS And C# Details

- Lua `nil` arrives in JS as `null`, not `undefined`, so a default parameter does not apply. Leave optional last arguments out.
- A JS `Buffer` or typed array arrives as a Lua table with text keys, an `ArrayBuffer` as a string. Send binary data as hex or base64. Lua text that is not valid UTF-8 is damaged in JS.
- An empty Lua table is no object for JS to fill in: it arrives as an array, and named fields put on it do not come back. Let JS return a new object.
- In JS `throw` only `Error` objects. A thrown text in a timer ends the whole tick with every later timer of that resource, and in an event it skips the remaining handlers.
- A JS `setTimeout(fn, 50)` can fire after a few milliseconds on the server. Compare timestamps for cooldowns.
- In JS register exports with `exports("name", fn)`. The manifest form works only after the start event, so an early caller gets `No such export`.
- A C# export with a `Task` as its result is useless for JS, the promise is always rejected: give it a callback parameter.
- `mono_rt2` in a manifest is dead since 30 June 2026: such a C# resource starts but none of its code runs.
