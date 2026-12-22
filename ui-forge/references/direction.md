# Direction

There is no fixed look. Each page gets its own colours, type, shapes, layout and motion from what it is about. Decide the direction before any CSS and keep it to these lines.

## 1. Read the page

| Question | Where the answer is |
| --- | --- |
| What happens here, and how should it feel? | the resource, its items, texts and job |
| Where does the player stand? | location, ped, prop, time of day, legal or illegal |
| What does the real version of this place look like? | signs, receipts, dashboards, packaging, uniforms, machines |
| Did the owner give a reference, colour, logo or mood? | that wins over everything below |
| Is it a new page or an existing one? | an existing page keeps its look unless the owner asks for a new one |

## 2. Write the direction

```text
Page: <what the player does here>
Vibe: <three words that would not fit another page>
From the real world: <the object or place it borrows from>
Colour: <background>, <main action>, <mark>, and why
Type: <heading font>, <body font>, and why
Shape: <corners, lines, edges, density>
Layout: <where the lead element sits and why>
Motion: <how it opens, how a click feels>
Signature: <the one detail people remember>
```

Then try it: would the same lines fit another page of this server? If yes, they are too general. Rewrite the vibe and the signature.

For a big page, or when the vibe can be read two ways, show the owner 2 directions that really differ (a line each plus one screenshot of the main state) and recommend one. Otherwise choose, build and name the direction in the report.

## 3. How a vibe becomes design

Borrow from a real object, then let that object decide colour, type, edges and movement. List at least three objects for the page, drop the first one that came to mind unless it is still the best, and pick the one whose way of working matches the task.

| Page | Objects that work in different ways |
| --- | --- |
| Convenience store | receipt, shelf labels, vending machine, delivery flyer |
| Hospital | examination form, ward whiteboard, medicine bag, queue ticket |
| Police, dispatch | radio console, evidence bag, wanted board, city map |
| Black market | burner phone, taped parcel, ledger, car boot |
| Garage | service sheet, dashboard, key cabinet, tyre wall |
| Casino, gacha | chips, slot cabinet, playing cards, prize ticket |
| Farming, fishing | seed bag, crate stencil, tide table, market scale |
| Bank | cheque, card, safe door, queue screen |
| Gang, warzone | scoreboard, dog tags, spray wall, field map |
| Seasonal event | the festival's own things, food stall, lantern, invitation |

One line per choice: "because this is a <object>, the colour is ..., the edges are ..., it opens by ...". If the reason could be written for any object, choose again.

Light panels are allowed: the game behind is dark at night and bright at noon, so test both.

Ideas from the ui-ux-pro-max database (styles, palettes, font pairs, reasoning for 194 kinds of product, with FiveM pages mapped to them, Thai words work):

```bash
node ui-forge/scripts/ui-search.mjs "ตลาดมืด" -n 2
```

`--domain style|color|type|ux|product|chart` looks in one table. It was made for websites: take a style, a palette or a rule, never the page layout. For a visual world with more ambition read `references/impeccable/new-work-world.md`.

## 4. Build it so it holds together

- **Colour**: one background family, one main action, one mark, plus good, warn and bad. Take them from the borrowed object, not from the last page. Check text at 4.5:1, large text and controls at 3:1.
- **Type**: one font with character for headings and numbers, one quiet font for Thai body text. Both must have Thai when they carry Thai.
- **Shape**: choose lines, steps of light, texture or shadow as the way to separate layers and stay with it. Corners follow the borrowed object: 0 for a terminal, large for a toy.
- **Layout**: follows the task, not a template. A receipt can run down the right, a garage can put the car in the middle and the numbers around it, a dispatch list can fill the edge of the screen.
- **Texture and art**: real item pictures, a map, a stamp, a printed edge. Local files, small, and never under text that must be read.
- **Voice**: button and title wording follow the place, in Thai, English or both. A shop says ซื้อ, a dispatch board says รับเคส.
- **One signature**: spend the effort there, keep the rest calm.

## Thai fonts

`node ui-forge/scripts/get-font.mjs <name> --weights 400,600 --out <html>/fonts` fetches the files, the licence and `<name>.css` to link in the page. All are SIL OFL and have Thai.

| Feel | Names |
| --- | --- |
| Neutral, for body text | `ibm-plex-sans-thai`, `noto-sans-thai`, `sarabun`, `anuphan` |
| Modern, geometric | `prompt`, `kanit`, `bai-jamjuree`, `k2d` |
| Technical, racing, sci-fi | `chakra-petch`, `kodchasan` |
| Friendly, round | `mitr`, `mali`, `itim`, `sriracha` |
| Serious, printed | `trirong`, `taviraj`, `noto-serif-thai`, `pridi` |
| Display, headings only | `chonburi`, `pattaya`, `charm`, `fahkwang` |

A Latin-only font is fine for numbers and English labels.

## Not a direction

- The template's neutral palette, the last page's palette, or dark cards with one red button by habit.
- Purple gradient, glass cards and glow: they say "generated" unless the page is really about that.
- Decoration in place of an idea. If the signature is a pattern in the corner, look again.
- A look that hurts the task: price, amount and main action are read first, in every direction.
