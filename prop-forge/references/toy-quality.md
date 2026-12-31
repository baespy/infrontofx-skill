# Toy quality: what makes a prop look designed

Read before planning a new stylised set. Built from three public breakdowns and one set of six props. Each line says whether it was measured there or is an opinion.

## Shape

1. **One object, one silhouette.** Write the function in five words, then find the outline that says it with no colour: open mouth full of money, giant question mark over a carton, ball with a round door. If two props in a set share an outline, redo one. (Opinion; an earlier set failed because every piece was a box with a mascot head on top.)
2. **Simple mass, selective detail.** One dominant form takes most of the volume, two or three medium forms explain it, small parts gather in one place. Leave large plain areas. (Blender Studio calls this "Simplexity".)
3. **Chunkify.** No part thinner than about 3% of the prop height. Poles of a 2.2 m prop went from 42 to 54 mm radius because they read as wire. (Measured change, opinion on the limit.)
4. **Function drives the brand.** Put the theme into the working parts (lid, opening, handle) instead of standing a figure on the top. (Opinion.)
5. **Sides and back count.** Most props are placed with no fixed facing. Give the back one large mark and render it.

## Surface

6. **Paint light into the base colour.** Flat part colour x warm ambient occlusion (shadow tint 0.36, 0.22, 0.17, distance 0.32 m) x a height gradient (0.80 at the floor to 1.06 at 1.6 m), then a warm edge highlight from the Bevel node (radius 20 mm, up to 30%). This removed the flat plastic look. (Values used on that set; similar layering is described in the 80.lv articles.)
7. **Bevel every edge, then weight the normals.** 1 segment on small parts, 2 on medium, 3 on the main mass. `WEIGHTED_NORMAL` with `keep_sharp`, edges over 62 degrees sharp.
8. **Colour roles.** One body colour per prop, one trim, one metal, one accent that marks the thing the player wants. (Opinion.)
9. **Official art as stickers.** Your own logo and mascot PNGs on quads 2-4 mm in front, in one shared 1024x512 atlas. Never redraw them.

## Budget (measured on six props, 1.5 to 2.6 m)

| Item | Result |
| --- | --- |
| Triangles after culling | 4,058 to 5,531 |
| Triangles removed because no ray could see them | 499 to 1,600 per prop |
| Texture | one 1024 base colour per prop, plus the shared art atlas |
| Materials | 1, or 2 with stickers |

Cull with rays from many points on each face, about every 35 mm. Testing only the centre and corners deleted large walls hidden behind a strap at those points.

## Traps met

- Bridging a rounded rectangle to another outline by point order folds the face and causes z-fighting. Use `triangle_fill` between the two loops.
- Text converted from a curve brings its own UV layer. Remove every UV layer before adding `UVMap 0`, or the stickers lose their coordinates.
- `Text.offset` closes the counter of a fat glyph. Build large symbols from a tube with ball ends.
- Scaling an outline to make a border shifts it. Offset it along the edge normals.
- Judge renders on a plain mid-blue background: front, three quarters, player eye height, side and back.

## Sources

- Blender Studio, "Sprite Fright: Illusion of Simplicity": https://studio.blender.org/blog/sprite-fright-the-illusion-of-simplicity/
- 80.lv, "Optimization of Stylized Game Assets": https://80.lv/articles/optimization-of-stylized-game-assets
- 80.lv, "How to Build a Stylized Game Prop?": https://80.lv/articles/how-to-build-a-stylized-game-prop

Not proven here: how the baked map looks under GTA lighting, at night and at distance.
