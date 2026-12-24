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
| orange cat holding a mackerel (knife), cat head and fish print (cue) | not judged yet | first try of the mascot lane: `templates/mascot_set.example.py` |
| clean tech knife and cue | approved | `templates/hardware_set.example.py` is the quality bar |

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

## Before the owner sees it

1. `shop` picture of every piece. Open it.
2. Shrink to 300 px: is it still named at a glance?
3. Cover the logo or number: is it still a design?
4. Count hues, ideas and ornaments; remove until the lane table fits.
5. Put it beside the approved clean-tech picture. If it looks cheaper, fix the shape, then materials, then light.
6. Turn to the back and both ends: print the right way round, edge straight, no hole, no floating part.
7. `qa_weapon.py -- --blend <file> --slot <slot>`: check that `tris` and `slot` in the answer are the weapon's own. A pass on 12 triangles is the default cube.

Show one finished piece, get a yes, then the rest of the set, then effects. Write each verdict into the table above.
