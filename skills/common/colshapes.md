# Colshapes

Built-in zones that report enter and leave on the server or the client (`CreateColshapeSphere`, `Circle`, `Cylinder`, `Cuboid`, `Rectangle`, `Polygon`). Added in July 2026: check `type(CreateColshapeSphere)` on the server's artifact first. On the client `lib.zones` stays the default (`skills/common/1nfx-lib.md`); use a server colshape when the server itself must know who is inside. Facts read from the FiveM source, not tested on this server.

## Rules

- Events are `onColshapeEnter(entity, shape)` and `onColshapeExit(entity, shape)`, for the shapes of **every** resource. Look the shape up in your own table first. `source` is empty.
- Deleting a shape or stopping the resource sends no exit. Undo the effects by hand for everyone inside, before `DeleteColshape` and in `onResourceStop`.
- Enter of the new shape can come before exit of the old one: keep a set of shapes per player, never one current zone.
- The entity of an exit may be gone. Store the player id on enter and read that table on exit.
- A new shape fires enter for everybody already there: enter runs twice without harm.
- Routing buckets are ignored: compare `GetEntityRoutingBucket(entity)`.
- Every entity type reports. Switch types 0 to 63 off with `SetColshapeEntityType` and leave 11 (players).
- Events come about 100 ms late and only sample positions: a fast car skips a thin shape. Check the position again before money or items. No hit detection, no race timing.
- Never pay from a client shape: an entity that streams out also exits.

## Arguments

- Floats only: `x + 0.0`. Whole numbers give a normal id for a zero-size shape at the map origin.
- `-1` means refused, and ids start at 0: test `shape >= 0`. A valid id does not prove that the shape can match, so check the sizes in config.
- Cylinder and cuboid `z` is the middle: pass `groundZ + height / 2`. A cuboid cannot turn. Rectangle has no height, and its heading is in radians.
- Polygon points are one flat list `{ x1, y1, x2, y2, x3, y3 }`.
- Ids are reused and differ between server and client: never store or send them.
- One-off check: `IsPointInsideColshape(shape, x, y, z)`.
