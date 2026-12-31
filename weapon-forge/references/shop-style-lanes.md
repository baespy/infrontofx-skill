# Style lanes: how the sets that sell are built

Read this before drawing any weapon set. Studied 2026-12-24 at the owner's request: the product pictures of 24 sets from one weapon shop with three stills from each video, and 20 in-game clips from another. Learn the construction, then invent: never copy a model, mascot, texture, logo or set name, and do not name the shops in a set.

Sizes and counts are read by eye from pictures and clips, so treat them as starting points.

## Pick one lane and go all the way

A set is cute or it is luxurious or it is street. Mixing lanes is what makes it look generated.

| Lane | Silhouette | Surface | Cue | Blade and guard | Particles |
| --- | --- | --- | --- | --- | --- |
| **Everyday object** (kitchen, tools, food, school) | the weapon **is** the object: fork, spanner, pencil, hot dog, lamp | plain and true to the object, 1-2 colours | the object stretched to cue length | the object itself, no fantasy guard | pieces of the object: nuts, chocolate squares, bubbles |
| **Mascot toy** | normal weapon, a chubby head at the cue tip and on the guard | matte vinyl or clay, soft edges, pastel plus one dark | head on top, quilted or wrapped shaft, paw or tail at the end | clean simple blade, head on the guard, one charm | small heads, 6-12 of them, plus one toy shape |
| **Street print** | real knife, real pistol, straight cue | dense sticker print edge to edge on black, 4-6 hot colours, one repeated icon | printed tube, one small 3D head on the end | saw back, print on the flat, bare metal edge | paint splats, the icon, words |
| **Royal metal** | recurved blade, finial, curled guard | gold lattice over **one** gem colour, plain areas between | finial, collar, plain coloured shaft, ornate butt | gold spine and edge, colour in the lattice windows, gem at the root | gems, gold dust, one crest |
| **Temple and dragon** | creature or flame finial leaning one way | scales on the shaft, gold flame ornament, jade or green | creature head, scaled shaft, claw at the butt | wide old blade, fine grid or jade grain, gold root | coloured smoke, scales, creature head |
| **Dark crystal** | jagged dark shell opening to reveal the light | near-black shell, one glowing hue, pale at the tip | crystal at **both** ends, dark shaft with a few lit windows | crystal blade held by 2-3 dark claws | crystal shards, ground crack, column of light |
| **Mono beast** | real weapon with one carved head | black and white stripes, chrome, one cool accent | faceted ends, twisted section | stripes on the flat, bright edge | white glints, claw marks |
| **Pearl glow** | slim, wings or butterfly near the guard | white, pale aqua, soft emission | white rod, small wing | pale transparent blade | starburst with rays, butterflies, water ring |
| **Clean tech** (owner approved) | machined, no fantasy | matte black, bone white, satin steel, one hot accent | wrapped white butt, black forearm, slanted colour cut | ground bevels, handle scales with screws, one slot | tags, strips, steel chips, a dial on the ground |

## What every good set does

1. **Named at a glance.** At 300 px wide a stranger can say what it is: "a fork", "a sheep", "a printed knife".
2. **Built from parts that could exist.** Tang, scales, screws, collar, wrap, ferrule. Every colour change happens at a seam between parts.
3. **Three colours, one accent.** 60 / 30 / 10. Street print is the only lane with more, and it sits on black.
4. **Quiet next to busy.** An ornate head needs a plain shaft beside it; a printed blade needs a bare edge.
5. **The knife stays a knife.** The theme lives on the guard, the grip and the flat. The edge line stays clean and long.
6. **One idea repeated** at three sizes: large at the cue head, medium on the guard, small on the butt and in the particles.
7. **Same hand on every slot**: same collar, wrap, screw and accent.

## What the owner rejected, and why

