# Craft floor

What a finished screen never contains (bans) and what it measurably has (R and D numbers). `ui-shot.mjs` measures the numbers on every state in the same run as the pictures. FiveM and Thai rules included.

## Order of work

1. **Job sentence** in your notes, not on the screen: "When <situation>, <who> wants <what> so that <result>". The largest element and the one filled button answer it. What does not serve it goes down a step or out.
2. **References first**: the owner's frame, or 3 to 5 shipped screens of the same kind. A layout invented from nothing is sent back far more often.
3. **Surface type** (table), then the direction (`references/direction.md`).
4. Build, `ui-scan`, `ui-shot`, fix, open the pictures.
5. New look or redesign: 3 or 4 designs that differ in layout, side by side over a real game frame (`concept-forge/SKILL.md`, UI boards). A fix shows before and after.

| Surface | Shape |
| --- | --- |
| Overlay: result, kill feed, banner, zone sign | no box; 75 % or more of the frame open, big type or numbers in one corner or the lower third |
| Dense panel: inventory, shop, craft, settings | 4 px rhythm, fixed row height, quiet surfaces, hairline dividers; item art and numbers are the brightest things |
| Announcement | the logo is part of a composed picture, not a flat slide |

## Eight bans

1. One-sided accent bar on cards, banners or rows. Use a surface step, a full hairline or an emblem.
2. ALL-CAPS label above a heading.
3. A row of 3 to 5 equal boxes of label plus number. One number leads, the rest is a quiet strip with `tabular-nums`.
4. CSS shapes, letters or emoji in place of icons and item art.
5. Gradient wash or neon glow on the frame itself. Spend the accent once.
6. More than a quarter of a container empty. Hug the content or remove the box.
7. A gradient behind a preview. The page lies over the game, so show it over a real frame.
8. Flat unwrapped texture as a product picture. Show the thing assembled or worn.

An owner's reference can lift a ban for that page; write it in the report.

Why a page looks generated even when the code is clean: a developer wireframe in costume (boxes with 1 px borders, accent strips, `A · B` strings around large dark emptiness), CSS geometry in place of real art, and soft low-resolution pictures stretched over it.

## Numbers

| Rule | `ui-shot` name | Limit |
| --- | --- | --- |
| R1 one filled action per dialog, form or row | `one-action` | 1; destructive action is quiet red text |
| R2 hit area | `hit-area`, `small-target` | 32x32; a compact icon 24x24 with an 8 px gap |
| R3 contrast | `low-contrast`, `soft-contrast` | body 4.5:1, text of 24 px or more 3:1, on a bright and a dark scene |
| R4 pure black, pure white | `pure-black` | near-black steps; pure white only on the brightest element |
| R5 font families | `font-families` | 2, one per role |
| R6 lists and tables | `table-numbers` | numbers right-aligned and tabular, one line per cell |
| R7 spacing | by eye | multiples of 4; inside a group at least 8 less than between groups |
| R8 loading and errors | by eye, in the state pictures | skeleton shaped like the content; error beside the field, value kept |
| R9 selected item | `selected-item` | two cues or more; at most two hues in a nav |
| D1 loud filled actions in view | `clutter` | 1 |
| D2 tabs in one row | `clutter` | 7, settings 9; the rest behind one more step |
| D3 chips and badges | `clutter` | 6 |
| D4 panel in a card in a box | `clutter` | 0 |
| D5 font sizes | `clutter` | 6 |
| D6 muted sub-lines | `clutter` | 12 |

The D limits come from 18 menu, shop and settings screens of three commercial games. Over the limit means look again, not proof; a clean run means nothing was found, not that the page is good. `report.json` -> `metrics` holds the counts of every state, so a before and after can be compared.

Fix clutter in this order: job sentence, one filled action, delete (helper lines, a count above its own list, a tag repeated on every row), tabs, then type scale and spacing. In one trial that alone took a page from 11 tabs, 16 chips, 10 font sizes and 236 words to 6, 5, 5 and 160.

## Match a picture or an old page

- **From a picture**: choose the font first (two or three candidates enlarged beside the reference), set the same size as the reference, then `python -I ui-forge/scripts/measure/ref-diff.py ref.png out.png --box x,y,w,h --png diff.png`. It names the worst cells and both colours. It shows where to look; it is no pass mark.
- **From an old page** (port, rewrite that must look the same): `node ui-forge/scripts/measure/dom-diff.mjs old.html new.html 1920x1080` lists every style and box that differs.
- **Names, labels, language, contrast of a web page**: `node ui-forge/scripts/measure/axe-check.mjs page.html`.

The two `.mjs` tools need `node scripts/pipeline.mjs setup` once.

## Before the owner sees it

Answer yes, no or skip for each, and send the answers with the pictures.

1. The reference or 3 to 5 shipped screens stand beside the options.
2. New look: 3 or 4 layouts that differ, finished, side by side. A fix: before and after.
3. Real logo, real item pictures, real names and amounts.
4. The page lies over a real game frame, one bright and one at night.
5. Nothing pasted on: no strips, eyebrows, rows of equal boxes, glows, large empty containers, or colours left from an old theme.
6. Motion (skip for stills): small controls 150 to 200 ms, panels 250 to 400 ms, enter decelerates, leave is shorter, press scales to 0.97, no bounce, nothing loops while idle, input is never blocked.
7. The product's colours on a dashboard layout do not make it belong. The layout itself has to.
8. Empty state, console errors and failed requests were looked at. A build that passes, a test count or a log line is no evidence that a page looks right.
9. The owner's verdict is written down in their own words.

A web page outside the game is also shown at 390 x 844.

## Second pair of eyes

Your own habits are invisible in your own screenshot. For a new look, give the PNGs to one fresh sub-agent that has not seen the work: "Open every PNG. Grade as a strict art director against these eight bans, the numbers above and the reference. Answer PASS or FAIL and name the exact element for each fault." Fix every fault before the owner sees it. Write the owner's verdict in their own words: it is the next round's rule.
