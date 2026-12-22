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

Starting points for thinking, not presets to copy. Mix, turn around, or find something closer to the page.

| Page | Could borrow from | Colour and surface | Shape and type | Motion |
| --- | --- | --- | --- | --- |
| Convenience store | shelf labels, receipt, neon sign | light warm shelf, one loud price colour | rounded, friendly sans, big prices | quick, bouncy add to basket |
| Hospital, EMS | patient chart, monitor | clean off-white or deep teal, one alert colour | thin lines, calm sans, numbers in mono | steady, no bounce |
| Police, dispatch | terminal, case file | dark blue-grey or paper file | dense table, narrow type, stamps | instant, no show |
| Black market | burner phone, taped parcel | near black, dirty accent, low light | rough edges, mono or stencil heads | short cuts, slight flicker once |
| Garage, tuning | dashboard, spec sheet | dark metal, signal orange or cyan | slanted edges, wide numerals, gauges | sweep of a needle |
| Casino, gacha | cabinet, chips, velvet | rich dark, gold used little | decorative head, centred stage | slow build, one big moment |
| Fishing, farming | crate, seed bag, wood sign | earth, leaf, water tones | soft corners, hand-drawn head | gentle sway once |
| Bank | card, statement | quiet, one trustworthy hue | precise grid, serif or neat sans | restrained |
| Gang, warzone | scoreboard, spray, dog tag | team colour leads | heavy condensed, hard edges | hard slide, impact |
| Seasonal event | the festival itself | its own palette | playful head, plain body | one festive entrance |

Light panels are allowed: the game behind is dark at night and bright at noon, so test both.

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
