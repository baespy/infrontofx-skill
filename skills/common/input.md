# Keys And Controls

- A key is a command with `RegisterKeyMapping` or `lib.addKeybind`, so players can change it. A control loop is only for sticks, aiming and keys that have no command.
- Hold: register `+name` **and** `-name`, and keep a flag between them. The `-` also comes when NUI takes focus: read it as stop.
- Register each mapping once at load. It cannot be removed, and its first default key is saved on the player's side for good.
- A control loop sleeps 500 ms or longer while its feature is closed and goes to `Wait(0)` only while it is open.
- To take over a game key: `DisableControlAction(0, control, true)` every frame while active, read it with `IsDisabledControlJustPressed`. It ends by itself when the loop stops.
- `DisableAllControlActions(0)` also kills push-to-talk: call `EnableControlAction(0, 249, true)` right after it.
- `DisableRawKeyThisFrame` hides a key only from the `IsRawKey...` natives, not from the game.
- With NUI focus no mapping fires: the page closes itself from its own key listener.
- A key never grants anything: it triggers a validated `:SV:` event or `lib.callback`.

## Commands Behind Keys

Read from the FiveM source or measured outside this server; not tested here.

- Map only commands registered on the client, which then send a validated `:SV:` event. A mapping to a server command does nothing on FiveM.
- `RegisterCommand(name, fn, true)` on the client keeps the mapped key working but refuses the same command typed in F8 or sent by `ExecuteCommand` from chat.
- Built-in console commands win over yours: a handler registered under such a name is never called, without a message. Prefix the name with the resource.
