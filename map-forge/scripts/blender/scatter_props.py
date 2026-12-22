import argparse
import json
import math
import os
import sys

import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree


class ScatterProps:
    def __init__(self, spec, rules, seed=None):
        self.spec = spec
        self.rules = rules
        self.seed = int(rules.get("seed", 1) if seed is None else seed)
        self.placed = []
        self.report = []

    def world_triangles(self, names):
        depsgraph = bpy.context.evaluated_depsgraph_get()
        chunks = []
        for name in names:
            source = bpy.data.objects.get(name)
            if source is None or source.type != "MESH":
                raise SystemExit("SCATTER_FAIL no mesh object named {}".format(name))
            evaluated = source.evaluated_get(depsgraph)
            mesh = evaluated.to_mesh()
            mesh.calc_loop_triangles()
            coords = np.empty(len(mesh.vertices) * 3, dtype=np.float64)
            mesh.vertices.foreach_get("co", coords)
            index = np.empty(len(mesh.loop_triangles) * 3, dtype=np.int32)
            mesh.loop_triangles.foreach_get("vertices", index)
            matrix = np.array(evaluated.matrix_world)
            points = coords.reshape(-1, 3) @ matrix[:3, :3].T + matrix[:3, 3]
            chunks.append(points[index.reshape(-1, 3)])
            evaluated.to_mesh_clear()
        return np.concatenate(chunks)

    def tree(self, triangles):
        flat = [Vector(point) for point in triangles.reshape(-1, 3)]
        return BVHTree.FromPolygons(flat, [(i, i + 1, i + 2) for i in range(0, len(flat), 3)])

    def usable(self, triangles, layer):
        normals = np.cross(triangles[:, 1] - triangles[:, 0], triangles[:, 2] - triangles[:, 0])
        length = np.linalg.norm(normals, axis=1)
        keep = length > 1e-9
        slope = normals[:, 2] / np.maximum(length, 1e-9)
        keep &= slope >= math.cos(math.radians(float(layer.get("max_slope_deg", 25))))
        return triangles[keep], length[keep] * 0.5

    def sample(self, rng, triangles, areas, amount):
        picked = triangles[rng.choice(len(triangles), size=amount, p=areas / areas.sum())]
        u = np.sqrt(rng.random(amount))[:, None]
        v = rng.random(amount)[:, None]
        return picked[:, 0] * (1 - u) + picked[:, 1] * (u * (1 - v)) + picked[:, 2] * (u * v)

    def blocked(self, point, layer, zones):
        low, high = layer.get("z_range", (-1e9, 1e9))
        if not low <= point[2] <= high:
            return True
        for x, y, radius in zones:
            if (point[0] - x) ** 2 + (point[1] - y) ** 2 < radius * radius:
                return True
        spacing = float(layer.get("min_distance", 1.0))
        clearance = float(layer.get("clearance", spacing * 0.5))
        for other in self.placed:
            limit = spacing if other["layer"] == layer["name"] else clearance
            if (point[0] - other["x"]) ** 2 + (point[1] - other["y"]) ** 2 < limit * limit:
                return True
        return False

    def supported(self, point, layer, ground, everything):
        margin = float(layer.get("edge_margin", 0.3))
        for step in range(8 if margin > 0 else 0):
            angle = step * math.pi / 4
            origin = Vector((point[0] + math.cos(angle) * margin, point[1] + math.sin(angle) * margin, point[2] + margin + 0.05))
            if ground.ray_cast(origin, Vector((0, 0, -1)), margin * 2 + 0.1)[0] is None:
                return False
        if layer.get("open_sky", True):
            return everything.ray_cast(Vector((point[0], point[1], point[2] + 0.02)), Vector((0, 0, 1)), 200.0)[0] is None
        return True

    def zones(self):
        zones = [(item["pos"][0], item["pos"][1], float(item["radius"])) for item in self.rules.get("keep_out", [])]
        anchor = self.spec.get("anchor", {})
        warp = anchor.get("warp_point")
        if warp:
            centre = anchor.get("center", [0.0, 0.0, 0.0])
            zones.append((warp[0] - centre[0], warp[1] - centre[1], float(self.rules.get("warp_radius", 4.0))))
        return zones

    def layer(self, index, layer, everything):
        rng = np.random.default_rng([self.seed, index])
        triangles = self.world_triangles([layer["surface"]] if isinstance(layer["surface"], str) else layer["surface"])
        ground = self.tree(triangles)
        usable, areas = self.usable(triangles, layer)
        models = sorted(layer["models"].items()) if isinstance(layer["models"], dict) else [(name, 1) for name in layer["models"]]
        weights = np.array([weight for _, weight in models], dtype=np.float64)
        wanted = int(layer["count"])
        zones = self.zones()
        entities = []
        if len(usable) > 0:
            for point in self.sample(rng, usable, areas, wanted * 40):
                if len(entities) == wanted:
                    break
                if self.blocked(point, layer, zones) or not self.supported(point, layer, ground, everything):
                    continue
                entity = {
                    "model": models[rng.choice(len(models), p=weights / weights.sum())][0],
                    "pos": [round(float(point[0]), 3), round(float(point[1]), 3), round(float(point[2]) - float(layer.get("sink", 0.05)), 3)],
                    "yaw_deg": round(float(rng.uniform(0, 360)), 1),
                    "vanilla": True,
                    "kind": layer.get("kind", "prop"),
                    "scatter": layer["name"],
                }
                if "scale_xy" in layer:
                    entity["scale_xy"] = round(float(rng.uniform(*layer["scale_xy"])), 3)
                entities.append(entity)
                self.placed.append({"layer": layer["name"], "x": point[0], "y": point[1]})
        self.report.append({"layer": layer["name"], "wanted": wanted, "placed": len(entities), "usable_m2": round(float(areas.sum()), 1)})
        return entities

    def run(self):
        kept = [item for item in self.spec.get("entities", []) if "scatter" not in item]
        self.placed = [{"layer": "", "x": item["pos"][0], "y": item["pos"][1]} for item in kept if item.get("vanilla")]
        meshes = [item.name for item in bpy.context.scene.objects if item.type == "MESH" and not item.hide_render and "_col" not in item.name]
        everything = self.tree(self.world_triangles(meshes))
        for index, layer in enumerate(self.rules["layers"]):
            kept.extend(self.layer(index, layer, everything))
        self.spec["entities"] = kept
        return self.spec

    def proxies(self, path):
        cone = bpy.data.meshes.new("scatter_proxy")
        ring = [(math.cos(i * math.pi / 4) * 0.5, math.sin(i * math.pi / 4) * 0.5, 0.0) for i in range(8)]
        cone.from_pydata(ring + [(0.0, 0.0, 2.0)], [], [(i, (i + 1) % 8, 8) for i in range(8)])
        collection = bpy.data.collections.new("SCATTER_PREVIEW")
        bpy.context.scene.collection.children.link(collection)
        for item in self.spec["entities"]:
            if "scatter" in item:
                proxy = bpy.data.objects.new("scatter_" + item["model"], cone)
                proxy.location = item["pos"]
                proxy.rotation_euler.z = math.radians(item["yaw_deg"])
                collection.objects.link(proxy)
        bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath(path), copy=True)


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    parser = argparse.ArgumentParser(prog="scatter_props.py")
    parser.add_argument("--blend", required=True)
    parser.add_argument("--spec", required=True)
    parser.add_argument("--rules", required=True)
    parser.add_argument("--out", required=True)
    parser.add_argument("--proxies", default="")
    parser.add_argument("--seed", type=int, default=None)
    args = parser.parse_args(argv)
    bpy.ops.wm.open_mainfile(filepath=os.path.abspath(args.blend))
    with open(args.spec, encoding="utf-8") as handle:
        spec = json.load(handle)
    with open(args.rules, encoding="utf-8") as handle:
        rules = json.load(handle)
    scatter = ScatterProps(spec, rules, args.seed)
    result = scatter.run()
    with open(args.out, "w", encoding="utf-8") as handle:
        json.dump(result, handle, ensure_ascii=False, indent=2)
    if args.proxies:
        scatter.proxies(args.proxies)
    for row in scatter.report:
        state = "ok  " if row["placed"] == row["wanted"] else "WARN"
        print("{} {layer}: placed {placed}/{wanted} on {usable_m2} m2".format(state, **row))
    print("SCATTER_DONE entities={} seed={} out={}".format(len(result["entities"]), scatter.seed, args.out))


if __name__ == "__main__":
    main()