| Shown | Verdict | Lesson |
| --- | --- | --- |
| dark collage of four small weapons | "very hard to look at" | one weapon, large, bright plain floor |
| raven blade: teal to violet to pink crystal, wide feather fan, beak | "not beautiful", "looks like AI made it" | rainbow gradient, three ideas at once, no seams, nothing a workshop could build |
| baseball bat for "ไม้" | wrong weapon | "ไม้" in a weapon set is the pool cue |
| orange cat holding a mackerel (knife), cat head and fish print (cue) | "still not beautiful" | the idea read well, the craft did not: plain tubes, one light level everywhere, pale empty floor. `templates/mascot_set.example.py` shows the method, not the bar |
| moon knife: gold over blue enamel, night-sky blade, dark scene | "not beautiful at all" | better craft did not fix a guessed taste. After one rejection show numbered references and let the owner point; offer the AI-model route (`references/blender-mcp.md`, `split_ai_set.py`) for sculpted fantasy pieces |
| board of four printed knives (chili stickers, waves, circuit lines, damascus) | "do not like any of them, do it again" | all four had the same grip, guard and blade build: four prints on one form are one idea. The next board changes the silhouette and the way it is built |
| clean tech knife and cue | approved | `templates/hardware_set.example.py`: the bar for clean tech only |

Signs of a generated look, reject on sight: gradient through three or more hues, ornament without a job, feathers, crystals or wings nobody asked for, the same detail density everywhere, glow on everything, symmetrical flare around the cue head.

## Effects at shop size

- **Hold:** visible from across the street at night: strong glow at the hand, 5-10 theme pieces of 7-15 cm, and a ribbon that follows the swing for 1-2 m.
- **Hit:** burst about 1 m wide, 10-20 theme pieces of 15-35 cm, over in 0.5-0.8 s.
- **Kill:** fills 2-3 m for 1.5-2.5 s: white core, theme pieces of 25-60 cm in **large numbers** (30-70), a mark on the ground, one tall element. A few pieces fly at the camera.
- Pieces are pictures of the set's own 3D parts, lit and tumbling, not drawn icons. Everyday-object sets use nothing but the object and still look best.
- **Victim screen:** stickers of the set along the top and bottom edge, or one object in each corner; middle empty. A scene-wide haze is not a design.
- **Hit sound:** what the object is made of, on top of a short low thump.

`templates/hardware_fx.example.json` with the pictures in `templates/hardware_fx/` is the clean-tech effect set; it builds with `RESULT ok`. The owner has seen the demo clip but has not judged the effects yet.

## Build with `scripts/blender/hardware_kit.py`

`HardwareKit(work)`; millimetres, X towards the edge, Z towards the tip.

| Method | Makes |
| --- | --- |
| `material(name, colour, metallic, roughness, coat, grain, brush, decal, ramp, glow, skin)` | painted, brushed, grained or soft vinyl surface; `ramp=("Z", from, to, stops)` stays within one hue |
| `decal(name, (w, h), items)` | print from `text`, `box` and `poly` items (`over` sets the layer), plus a mirrored copy so both sides read correctly |
| `blade(outline, half, grinds, plate, ground, slots, jimping)` | flat stock cut by real grind planes; each grind is two points on the flat and two on the edge |
| `handle(...)`, `loop(...)` | tang, coloured liner, grip scales, screws; lanyard ring |
| `lathe(profile, ..., split, cuts)`, `groove(...)` | shaft parts, slanted two-colour cut, wrap grooves |
| `curved_blade(z0, z1, back, edge, half, plate, ground, shoulder)` | leaf or fish shaped blade from two curves, with a clean ground edge |
| `soft(name, balls, material, voxel, smooth, tris)` | chubby mascot form from merged balls |
| `tube(points, radius, material, taper)` | tail, horn, cord, whisker |
| `join(name)`, `game(...)`, `shop(path, items)` | one mesh; bake and export; shop picture on a bright floor. Pastel sets: `contrast=False, power=0.7` |

Layers of a handle need at least 1.1 mm between parallel faces or stand exactly on each other, or `qa_weapon.py` reports `zfight`. A small part must stand at least 1.1 mm proud of a round one, or lie well inside it. Do not bevel the cutting edge: bevel by weight, or it comes out ragged.

## Craft: what separates a shop piece from a plain model

Found by putting our renders beside the shop pictures at the same size, then watching 11 clips frame by frame.

| Shop piece | Plain model |
| --- | --- |
| raised ornament over a second material (gold over gem or lacquer) on every large face | smooth primitives |
| light lives inside the piece: dark core to near-white edge, one hue | same brightness everywhere |
| curved blade and grip, wide guard that wraps the blade | straight tube, small guard |
| dark themed scene, warm key, cold rim, slight angle that shows thickness | flat view on a pale floor |

