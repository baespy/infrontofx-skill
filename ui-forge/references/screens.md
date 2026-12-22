# Screens

Layout recipes for the screens a FiveM server really has. The structure is a checklist, not a layout to copy; the page's direction decides where things sit. All numbers are on the 1920x1080 artboard and go through `calc(N * var(--px))`.

## Where the eye is

| Kind | The player is | So |
| --- | --- | --- |
| HUD | driving or fighting, glances for 200 ms | corner, 3-5 values, no panel over the middle third, readable without reading labels |
| Prompt | walking up to something | one line, the key first, what happens second |
| Menu | standing still, choosing | centre or side panel, one decision per screen, game stays visible around it |
| Workspace (inventory, garage, admin) | staying for minutes | wide layout, dense, everything reachable without scrolling the page itself |
| Result (win, reward, death) | waiting | one large fact, one action, leaves by itself or on a key |

## Recipes

| Screen | Structure | Must have | Common failure |
| --- | --- | --- | --- |
| Shop | categories, item list or grid, cart with total | price, stock, owned money, amount control, total that updates, reason when it cannot be bought | total hidden below the fold; button active with no money |
| Inventory | player grid, target grid, weight bar | slot size 64+, count bottom right, weight before and after a move, drag plus a click path | hover card covers the neighbouring slot; grid rebuilt on every change |
| HUD | grouped values in one corner | value and icon readable on sky and at night, low state that changes shape or position as well as colour, hides with the pause menu | opaque card, constant pulse, one message per value |
| Menu or list | title, rows, one action | selected row clear without colour alone, arrow keys if the old menu had them, long list scrolls inside | 12 equal rows with no grouping |
| Confirm dialog | question, facts, cancel, confirm | names the thing and the amount, the verb is on the button, ESC cancels | "Are you sure?" with OK |
| Crafting | recipe list, materials, result, time | have / need per material, missing ones first, progress with cancel | materials checked only after clicking |
| Garage | vehicle list, preview stats | plate, state (in, out, impounded), fuel and damage, action per state | same button for every state |
| Leaderboard | rank, name, value | own row always visible, tabular numbers, top 3 distinct by size | centred columns of numbers |
| Phone or tablet app | one task per page | back path, page position kept | desktop layout squeezed in |
| Admin panel | table, filter, detail | search first, destructive actions apart and confirmed, target name repeated | everything is a red button |
| Timer or event HUD | time, objective, score | time largest, last 10 seconds distinct once per second | full-width banner over the fight |

## States

Give every state a row in the scenario file.

| State | Show |
| --- | --- |
| Loading, only when data arrives after opening | nothing for the first 200 ms, then a placeholder in the shape of the content, kept 500 ms once shown |
| Empty, first time | what this place is for and what to do next |
| Empty, filtered | the filter that caused it and one click to clear it |
| Selected | background step plus one more cue (bar, check, weight) |
| Busy | button disabled with progress copy, rest of the page readable, a second click impossible |
| Failed | back to the state before the click, input kept; the message comes from the Lua notify |
| Succeeded | the new balance, stock or slot changes in place, the button returns, the cart empties; no dialog. A one-time purchase or check-in shows its result and the next step (bed 4, 60 seconds) instead. The message comes from the Lua notify |
| Not enough money, level or space | action disabled, the missing amount in its place |
| Out of stock or locked | item stays visible, dimmed, with the reason |
| Partial | what succeeded and what did not |
| Long text | wraps to two lines or cuts with an ellipsis and a full version on hover |
| Closed | `display: none` on the root, no timer, no listener work |

## Layout rules

- Spacing on a 4 grid: 4, 8, 12, 16, 24, 32. Space inside a group is smaller than space between groups, always.
- Nested radius = outer radius - padding, never below 4.
- Three text roles are enough: title, body, meta. More than about 6 different sizes on one screen means the hierarchy is guessing.
- At most 4 actions of equal weight at once; group the rest. Tabs and categories may go to about 7, then a side list.
- A list with a hidden scrollbar shows that it scrolls: the last row is cut by the edge or fades out with `mask-image`.
- A grid keeps its row height when it is full (`grid-auto-rows`, `align-content: start`) and scrolls; test it with 50 or more items.
- Item art is the server's own: use the image path the inventory already uses (`https://cfx-nui-<resource>/...`; the harness draws a grey square for it), `object-fit: contain` in a square box, and the first letter of the name when the file is missing. Look at dark items on the dark card.
- Numbers align right, names left. Icons share one stroke width and one optical size.
- Squint at the screenshot: the first thing still visible must be the thing named in the brief line.
- Swap test: put another server's name on it. If nothing feels wrong, the screen says nothing about this feature; use its real content (item art, map, vehicle) instead of decoration.
