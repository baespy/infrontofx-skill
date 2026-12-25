# NUI Bridge

NUI is a Chromium page per resource. It is display and input only; it never decides value.

## Manifest

```lua
ui_page "html/index.html"

files {
    "html/**",
}
```

Vite/React builds: `ui_page "web/dist/index.html"` and `files { "web/dist/**" }`, built with `base: "./"`.

## Message Contract

Lua -> UI, always `{ action, data }`:

```lua
SendNUIMessage({ action = "open", data = payload })
```

UI -> Lua, `fetch` POST to `https://<resource>/<callback>` with JSON, response `{ ok = boolean, ... }`.

Resolve `<resource>` at runtime with `GetParentResourceName()`. Never hardcode the resource folder name in JavaScript.

Name UI actions in camelCase, optionally namespaced (`"shopMenu:open"`) when one page hosts several apps.

## Ready Handshake

Keep the ready check simple and direct on the client controller:

```lua
local Template = {
    ServerState = {},
    PlayerState = { uiOpen = false, uiReady = false },
}

function Template:PostNUI(action, data)
    if not self.PlayerState.uiReady then
        return
    end
    SendNUIMessage({
        action = action,
        data = data,
    })
end

function Template:OnReady(cb)
    self.PlayerState.uiReady = true
    cb({ ok = true, open = self.PlayerState.uiOpen, data = self.PlayerState.uiData })
end

RegisterNUICallback("uiReady", function(_, cb)
    Template:OnReady(cb)
end)
```

Every `uiReady` gets the present state, not only the first: after a renderer crash the page starts empty while Lua still holds the focus. The page draws `data` when `open` is true.

NUI callbacks, events and threads only call methods; the logic lives in the module.

UI side announces readiness on load:

```js
async ready() {
    try {
        await Nui.post("uiReady");
    } catch {
        setTimeout(() => this.ready(), 1000);
    }
}
```

## Open / Close

```lua
function Template:SetUI(open, data)
    self.PlayerState.uiOpen = open
    SetNuiFocus(open, open)
    self:PostNUI(open and "open" or "close", data)
end

function Template:OnClose(cb)
    self:SetUI(false)
    cb({ ok = true })
end

RegisterNUICallback("close", function(_, cb)
    Template:OnClose(cb)
end)
```

- Close on: ESC (UI posts `close`), player death, `onResourceStop`, distance exit.
- `SetNuiFocus(true, true)` for menus. `SetNuiFocusKeepInput(true)` only for HUD-like overlays that must keep movement; restore `false` on close.
- Never call `SetNuiFocus` every frame.

## Callbacks Forwarding To Server

```lua
function Template:OnBuy(data, cb)
    if type(data) ~= "table" or type(data.item) ~= "string" then
        cb({ ok = false })
        return
    end
    local ok, result = lib.callback.await(scriptname .. ":SV:buy", false, {
        shopId = self.PlayerState.shopId,
        item = data.item,
        amount = math.tointeger(data.amount) or 0,
    })
    cb({ ok = ok == true, result = result })
end

RegisterNUICallback("buy", function(data, cb)
    Template:OnBuy(data, cb)
end)
```

- `cb` exactly once on every branch.
- Return a stable shape such as `{ ok, data, error }`; do not make UI code infer success from unrelated fields.
- The shop id comes from Lua state, not the UI, so the UI cannot pick a different shop.
- The server re-validates everything (`skills/common/security.md`).

## Payload Hygiene

- Send only what the UI renders: raw numbers, labels from `Config` or `Core`, counts, prices for display, ids.
- Do not clutter Lua with display-formatting strings (`string.format("WORLD %02d", ...)`, `:upper():gsub("_", " ")`) when the UI can render the value directly.
- No vectors/userdata: convert `coords` to `{ x = c.x, y = c.y, z = c.z }`.
- No secrets, webhook URLs, admin flags, hidden reward data.

## XSS

Any string another player controls (names, custom labels, chat) must be rendered as text:

