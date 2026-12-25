# The board spec in full

Every field of `spec.json`, how designs are made to differ, and UI boards. Short version: `concept-forge/SKILL.md`. Fields marked for an image model are ignored when `hero` and `views` already hold rendered pictures.

## 1. The spec

`prompts.mjs` adds the tested sentences (opening, references, light, look, camera, what must stay, when to paint again). You write what is new:

| Field | What goes in |
|---|---|
| `kind` | `prop` objects on a real spot, `map` a floating map, `site` a building on a real block, `room` an interior, `thing` a skin, worn piece or livery, `ui` |
| `place` | the in-game screenshot that is edited: required for `prop`, `site` and `thing` |
| `what` | the order in one line, as a camera sees it |
| `designs` | `name` in English, 1 or 2 words; `line` for the reader, about 40 letters, what the player gets; `form` in English, 30 to 70 words (section 2) |
| `same` | what all designs share: which objects, what lies or hangs on them, what each is for |
| `scale` | the size against a person: "the worktop at the person's hip, 2 m wide", "sixty people side by side would just span the floor". Bare metres are ignored by image models |
| `ground`, `colours`, `shape` | places only, on each design, a few words each: main ground, leading colour, main shape. They must differ inside the board; `prompts.mjs` refuses a board of look-alikes |
| `matter` | three or four materials, each with colour and finish |
| `words` | lettering on the thing; several objects with different jobs need it |
| `parts` | objects that get a close view, named by their word |
| `second` | one more picture from the first: `eye`, `use`, `close`, `dusk`, `""` for none. `does`: what the person in it does |
| `refs` | at most two or three of your own: `{file, take}`, take = the only thing copied from it. A design can have its own |
| `pick`, `say` | the number you recommend, and the message sent with the board |
| `look`, `lang` | replace the style sentence; `"lang": "en"` for English labels on the board (default Thai) |
| `overview`, `sees`, `close` | a design that exists only from the air: `overview` its picture, `sees` what stands near and overhead at eye level, `close` one sentence for a close-up |
| `hero`, `views` | pictures you already have (renders of a measured plan): `hero` a path, `views` up to six `{src, label}`; then `board.mjs` alone |

**Places** (`map`, `site`): a place is judged by what the player standing in it sees. The kit makes that picture the big one and the view from the air small. Write `does` where people fight, wait or arrive, and give each `form` something near, something that reaches over the floor and relief in it.

**Do not repeat yourself:** point `BOARDS_NEIGHBOURS` at a folder with one 640x360 picture per place you already have and a `list.json` (`[{"id": "A", "place": "arena", "state": "live", "file": "arena.jpg", "ground": "...", "colours": "...", "shape": "..."}]`). A new place gets another ground, another leading colour or another main shape, best all three; `board-beside.jpg` then shows old and new together.

## 2. Designs that really differ

- A reference was named (server, game, picture)? Four structures of that one family in your colours, no inventing.
- Otherwise think of ten one-line ideas and keep the four that differ most as black silhouettes. Four colours or materials of one form are one idea. One big form each, and the function shows without the caption.
- `form` = outline, thickness, how it stands on the ground, what is at hand height, what is behind or above. Shape and joint, not praise ("premium", "futuristic").
- A map takes its form from nature, sky or cloth and embraces half the rim; a fighting map is one wide open floor with two facing sides. A prop takes it from the real machine or furniture it is, at real size, standing on the ground.

| Accepted at once | Sent back, and why |
|---|---|
| floating arenas: four very different giant forms in daylight | worn weapons: read as old. Detail is joints, fine lines and finish, never wear; a low tier is plain, not worn |
| one named theme, four structures, brand new | cats and single cute objects looked like toys |
| flat zone sign at true size on real frames | a garage made of a tyre form: looked like another everyday thing |
| a believable machine of the named family | UI bars too soft and smooth, or metal that looks AI-made |

Say what is there; the model draws forbidden words too. Not "no rust": "newly installed, clean paint". Not concrete, stone, asphalt or grey for main surfaces: "smooth satin shell, pearl white", "large pale floor slabs with fine joints". Not neon: "a 4 cm warm light strip under the edge". Not cute, toy, miniature: the real size and material. `prompts.mjs` refuses such words (`--as-is` if they were ordered). More per kind of job: `references/templates.md`.

Only what GTA V can hold: solid parts of 5 cm and more, both sides designed, dark neutral glass in frames, planting in beds, light strips built into edges. Not: mirror floors, crystal, holograms, fog beams, lace, hair-thin cables, a beauty that is only the light.

## 3. UI boards: HTML at true size on real frames

One file per design (`1.html` ...), a fragment with its own `<style>`, on a 1904 x 1042 screen; then `board.mjs`, no image model needed. `concept-forge/kit/ui.css` gives the base (plate, text and accent colours, `.key`); override its variables with `"css"` in the spec. `shots` = up to 4 screenshots `{frame, label, class}` next to the spec; the first is the big picture, the `class` shows another state (lost instead of gained). Use one bright and one night frame.

- Look at the game's existing HUD first; new parts should belong to it.
- Real content: real item pictures, names and amounts.
- It must be clear what it says and what each button does without hovering. The designs differ in layout and in where the eye goes first, not in colour. If the page exists already, draw it as design 1 for comparison.
- A plain dark panel with rows is not a design.
