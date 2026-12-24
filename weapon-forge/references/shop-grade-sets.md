# Shop-grade themed sets

What makes the sets that sell look finished, and how to reach it with our own designs. Studied on 2026-12-24 from the public product pictures of a FiveM weapon shop the owner named (24 sets), then tried on an original set. Principles only: never copy a shop's models, textures, logo, set names or mascots.

Pick the lane in `shop-style-lanes.md` first; this file covers the ornate ones.

Use this route when the owner wants a fantasy, creature, luxury, seasonal or mascot set. The clean route (`clean-studio-craft.md`) stays for clean, street and tech briefs: sleek cue, small guard.

## What the sets have in common

| Principle | In practice |
| --- | --- |
| One idea carried by every piece | the theme changes the **silhouette**, not only the texture: claws, scales, crown, flame, wings |
| 3 materials and 1 light source | dark body, metal trim, bright blade or crystal, one gem or glow. Two hues at most |
| The cue has a hero head | one-sided and compact: hook, dragon head, claw, crown. A flower opening to all sides is the "lotus" mistake |
| Rhythm on the shaft | collar, wrapped band, plain grip, wrap, collar, head; never one bare tube |
| The guard grips the blade | 2-4 curved talons rising along the blade, not a straight cross |
| The blade has three zones | dark back with hooks, thin metal line, bright faceted or graded body, brightest at the edge |
| Small precious details | gem in a setting, scrollwork at the root, pommel hook |
| Dark to bright | darkest at the hand, brightest at tip and edge, so it reads at night |
| Set presentation | every piece on one dark themed picture, blade tips up |

A mascot set (hoodie shark, sheep, bunny) follows the same list with `sculpt-forge` shapes: the mascot sits on cue head, bottle and gun, and its colours paint the rest.

## The kit: `scripts/blender/ornate_kit.py`

`OrnateKit(palette)`; every part takes a material name and colour stops, dark to bright, painted per face corner.

| Method | Makes |
| --- | --- |
| `talon(points, radius, ...)` | curved tapered claw, horn, stinger, spike; `keel` sharpens the back |
| `segments(points, radius_fn, count, ...)` | overlapping armour plates along a curve: tail, spine, gauntlet |
| `crystal_blade(z0, z1, back_fn, edge_fn, thick, ...)` | faceted blade or crystal with a bright edge; `move`, `yaw` to place crystals |
| `blade(...)` | smooth blade with bevel, groove and ribs |
| `spine(z0, z1, back_fn, thick, ..., hooks, trim)` | hooked plate over the blade back with a metal line |
| `gem`, `setting` | cut stone and its claw setting |
| `wrap`, `scroll`, `cord`, `lathe` | shaft wrap, scrollwork, wire, turned collars |
| `shader`, `materials` | colour from the parts, worn edges, dark cavities, coat, glow |
| `studio(path, items)` | picture with lights that show metal; `Standard` view, because AgX washes the colours out |
| `finish(sid, slot, materials, out, ydr_dir)` | UV, bake with both sides lit, skeleton, `.blend`, `.ydr`, `.ytd`; `slot="kill_prop"` for a finisher |

Worked example with four pieces and a sprite sheet: `templates/ornate_set.example.py` (amber scorpion).

```powershell
& $blender -t 10 -b --factory-startup --python-exit-code 1 -P build_<id>.py -- --piece machete --out <out>
```

Add `--game` for bake and export, `--piece sprites` for the particle pictures.

## Order of work

1. Write the idea in one line and list 3 shapes only that idea has (scorpion: plated tail, pincers, stinger). Each piece uses at least two of them.
2. Palette: 3 materials with 3-4 stops each, plus the gem.
3. Cue or machete first; it decides the language. Render, look, fix, then the other slots.
4. Look for: empty blade, bare shaft, floating parts, washed colour, black metal. Fix the shape before the texture.
5. `qa_weapon.py` until `"pass":true`. Dimension warnings: a cue hook up to 55 mm to one side and a tip up to 730 mm are accepted for this style, the grip zones are not. Test in game that the hook does not block the view.
6. Particles from the same parts, then a finisher.

## Particles that belong to the set

- Render the set's own pieces as sprites (`--piece sprites`: 8 shards, 4 claws, 4 chip groups on a 4x4 sheet, `size` 1024). Shaded pieces look natural; drawn icons look generated.
- Hold: small glow, embers, a few slivers. Tint glints with the set colour and keep them under 0.1 m; white stars look like icons.
- Hit: flash, one mark of the theme (claw), 12 large shards by `velocity`, 16 chips a beat later, sparks.
- Kill: crack in the ground, shards out of it, chips raining, and one **3D finisher** as `Kill.Prop` (the scorpion tail: 1.05 m, 1,812 tris). A flat picture that large looks like a cardboard sign (`particles.md`).
- Design to start from: `templates/ornate_fx.example.json`.

## Mistakes met on the way

| Seen | Cause and fix |
| --- | --- |
| metal black | nothing to reflect; use `studio`, not single lamps |
| colours pale | AgX view; `Standard` |
| cream stripe on the edge | bevel too wide; 0.22 and brightest colour only on some facets |
| tip crossing itself | back and edge curves meet before the end; keep 1.2 mm between them |
| `zfight` in QA | scrollwork lying on a trim line, wrap touching the grip; move by 1.5 mm or more |
| palm bar floating on the knuckle | needs struts into the finger rings |

## Tested

Machete 10.9k, cue 14.5k, knuckle 7.4k, finisher 1.8k tris: built, baked and exported to `.ydr` with Blender 4.2. The example particles built with `RESULT ok`, no warnings. **Not tested in game.**