- Vanilla: `el.textContent = value`. Never `innerHTML` with data.
- React/Vue/Svelte: `{value}` binding. Never `dangerouslySetInnerHTML`, `v-html`, `{@html}` with data.
- Asset paths from data: allowlist characters (`/^[a-z0-9_]+$/`) before building `nui://` or `img` URLs.

Injected script in NUI can call every `RegisterNUICallback` as the victim.

## Performance

- Send on change, not per frame. Batch rapid updates (one message per 100-500 ms max).
- Keep the page idle when hidden: stop timers/animations, `hidden` attribute instead of opacity-only hiding.
- All JS/CSS local; no CDN `<link>` or `<script>` tags in `index.html`.
- Never display toasts, notifications, or error banners inside the NUI page; trigger notifications on the Lua side via a `Module:Notify` method.
- Produced UI files (`HTML`, `CSS`, `JS`, `TS`, `TSX`, `Vue`) contain zero comments.

## Cleanup

```lua
function Template:OnStop(resource)
    if resource ~= scriptname then
        return
    end
    SetNuiFocus(false, false)
    SendNUIMessage({ action = "close" })
end

AddEventHandler("onResourceStop", function(resource)
    Template:OnStop(resource)
end)
```

The UI also removes global listeners, intervals, animation frames, observers, workers, media streams, object URLs, and unresolved callback entries when its app is destroyed or reloaded.

## Strict Mode, Focus, Page Limits

Read from the FiveM source or measured outside this server; not tested here.

- Without `nui_callback_strict_mode "true"` in the manifest any page of any resource can call your NUI callbacks. Turn it on unless another resource's page has to call them. On Legacy it needs exactly the text `"true"`, a `ui_page` and, as read from the code, a lower-case resource name; a blocked call gives 404 and a console line. On Enhanced it is on by default and gives 403 with nothing in the console.
- When another resource needs the logic behind a callback, offer an export and let that resource register its own callback.
- The body must be JSON in a `POST`. Form data or plain text never reaches Lua and gets no answer; an empty body or another method gives `data == nil`.
- Register each name once. A second `RegisterNUICallback` with the same name runs too, so `cb` is called twice.
- `cb` takes exactly one argument: `cb(a, b)` sends no answer, just like `cb()`.
- Give the page's `post` helper a time limit (`AbortController`): the bridge has none, and a forgotten `cb` leaves the button busy for ever.
- `SetNuiFocus(true, false)` is for a text prompt without a mouse. `SetNuiFocus(false, true)` shows a cursor that cannot click.
- Focus is one vote per resource. `SetNuiFocus(false, false)` takes back only your own, so a stuck mouse is the fault of the resource that never released it.
- `SetNuiFocusKeepInput(true)` is remembered for your resource and, while it holds the focus, applies to every focused page. Set it to `false` on close, or the next open leaks keys into the game.
- `IsNuiFocused()` is true for the focus of any resource and during the loading screen. Use `self.PlayerState.uiOpen`.
- `SetNuiZindex` does not last: every `SetNuiFocus(true, ...)` of any resource renumbers all pages and puts the caller on top.
- A page stays invisible until its `load` event, while its scripts already run: no slow or remote file in `index.html`.
- `window.open` and `target="_blank"` are blocked. A link opens with `window.invokeNative("openUrl", "https://...")`, which asks the player.
- `localStorage` is kept per server and resource name and survives restarts. A renamed resource or a new licence key starts empty.
- Allow only `https:` and `nui:` in an address that comes from data: a `javascript:` link runs on click. Picture addresses from players need a host list and an `onerror` picture.
- Cut names and texts from players to a maximum length before showing them: one huge value can freeze the HUD.
- Injected script in one page reaches further than its own callbacks: also those of every resource without strict mode, and `window.invokeNative`, which can close the game.
- Reading a failed `fetch`: an instant 404 means a wrong callback name or strict mode; one that never ends means a body that is not JSON, an error in the handler, or a wrong number of arguments to `cb`. Errors of the page also show in F8 as `script:<resource>:nui`.
