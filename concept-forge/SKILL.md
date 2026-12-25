---
name: concept-forge
description: Makes one numbered board of 3 to 4 really different designs to pick from, before anything is built. Use for ขอแบบให้เลือก, เอาหลายแบบ, ออกแบบให้ดูก่อน, คอนเซ็ปต์, บอร์ดเลือกแบบ, concept, options, mood; for a map, building, room, prop, weapon skin, car livery or UI that does not exist yet, or when a picture comes back plain, odd or AI-looking. Not for icons or final renders of finished models.
---

# Concept Forge

The owner answers in seconds with a number. So one picture with numbered designs goes out first, and nothing is polished before the pick. Works without an image model: Claude makes the pictures with Blender or HTML, and the kit lays out the board.

## Quick path

```bash
node scripts/pipeline.mjs setup
node concept-forge/kit/board.mjs <folder>/spec.json
node concept-forge/kit/check.mjs <folder>/spec.json "1 yes, 2 no, 3 no, 4 no, 5 no, 6 yes, 7 yes, 8 yes" "<what you saw>"
```

1. Make a board folder in the cache (`work/boards/<name>`). Look at two pictures at most: the reference the owner named, or the closest one.
2. Think of ten one-line ideas, keep the four that differ most as black silhouettes. A reference was named: four structures of that one family, no inventing.
3. Pick the picture route in Choose and make one picture per design, same camera and same light for all.
4. Write `spec.json` from an example in `kit/`, run `board.mjs`, open `board-small.jpg` once, answer the eight questions with `check.mjs`.
5. Send `board.jpg` with the printed line in Thai: number, name, one line each, your pick. Then stop and wait.

Before the board is sent there is no measured plan, no long search, no second round. One bad design: `"out": true` on it and lay out again (three are enough). All bad: make them again once.

## Choose

| Thing | How the pictures are made |
| --- | --- |
| UI page, HUD, zone sign | HTML at true size over real game frames: `"kind": "ui"`, `kit/example-ui.json`, one HTML fragment per design. A bright and a night frame |
| Weapon, prop, car livery | render 3 or 4 variants in Blender with the forge of that thing (`weapon-forge`, `prop-forge`, `sculpt-forge`, `car-forge`); give each design `hero` (main picture) and `views` (up to six `{src, label}`) |
| Map, building, room | quick blockout in Blender with real colours, a person for scale and two cameras (eye level, from above); `hero` = eye level |
| The owner has an image model and says so | `kit/prompts.mjs <spec>` writes one tested prompt per picture into `prompts/`; save the results under the names it prints. Details: `references/prompting.md`, `references/templates.md` |

## The spec

| Field | What goes in |
| --- | --- |
| `kind` | `ui`, `prop`, `map`, `site` (a real block), `room`, `thing` (skin, worn piece, livery) |
| `title`, `note`, `say`, `pick` | board heading, small line, the message sent with it, the number you recommend |
| `designs[]` | `name` (1 or 2 words), `line` (what the player gets, about 40 letters), then `hero` + `views`, or `html`, or `form` for an image model |
| `shots[]` | UI only: up to four `{frame, label, class}`; the class shows another state |
| `ground`, `colours`, `shape` | places only; they must differ inside the board |
| `same`, `scale`, `matter`, `words`, `second`, `does` | image model only; the examples in `kit/` show each |

`BOARDS_NEIGHBOURS` = a folder with one small picture per place the server already has and a `list.json`: a new place that looks like an old one is refused.

## Designs that really differ

- Four colours or materials on one form are **one** idea. Each design has its own big form, and its use shows without the caption.
- Describe shape and joint, not praise: outline, thickness, how it stands, what is at hand height. Words such as premium or futuristic say nothing.
- Weapons and skins: each design changes silhouette, construction **and** art together. Weapon lanes and the owner's verdicts: `weapon-forge/references/shop-style-lanes.md`.
- A place is judged from the player's eye, not from the air: something near, something overhead, relief in the floor.
- A UI design differs in layout and in where the eye goes first. A plain dark panel with rows is not a design. When the page exists, design 1 is the page as it is.

| Accepted at once | Sent back |
| --- | --- |
| four giant, very different forms in daylight | worn and rusty: reads as old |
| one named theme, four constructions, brand new | cute single animals: read as toys |
| flat sign at true size over real frames | soft, smooth bars and metal that look AI-made |
| a believable machine of the named family | one everyday thing dressed as another |

A board that comes back: add the owner's words to this table and a question to `kit/questions.md`.

## Hard rules

- Only what the game can hold: solid parts of 5 cm or more, dark neutral glass, light strips built into edges. No mirror floors, holograms, fog beams or lace, and no beauty that is only the light (`references/gta-look.md`).
- Weapons are exempt from the 5 cm rule; their floor is `weapon-forge`.
- Real item pictures, names and amounts on UI boards. No real trademarks and no other shop's art.
- The numbers on the board are the numbers in the message. When a design drops out, correct both.
- Say on the board that it is a sketch, not a game capture.

## After the pick

Keep the board. Work out only the picked design: missing views one change at a time, then `references/build-sheet.md` with the picture open (sizes, materials, triangles, lights, what the engine changes), then the forge that builds it. Say before the build which part cannot be built and what replaces it. At each review put render and picture side by side with the same camera.

## Done when

- [ ] 3 or 4 designs, different as black silhouettes, same camera and light
- [ ] `board-small.jpg` opened, `check.mjs` answered, faults fixed or named
- [ ] Board sent with one line per number and a recommendation, then waited
- [ ] After the pick: build sheet filled before the build starts

## References

| Need | Open |
| --- | --- |
| Every spec field, how designs differ, UI boards at true size | `references/spec.md` |
| Engine limits, real sizes, light, colours that work in GTA V | `references/gta-look.md` |
| Prompting an image model, with sources | `references/prompting.md` |
| Form, size and usual faults per kind of job | `references/templates.md` |
| Grading views before a build depends on them | `references/grading.md` |
| From picture to build | `references/build-sheet.md` |
