import argparse
import json
import math
import os
import sys

import bpy
import bmesh


class KitCheck:
    def __init__(self, grid=1.0, tolerance=0.002, texture=512, prefix=""):
        self.grid = float(grid)
        self.tolerance = float(tolerance)
        self.texture = int(texture)
        self.prefix = prefix
        self.pieces = []

    def off_grid(self, value, grid=None):
        step = grid or self.grid
        return abs(value - round(value / step) * step)

    def pieces_in_scene(self):
        return [item for item in bpy.context.scene.objects if item.type == "MESH" and item.name.startswith(self.prefix) and "_col" not in item.name]

    def transform(self, item, errors):
        if any(abs(value - 1.0) > 1e-4 for value in item.scale) or any(abs(value) > 1e-4 for value in item.rotation_euler):
            errors.append("rotation or scale not applied")

    def footprint(self, low, high, errors):
        for axis, name in enumerate("XY"):
            size = high[axis] - low[axis]
            if size >= self.grid * 0.5 and self.off_grid(size) > self.tolerance:
                errors.append("{} size {:.3f} m is not a multiple of {:g}".format(name, size, self.grid))
            middle = (low[axis] + high[axis]) * 0.5
            if min(abs(low[axis]), abs(high[axis]), abs(middle)) > self.tolerance:
                errors.append("origin is not on an edge or the centre along {}".format(name))
        if abs(low[2]) > self.tolerance and self.off_grid(low[2]) > self.tolerance:
            errors.append("bottom sits at z {:.3f}, not on the floor or the grid".format(low[2]))

    def holes(self, mesh, low, high, errors):
        inside = 0
        height = high[2] - low[2]
        limits = [(axis, limit) for axis in (0, 1) for limit in (low[axis], high[axis])]
        limits += [(2, low[2])] if height > self.tolerance else []
        limits += [(2, high[2])] if height >= self.grid * 0.5 else []
        for edge in mesh.edges:
            if not edge.is_boundary:
                continue
            if not any(all(abs(vert.co[axis] - limit) <= self.tolerance for vert in edge.verts) for axis, limit in limits):
                inside += 1
        if inside:
            errors.append("{} open edges away from the seams (holes)".format(inside))

    def seams(self, mesh, low, high, warnings):
        for axis, other, name in ((0, 1, "X"), (1, 0, "Y")):
            if high[axis] - low[axis] < self.grid * 0.5:
                continue
            sides = []
            for limit in (low[axis], high[axis]):
                verts = {vert for edge in mesh.edges if edge.is_boundary for vert in edge.verts if abs(vert.co[axis] - limit) <= self.tolerance and all(abs(end.co[axis] - limit) <= self.tolerance for end in edge.verts)}
                sides.append([(vert.co[other], vert.co[2]) for vert in verts])
            if not sides[0] and not sides[1]:
                continue
            lost = sum(1 for first, second in (sides, sides[::-1]) for point in first if not any(math.dist(point, mate) <= self.tolerance * 2 for mate in second))
            if lost:
                warnings.append("{} seam: {} vertices have no partner on the opposite side, a repeated piece will show a gap".format(name, lost))

    def density(self, mesh):
        layer = mesh.loops.layers.uv.active
        if layer is None:
            return None
        world = 0.0
        flat = 0.0
        for triangle in mesh.calc_loop_triangles():
            a, b, c = (loop.vert.co for loop in triangle)
            world += (b - a).cross(c - a).length * 0.5
            p, q, r = (loop[layer].uv for loop in triangle)
            flat += abs((q.x - p.x) * (r.y - p.y) - (r.x - p.x) * (q.y - p.y)) * 0.5
        return math.sqrt(flat / world) * self.texture if world > 0 and flat > 0 else None

    def check(self, item):
        errors = []
        warnings = []
        evaluated = item.evaluated_get(bpy.context.evaluated_depsgraph_get())
        mesh = bmesh.new()
        mesh.from_mesh(evaluated.to_mesh())
        evaluated.to_mesh_clear()
        if not mesh.verts:
            mesh.free()
            return {"name": item.name, "errors": ["empty mesh"], "warnings": [], "px_per_m": None, "tris": 0}
        low = [min(vert.co[axis] for vert in mesh.verts) for axis in range(3)]
        high = [max(vert.co[axis] for vert in mesh.verts) for axis in range(3)]
        self.transform(item, errors)
        self.footprint(low, high, errors)
        self.holes(mesh, low, high, errors)
        self.seams(mesh, low, high, warnings)
        loose = sum(1 for edge in mesh.edges if len(edge.link_faces) > 2)
        if loose:
            errors.append("{} edges shared by more than two faces".format(loose))
        density = self.density(mesh)
        if density is None:
            errors.append("no usable UV map")
        if len(item.data.materials) > 3:
            warnings.append("{} materials, each one is a draw call".format(len(item.data.materials)))
        tris = len(mesh.calc_loop_triangles())
        mesh.free()
        return {"name": item.name, "size": [round(high[i] - low[i], 3) for i in range(3)], "tris": tris, "px_per_m": round(density) if density else None, "errors": errors, "warnings": warnings}

    def run(self):
        self.pieces = [self.check(item) for item in self.pieces_in_scene()]
        known = sorted(piece["px_per_m"] for piece in self.pieces if piece["px_per_m"])
        if known:
            middle = known[len(known) // 2]
            for piece in self.pieces:
                if piece["px_per_m"] and not middle * 0.75 <= piece["px_per_m"] <= middle * 1.33:
                    piece["warnings"].append("{} px/m against {} for the kit, the texture will look sharper or softer".format(piece["px_per_m"], middle))
        fail = sum(len(piece["errors"]) for piece in self.pieces)
        return {"pass": bool(self.pieces) and fail == 0, "fail": fail, "warn": sum(len(piece["warnings"]) for piece in self.pieces), "pieces": self.pieces}


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    parser = argparse.ArgumentParser(prog="kit_check.py")
    parser.add_argument("--blend", required=True)
    parser.add_argument("--grid", type=float, default=1.0)
    parser.add_argument("--texture", type=int, default=512)
    parser.add_argument("--prefix", default="")
    parser.add_argument("--json", default="")
    args = parser.parse_args(argv)
    bpy.ops.wm.open_mainfile(filepath=os.path.abspath(args.blend))
    report = KitCheck(args.grid, texture=args.texture, prefix=args.prefix).run()
    if args.json:
        with open(args.json, "w", encoding="utf-8") as handle:
            json.dump(report, handle, ensure_ascii=False, indent=2)
    for piece in report["pieces"]:
        print("{} {} {} tris={} px/m={}".format("FAIL" if piece["errors"] else "ok  ", piece["name"], piece.get("size", ""), piece["tris"], piece["px_per_m"]))
        for level in ("errors", "warnings"):
            for message in piece[level]:
                print("     [{}] {}".format(level[:-1], message))
    print("{} pieces={} fail={} warn={}".format("KIT_PASS" if report["pass"] else "KIT_FAIL", len(report["pieces"]), report["fail"], report["warn"]))
    sys.exit(0 if report["pass"] else 1)


if __name__ == "__main__":
    main()
