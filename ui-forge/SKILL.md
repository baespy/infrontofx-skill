---
name: ui-forge
description: Designs, builds, polishes, animates and reviews FiveM NUI screens with a look of its own for each page, plus a code scan and real screenshots of every state. Use for ทำ UI, ออกแบบหน้า, UI สวย, ขัด UI, ดูเป็น AI, แอนิเมชัน, รีวิว UI, shop, inventory, HUD, menu, or when the owner names impeccable, unslop, ui-ux-pro-max, ui-craft, transitions or polish. Load with infrontofx. Not for posters or Lua-only work.
---

# UI Forge

One skill for the whole life of a NUI screen: direction, build, polish, motion, critique. There is no fixed house look: every page is designed from what it is about. What must work in the game is in `skills/ui/foundation.md` (pack root). `references/`, `scripts/` and `templates/` are in this folder, everything else is at the pack root.

## Quick path

1. Read `skills/ui/foundation.md`, the resource's `html/` and the Lua that opens it (every `action`, every NUI callback, every field sent). New resource with no Lua yet: write that contract down first and put it in the report.
2. Pick the mode in Choose. Write one line: who looks at this screen, for how long, and the one thing they must find first. For a new page or a redesign, then write the direction (`references/direction.md`) before any CSS.
3. List the states before drawing (table in `references/screens.md`): open, loading (when data comes later), empty, selected, busy, failed, not allowed, long Thai text, closed.
4. Build or change it. Contracts stay: `action` names, `data` shape, callback names.
5. Copy `templates/scenario.example.json`, fill it with the real `open` payload and one entry per state.
6. `node ui-forge/scripts/ui-scan.mjs <html folder>`: `error=0`; each `warn` fixed or explained.
7. `node ui-forge/scripts/ui-shot.mjs <html folder> --scenario <file> --out <folder>` (Node 22+, Chrome or Edge): `error=0`, then open every `sheet*.png` for the overview, and at full size the PNGs of the main state, the densest state and 720p. Fix, run again, at most 4 rounds before showing the owner.
8. Finish with `dev-flow` verify. In-game test stays with the owner.

## Choose

| The owner says | Mode | Do | Read |
| --- | --- | --- | --- |
| ทำ UI ใหม่, ออกแบบหน้า; build, shape, craft, ui-ux-pro-max | build | brief line, direction, states, layout, then steps 4-7 | `references/direction.md`, `references/screens.md` |
| ขัด UI, UI สวยขึ้น, ดูเป็น AI, เรียบร้อยขึ้น; polish, unslop, distill, quieter, bolder, layout, typeset, colorize, clarify, harden | polish | keep the design and behaviour, run the passes in order | `references/polish.md` |
| แอนิเมชัน, เปิดปิดให้ลื่น; animate, transitions | motion | open, close, list, value and press motion | `references/motion.md` |
| รีวิว UI, ตรวจหน้า, เช็ค UI, ให้คะแนน; critique, audit, verify-ui | review | screenshots first, score, findings P0-P3, change nothing until asked | `references/review.md` |
| หน้าจอหน่วง, FPS ตกตอนเปิด UI; optimize | perf | `perf-forge` measures, then fix here | `perf-forge/SKILL.md` |

- A single command word (bolder, quieter, distill, typeset, colorize, delight, overdrive, harden, onboard, ...), or work the short file does not cover: `references/playbooks.md` names the full guide.
- A new look the owner has to choose: 3 or 4 layouts on one board, `concept-forge/SKILL.md`.
- New look and no idea yet: `node ui-forge/scripts/ui-search.mjs "<page and mood, Thai works>"` gives styles, palettes and font pairs.
- "Redesign" (เปลี่ยนใหม่หมด) starts from a new direction. Every other word means refine: the page keeps its own look, layout and features and gets a better finish.
- Changing one label or one colour: edit, scan, one screenshot (`--only <state>`), done.

## Hard rules

- **Own look per page**: colours, fonts, shapes, layout and motion follow the page's vibe. Never carry over the template's or the last page's look by habit. An owner's reference wins; an existing page keeps its look unless a redesign is asked for.
- **One lead** per screen: one main action, one mark colour. If everything shouts, nothing leads.
- **Hierarchy before decoration**: size, weight and space first, colour last. Remove an element before styling it.
- **Craft floor**: the eight bans and numbers of `references/craft-floor.md`; `ui-shot` measures them in the same run (`one-action`, `clutter`, `selected-item`, ...).
- **Every state is designed**, not only the full happy one. A disabled button says why (`เงินสดไม่พอ`), an empty list says what to do next.
- **Numbers never jump**: `font-variant-numeric: tabular-nums` on money, timers, counts.
- **Thai text**: line height 1.35 or more on every line that can hold Thai (tone marks collide below that), 11+ for information, no letter-spacing on Thai, test the longest real name.
- **Contrast**: information text uses `--text` or `--text2`. `--text3` is for placeholders, disabled parts and decoration only; it fails on a bright sky.
- **Never delay a close**: hide first, then post `close`. Closing is faster and quieter than opening.
- **No rebuild on click**: selecting or updating toggles classes and text on existing nodes; replacing the list replays entrance motion and loses scroll.
- **Real data only**: labels, prices and stock come from Lua. No filler copy, no invented numbers, no emoji as icons, no remote font, image or script.
- **Player errors** go through the server notify on the Lua side, not a toast inside the page.
- **Proof**: never call a screen finished from code alone. The sheet has to be opened and looked at.

## Done when

- [ ] `UI_SCAN error=0`, warnings fixed or explained
- [ ] `UI_SHOT error=0`; every sheet and the key full-size PNGs looked at: bright, dark, 720p (main and densest state), 1440p, 4K, ultrawide
- [ ] New look: the direction lines are in the report and would not fit another page
- [ ] Hover, press, busy, failed, empty, long text and closed all in the scenario
- [ ] NUI contract unchanged, or each change reported
- [ ] Report in Thai lists what was seen in the browser and what still needs ต้องลองในเกม

## References

| Need | Open |
| --- | --- |
| Vibe, colours, fonts, shapes, layout for this page | `references/direction.md` |
| Full guides of impeccable, unslop, ui-craft, ui-ux-pro-max by word | `references/playbooks.md` |
| Layout and required states per screen type | `references/screens.md` |
| Eight bans, measured numbers, match a picture or an old page, second reviewer | `references/craft-floor.md` |
| Polish passes, signs of generic AI design, Thai copy | `references/polish.md` |
| Durations, easing, enter and exit code | `references/motion.md` |
| Scoring, severity, report shape | `references/review.md` |
| Scenario fields and every check of both tools | `references/tools.md` |
| Scaling, token roles, CEF limits; NUI, focus, DUI | `skills/ui/foundation.md`; `NUI_DUI.md` |