Seen in the clips: a weapon is about a tenth of the screen, so silhouette, bright outline and 2-3 clear colours matter more than tiny detail; at night the whole texture glows. A kill is at full size within 0.3 s, its ground ring reaches about 3 m across, something stands taller than the victim, and it stays 1 s or longer.

`scripts/blender/relief_kit.py`, `ReliefKit(x0, x1, z0, z1, step)`, sculpts a flat weapon as a height field in millimetres and paints colour, metal, roughness and glow per point:

- `polygon`, `ellipse`, `stroke` return a distance field, negative inside; combine with `minimum` and `maximum`.
- `solid` adds a body, `raise_` lays ornament on top, `carve` cuts in, `paint` colours, `age` darkens hollows and brightens ridges, `mesh` builds both sides.
- Enamel in metal: solid, carve an inset 1.3 mm from the edge, paint a dark-to-bright gradient along the length, raise a rib and barbs.
- Fade body height to zero at the outline, or tips look like cut board. Use 60 or more samples in a tapered `stroke`, or its surface shows grain.
- Step 0.2 gives about half a million points: for pictures and baking only, never for the game mesh.

### Four at once, the owner picks

One guess at a time failed five times. New set or new lane: read the verdict table, look at references, draw **four really different knives** (shape, material and print all differ) under the same light, put them on one board numbered 1-4 with a two-word name, and grade them yourself first. Only the picked number gets the cue, the detail pass, then effects.

What code does best is a real hard-surface knife with flat graphic print: `templates/print_art.example.py` draws the prints as SVG pages (sticker bomb with die-cut borders, waves, circuit lines; screenshot each at 3600x900 and save a mirrored `_back.png`), and `templates/printed_knives.example.py` builds four knives from them. Prints need `contrast=False` and a coat of 0.15 or less, or they look washed out. Carved fantasy is the weakest thing to make this way.

**Silhouette first.** Before any material, the four must be told apart as black shapes: hook with a ring, long blade with a round guard, fat bar on a stick, open V. Then give each its own construction (ring tang and scales, cord wrap over ray skin with gold fittings, glaze over ice with a bite, two pierced handles on pivots) and its own floor colour. A new print never counts as a new design.

`scripts/blender/picture_kit.py` makes that kind of picture, `templates/silhouette_board/` holds four worked examples (`claw`, `samurai`, `ice`, `fly`; all four on `templates/silhouette_board/board.jpg`, shown to the owner on 2026-12-24, no pick yet), run as `blender -b -P <example> -- out.png 40 1200` (needs scipy; `ice` also scikit-image). In centimetres, the knife lies in XY and Z looks at the camera:

- `blade(spine, edge, half, grind, mats, swedge)` grinds any curve, hooked or straight; `plate` cuts scales and tangs with holes; `lathe`, `tube`, `bolt`; `sdf_mesh` for soft or melted shapes; `Mat` with `brushed`, `noise`, `bmp`, `ramp`.
- What made metal look real: a studio HDRI, three strip lights and one very large card above the camera, seen only in reflections, that goes from bright to dark. Without the card flat steel is black. Set `card` per knife.
- Preview at 12 samples and 700 px takes about 30 s; fix the shape there, never in the full render.
- For pictures only. The game mesh of the picked knife is built again within its triangle budget.

Order: picture first. Do not build particles, sounds or game files until the owner approves the picture.

## Before the owner sees it

1. `shop` picture of every piece. Open it.
2. Shrink to 300 px: is it still named at a glance?
3. Cover the logo or number: is it still a design?
4. Count hues, ideas and ornaments; remove until the lane table fits.
5. Put it beside the approved clean-tech picture. If it looks cheaper, fix the shape, then materials, then light.
6. Turn to the back and both ends: print the right way round, edge straight, no hole, no floating part.
7. `qa_weapon.py -- --blend <file> --slot <slot>`: check that `tris` and `slot` in the answer are the weapon's own. A pass on 12 triangles is the default cube.

Show one finished piece, get a yes, then the rest of the set, then effects. Write each verdict into the table above.
