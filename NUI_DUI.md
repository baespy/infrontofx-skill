# NUI and DUI for 1nfx_* resources

Read this before creating or changing a page inside FiveM. The rules in `SKILL.md` (OOP, no comments, no file-level constants) apply to JavaScript too. How a screen should look, move and be checked: `ui-forge/SKILL.md`.

## Which one

- NUI: menus, windows and HUDs the player uses or reads on the screen.
- DUI: a web page drawn as a texture on a model or surface in the world (screen, sign, camera). No mouse.
- Only a short message or a prompt: use the existing `1nfx_textui` / `1nfx_notify`, no new NUI.

## Structure

```
fxmanifest.lua   ui_page "web/dist/index.html", files only what the page really loads
core/cl_nui.lua  every NUI method of the module
web/             source (Vite)
web/dist/        the build that is sent to players
```

- Plain HTML/CSS/JS is fine for a small page; React + Vite for several pages or complex state. Ship only `dist` in `files`, never the source or `node_modules`.
- Images, fonts and sounds are local, never from a CDN.

## Lua and NUI

- Lua sends `SendNUIMessage({ action = "open", data = payload })`, only when a value changed.
- JS answers with `fetch("https://" + GetParentResourceName() + "/<name>", { method: "POST", body: JSON.stringify(data) })` through one helper.
- `RegisterNUICallback("<name>", function(data, cb) ... cb({}) end)` calls `cb` on every path, errors included, or the request hangs.
- Action and callback names are contracts with other resources: never rename them.
- Data from NUI is client data: anything touching items, money or position goes to the server and is checked there.

## Focus and closing

- Open `SetNuiFocus(true, true)`, close `SetNuiFocus(false, false)`. Every way out (ESC, close button, death, being dragged, routing bucket change) goes through one close method.
- `AddEventHandler("onResourceStop", ...)` releases the focus and tells the page to close, or the mouse stays stuck after a restart.
- `SetNuiFocusKeepInput(true)` when the player must walk with the UI open; disable the conflicting controls in a loop only while it is open.
- ESC: JS catches it and calls the close callback, or Lua checks `IsControlJustReleased` only while open.

## Browser version

CEF in the game is older than a desktop browser: current FiveM ships Chromium 144, older clients 103. New CSS or JS features need a test in the game, not only in a browser. `ui-forge/scripts/ui-scan.mjs` lists features newer than 103.

## Performance

- Animate only `transform` and `opacity`; no large `backdrop-filter` or `filter: blur`, no `box-shadow` that changes per frame.
- Closed means `display: none`, not `opacity: 0`.
- A HUD that updates often (speed, health) sends one combined message per round and changes the text or style of existing nodes, never rebuilds them.
- Long lists (inventory, shop) render only what is visible.
- Images are webp or svg at the size shown; unused images leave `files`.
- Remove listeners and `setInterval` when the page closes.

## DUI

- Order: `CreateDui(url, width, height)` → `GetDuiHandle` → `CreateRuntimeTxd` → `CreateRuntimeTextureFromDuiHandle` → `AddReplaceTexture(txdOrig, textureOrig, txdNew, textureNew)`; messages with `SendDuiMessage(duiObject, json)`.
- Use the lowest readable resolution (512x256 for a sign). Every DUI is one browser page.
- Create it when a player comes near (`lib.points`); `DestroyDui` + `RemoveReplaceTexture` when they leave or in `onResourceStop`.
- Same content on many screens shares one DUI.
- A DUI page cannot be the `ui_page`: list it in `files` and use `nui://<resource>/web/dist/<file>.html`.

## Before handing over

1. Open and close 10 times: the mouse is free, no thread or listener piles up.
2. Restart the resource with the UI open: everything returns to normal.
3. Every `RegisterNUICallback` calls `cb` on every path.
4. No comments in Lua, JS, CSS or HTML.
5. `resmon` with the UI open and idle is no higher than closed.

## Loading Screen

Read from the FiveM source or measured outside this server; not tested here.

- Loading screen: with `loadscreen_manual_shutdown` in the manifest call `ShutdownLoadingScreenNui()`. `ShutdownLoadingScreen()` no longer closes the page, and the page keeps the keyboard and mouse until then. Without the key it goes away once the session has loaded.
- `loadscreen_manual_shutdown` and `loadscreen_cursor` count as on when they are present, even with `"no"`: delete the line.
- Only one started resource has a `loadscreen`; with two it is open which one shows.
