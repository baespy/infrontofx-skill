# UI foundation

What every NUI page needs to work in the game, whatever it looks like. There is no fixed house look: colours, fonts, shapes, layout and motion are designed per page with `ui-forge/references/direction.md`.

## Scaling

Design on a 1920x1080 artboard and write every size as `calc(N * var(--px))`, so 1080p, 1440p, 4K and ultrawide look the same.

```css
:root {
    --px: min(calc(100vw / 1920), calc(100vh / 1080));
}

.panel {
    width: calc(480 * var(--px));
    padding: calc(20 * var(--px)) calc(24 * var(--px));
}
```

## Tokens

Each page defines its own values under role names, so that a change of direction touches one block. Add roles the page needs, drop the ones it does not.

| Token | Role |
| --- | --- |
| `--panel`, `--surface`, `--card-bg`, `--card-bg-hover`, `--input-bg` | layers from back to front |
| `--accent`, `--accent-hover`, `--accent-active`, `--on-accent` | main action and the text on it |
| `--control`, `--control-hover` | quiet buttons |
| `--mark` | small highlight: active bar, price, badge |
| `--good`, `--warn`, `--bad` | meaning, never decoration; a page about damage or danger still uses `--bad` for it, not `--mark` |
| `--text`, `--text2`, `--text3` | information, secondary, placeholder |
| `--shadow`, `--ease` | depth and movement of this page |

## Blur in CEF

- Large `backdrop-filter` and `filter: blur()` areas are expensive. Prefer a semi-opaque panel and, for the world behind a full menu, `TriggerScreenblurFadeIn(250)` on open, `TriggerScreenblurFadeOut(250)` on close and `TriggerScreenblurFadeOut(0)` in `onResourceStop`.
- Never put `backdrop-filter: blur(...)` on a full-screen wrapper (`body`, `#app`, `.modal-backdrop`, `body::before`) over a transparent page: the game renders it as an opaque black screen.
- A small popover over an already opaque panel may use `backdrop-filter: blur(12px)`.
- Outer wrappers of corner HUDs and notifications stay `background: transparent; box-shadow: none; overflow: visible`, or card shadows are cut into dark bands.
- Closed pages are `display: none` (the `hidden` attribute), so that nothing keeps drawing.

## Reset

```css
*,
*::before,
*::after {
    margin: 0;
    padding: 0;
    box-sizing: border-box;
    border: none;
    user-select: none;
    -webkit-user-select: none;
    -webkit-user-drag: none;
}

*:focus {
    outline: none;
}

[hidden] {
    display: none !important;
}

html,
body {
    width: 100vw;
    height: 100vh;
    background: transparent !important;
    overflow: hidden;
    color: var(--text);
}

button {
    font-family: inherit;
    cursor: pointer;
}

input,
textarea {
    user-select: text;
    -webkit-user-select: text;
}
```

The browser's default blue focus ring and grey scrollbar never show. Hide them, or draw both in the page's own style. A page that is used with the keyboard needs a drawn focus state. A page that is used with the mouse only stops `Tab` from moving the focus:

```js
window.addEventListener("keydown", (event) => {
    if (event.key === "Tab") {
        event.preventDefault();
    }
}, true);
```

## Text

- Thai lines need `line-height: 1.35` or more, and no letter-spacing.
- 11 or larger for information, 9.5 or larger for short Latin labels.
- Money, timers and counts use `font-variant-numeric: tabular-nums`, one `toLocaleString` format per page.
- Fonts are local files, because players do not have them installed: `ui-forge/scripts/get-font.mjs`. List them in `files`.

## Behaviour

- Every control is a `<button type="button">` or an input.
- ESC closes an open dialog first, then the page: hide, then post `close`.
- Action buttons are disabled while `busy` and show progress copy.
- Animate `transform` and `opacity`; nothing endless while hidden.
- Notifications and errors go through `Module:Notify` on the Lua side, not a toast inside the page.
- No comments in produced HTML, CSS, JS, TS, Svelte or Vue; no file-level constants except the `Nui` bridge object; one class per app.
