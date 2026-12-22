# Motion

Motion answers one of three questions: where did this come from, did my click work, what just changed. Anything else is removed.

## Values

Calm defaults. The direction may change the character (snap for a terminal, bounce for a toy shop, one slow moment for a casino); the limits in Rules stay.

| Moment | Duration | Change | Easing |
| --- | --- | --- | --- |
| Panel opens | 220 ms | opacity, `translateY(12)`, `scale(.96)` to rest | `--ease` |
| Panel closes | 140 ms | opacity, `translateY(6)`, `scale(.985)` | `ease-in` |
| Dropdown, popover | 160 ms in, 100 ms out | opacity, `scale(.97)` from the corner it hangs on | `--ease` |
| Tooltip | 120 ms in after a 300 ms rest, 80 ms out | opacity, 4 | `ease-out` |
| Tab or page change | 180 ms | new content opacity plus 8 in the direction of travel; old content leaves at once | `--ease` |
| Rows on first open | 220 ms, 35 ms apart, 8 rows at most | opacity, 6 | `--ease` |
| Hover | 160 ms | background step; movement 1.5 at most | `--ease` |
| Press | 80 ms down, 160 ms back | `scale(.97)`, icon buttons `.95` | `ease-out` |
| Value changed | 300 ms once | colour flash on the number | `ease-out` |
| Error shake | 240 ms, once | `translateX` 4, -3, 2, 0 | linear |
| Progress | length of the work | `transform: scaleX()` with `transform-origin: left` | linear |
| Reward or win | up to 600 ms, once | scale and opacity | `--ease` |

## Rules

- Animate `transform` and `opacity`. Width, height, top, left and shadow repaint every frame while the game renders. A small line drawn once with `stroke-dashoffset` (a tick, a signature) is fine.
- Total entrance under 500 ms including stagger. A player who opens the shop twenty times a night waits every time.
- Exits are shorter and smaller than entrances. Input to the game returns at once: post `close` right away, let the panel fade by itself.
- No entrance motion while typing in a search box, filtering, sorting or receiving updates.
- Hover must not move the target away from the pointer.
- A state change wins over an unfinished animation: use transitions for things that can reverse, keyframes for things that play once.
- No endless animation except a visible, small loading mark, and it stops when hidden.
- Moving more than about 50 nodes at once drops frames in CEF: animate the container.
- Shared movement between two positions (item to cart, card to detail): measure both boxes, set the inverse `transform`, then transition to none.

## Exit without a delay

`hidden` stops the exit from being seen, so the class goes first and `hidden` follows.

```css
.panel {
    transition: opacity 140ms ease-in, transform 140ms ease-in;
}

.panel.leaving {
    opacity: 0;
    transform: translate(-50%, -50%) translateY(calc(6 * var(--px))) scale(0.985);
    pointer-events: none;
}
```

```js
leave() {
    if (this.root.hidden || this.root.classList.contains("leaving")) {
        return;
    }
    this.root.classList.add("leaving");
    this.leaveTimer = setTimeout(() => this.hide(), 150);
}

async close() {
    this.leave();
    await Nui.post("close").catch(() => null);
}

open(data) {
    clearTimeout(this.leaveTimer);
    this.root.classList.remove("leaving");
    this.root.hidden = false;
}
```

The `close` message from Lua calls `leave()` too, or it cuts the motion off. `open` cancels a running exit, otherwise a fast close and reopen hides the new screen. An entrance written as `animation: ... both` keeps overriding `opacity` and `transform` after it ends, so the exit does nothing: use `backwards` as the fill mode.
