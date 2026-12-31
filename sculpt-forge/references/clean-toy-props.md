# Clean toy props without voxels

For signs, cabinets, boxes and machines with lettering, bands or icing. Curves, sweeps and rings are built directly at their final triangle count, so nothing is remeshed or decimated and nothing melts. Lumpy figures and characters stay with `SculptBuilder`. From a set of twelve props, judged on pictures read back from the exported `.ydr` files; where the game showed something else, it is said.

## Look

| Do | Not |
| --- | --- |
| real thickness on every part, visible from 45 degrees and from the side | flat icons, thin sheets laid on top |
| parts told apart by a strong light and dark difference | black outlines round every part |
| a dark line of 5-6 mm round the word only | lines round frame, star or logo |
| thin even band, darker body showing outside it, heavy dark base one size wider | thick dough-like frame in nearly the colour of the body |
| a cloud as ONE closed body with an uneven round outline and shallow hollows | rows of balls: they read as lumps of jelly in the game |
| one working part of its own per prop | the same ornament on every corner |

## Order of work

1. Compare with the reference at the same angle: frame width, contrast, depth. Take structure only, never artwork.
2. Build the word first, then the body, then trim, then working parts.
3. Export, read the file back, take pictures at 1, 1.5, 2, 4 and 10 m: front, 45 degrees, side, sun and shade.
4. Judge the 45 degree and side pictures first. Flatness and steps hide in the front view.
5. Fix, then run the numeric checks.

A front picture from the modelling program proves nothing about the game.

## Shapes and numbers

Millimetres. Three values are near / middle / far level. AO is a brightness factor per vertex.

- **Band**: sweep a closed round tube along the outline, moved inwards by half the band width. Radius 26-34, centre 32 in front of the wall. Behind it a body strip 36 forward, 12 sunk, 9 bevel, AO 0.65 at the foot. The board lies 50-60 behind the top of the tube; shade it from the edge inwards 0.62, 0.72, 0.84, 0.94, 1.00 over 56.
- **Letters**: in the game, flat fronts with a small bevel and a thin dark outline read best, slightly self-lit and without baked shadow. Domed puffy letters read as grey pebbles in shade.
- **Tube signs** (question mark, hook, arrow): centre line with Bezier curves, sweep an oval, round both ends (5 / 3 / 2 rings), sink the back third into the board. Question mark: radius 52 falling to 40, depth 58, dot 51, gap 19.
- **Icing on round tops**: rings from below to the top at 0, 1, 8, 26, 44, 56, 62, 66 (far 0, 1, 26, 56, 66). 6-10 soft waves at the lower edge only, 22-36 deep. 3 or 4 drops of different length (40-75), bell curve 44 wide. AO 0.64 under the edge, 1.00 on top.
- **Icing on square lids**: 26 / 16 / 10 parts per side, length per side `2(r - b) + pi b / 2` (r half width, b corner radius). Counting the corner twice puts points on top of each other and leaves black marks. 2 waves per side; 4 look restless.
- **Bow**: two loops swept along tilted ovals (13 degrees, path 152 x 75), half thickness `43 + 8 cos`, half depth 86. Knot in a second colour, or it disappears in shade. Tails widen from 42 to 71.
- **Star body**: one round core and five blunt cones 72 degrees apart, depth about 54% of the width; not one star outline with strips.
- **One-piece cabinet**: never push a box against a cylinder, the seam shows from 60 degrees. One skin in 12 / 9 / 7 layers of 70 / 48 / 34 points, corner radius 130-140, panel sunk 20 into the front. Name plate and word are bent with the front.
- **Logo**: a sharp flat picture cut along its own outline is the clearest at distance. If it must be raised, give each part its own closed body, project the picture straight from the front on the dome only and give the sides one plain colour, or the picture is stretched into stripes.

## Budget seen

25,000-30,000 / 12,000-16,000 / 5,000-8,000 triangles per prop, switching at 8 and 25 m, 0.3-0.65 MB per `.ydr`, one shared texture file of 1.4 MB for all twelve. This is above the `size_class` budgets of this skill: only for hero props of which few stand near each other. Save on poles and hidden sides first, not on lettering.

## Checks that found real faults

- Neighbouring faces closer than 4 mm in the same plane flicker in the game.
- Area of faces that look inwards under 0.01% of the whole.
- Every bone moves something: a crank bone turned while the handle stayed still.
- Pictures with the lid open and closed: a spring floated until a sleeve was added.
- When a model replaces an older one: size not above it, same names, bones and collision, so scripts and positions keep working.
