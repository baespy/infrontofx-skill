import math
import numpy as np


class ReliefKit:
    def __init__(self, x0, x1, z0, z1, step=0.25):
        self.step = step
        self.x = np.arange(x0, x1 + step / 2, step, dtype=np.float32)
        self.z = np.arange(z0, z1 + step / 2, step, dtype=np.float32)
        self.X, self.Z = np.meshgrid(self.x, self.z)
        shape = self.X.shape
        self.h = np.zeros(shape, np.float32)
        self.d = np.full(shape, 99.0, np.float32)
        self.colour = np.zeros((*shape, 3), np.float32)
        self.metal = np.zeros(shape, np.float32)
        self.rough = np.full(shape, 0.4, np.float32)
        self.glow = np.zeros(shape, np.float32)

    def linear(self, value):
        c = np.array([int(value[i:i + 2], 16) / 255 for i in (1, 3, 5)])
        return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)

    def spline(self, points, count=12, closed=False):
        p = np.array(points, float)
        n = len(p)
        out = []
        for i in range(n if closed else n - 1):
            a, b, c, d = (p[j % n] if closed else p[min(max(j, 0), n - 1)] for j in (i - 1, i, i + 1, i + 2))
            for t in np.arange(count) / count:
                out.append(0.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t * t + (3 * b - a - 3 * c + d) * t ** 3))
        if not closed:
            out.append(p[-1])
        return np.array(out)

    def polygon(self, points):
        p = np.array(points, float)
        best = np.full(self.X.shape, 1e9, np.float32)
        inside = np.zeros(self.X.shape, bool)
        for a, b in zip(p, np.roll(p, -1, 0)):
            e = b - a
            wx, wz = self.X - a[0], self.Z - a[1]
            t = np.clip((wx * e[0] + wz * e[1]) / max(e @ e, 1e-9), 0, 1)
            best = np.minimum(best, (wx - e[0] * t) ** 2 + (wz - e[1] * t) ** 2)
            cross = (a[1] > self.Z) != (b[1] > self.Z)
            if e[1]:
                inside ^= cross & (self.X < a[0] + (self.Z - a[1]) * e[0] / e[1])
        return np.where(inside, -1, 1) * np.sqrt(best)

    def ellipse(self, x, z, rx, rz, turn=0):
        c, s = math.cos(math.radians(turn)), math.sin(math.radians(turn))
        u, v = (self.X - x) * c + (self.Z - z) * s, -(self.X - x) * s + (self.Z - z) * c
        k = np.sqrt((u / rx) ** 2 + (v / rz) ** 2)
        g = np.sqrt((u / rx ** 2) ** 2 + (v / rz ** 2) ** 2) + 1e-6
        return np.where(k < 0.2, -min(rx, rz) * (1 - k), k * (k - 1) / g)

    def stroke(self, points, width, taper=None, count=14):
        path = self.spline(points, count)
        out = np.full(self.X.shape, 99.0, np.float32)
        length = len(path) - 1
        for i, (px, pz) in enumerate(path):
            t = i / length
            r = width * (taper(t) if taper else 1)
            reach = r + 2.5
            i0, i1 = np.searchsorted(self.x, (px - reach, px + reach))
            j0, j1 = np.searchsorted(self.z, (pz - reach, pz + reach))
            if i0 < i1 and j0 < j1:
                view = out[j0:j1, i0:i1]
                np.minimum(view, np.hypot(self.X[j0:j1, i0:i1] - px, self.Z[j0:j1, i0:i1] - pz) - r, out=view)
        return out

    def dome(self, d, width):
        t = np.clip(-d / width, 0, 1)
        return np.sqrt(1 - (1 - t) ** 2)

    def paint(self, where, colour, metal=0.0, rough=0.4, glow=0.0):
        w = np.clip(where, 0, 1).astype(np.float32)
        tone = self.linear(colour) if isinstance(colour, str) else colour
        self.colour += (tone - self.colour) * w[..., None]
        for name, value in (("metal", metal), ("rough", rough), ("glow", glow)):
            now = getattr(self, name)
            now += (value - now) * w

    def solid(self, d, height, material):
        inside = d < 0
        self.d = np.minimum(self.d, d)
        higher = inside & (height >= self.h - 1e-4)
        self.h = np.where(higher, height, self.h)
        self.paint(higher, *material)
        return higher

    def raise_(self, d, rise, width, material, over=None):
        soft = np.clip(0.5 - d / self.step, 0, 1)
        if over is not None:
            soft = soft * over
        self.h = self.h + rise * self.dome(d, width) * (soft > 0) * (over if over is not None else 1)
        if material:
            self.paint(soft, *material)
        return soft

    def carve(self, d, depth, width, colour=None, over=None):
        t = np.clip(-d / width, 0, 1)
        cut = t * t * (3 - 2 * t) * (over if over is not None else 1)
        self.h = np.maximum(self.h - depth * cut, 0.15 * (self.d < 0))
        if colour:
            self.paint(cut, *colour)

    def blur(self, field, radius):
        n = max(1, int(radius / self.step))
        out = field
        for _ in range(2):
            for axis in (0, 1):
                pad = [(n + 1, n) if a == axis else (0, 0) for a in (0, 1)]
                total = np.cumsum(np.pad(out, pad, mode="edge"), axis=axis, dtype=np.float64)
                top = np.take(total, range(2 * n + 1, total.shape[axis]), axis=axis)
                low = np.take(total, range(0, total.shape[axis] - 2 * n - 1), axis=axis)
                out = (top - low) / (2 * n + 1)
        return out.astype(np.float32)

    def age(self, dark="#0a0608", dirt=0.75, shine=0.55):
        inside = self.d < 0
        small, wide = self.h - self.blur(self.h, 0.6), self.h - self.blur(self.h, 2.0)
        hollow = np.clip(-small * 3.2 - wide * 0.55, 0, 1) * dirt * (1 - np.clip(self.glow * 2, 0, 1))
        peak = np.clip(small * 5.0, 0, 1) * shine * self.metal
        self.colour = self.colour * (1 - hollow[..., None]) + self.linear(dark) * hollow[..., None]
        self.rough = np.clip(self.rough + hollow * 0.3, 0.05, 1)
        self.colour += (np.array([1.0, 0.93, 0.74]) - self.colour) * peak[..., None]
        return inside

    def mesh(self, bpy, name, both=True):
        inside = self.d < 0
        near = inside.copy()
        near[1:] |= inside[:-1]
        near[:-1] |= inside[1:]
        grown = near.copy()
        near[:, 1:] |= grown[:, :-1]
        near[:, :-1] |= grown[:, 1:]
        gz, gx = np.gradient(self.d, self.step)
        size = np.maximum(np.hypot(gx, gz), 1e-3)
        move = np.where(near & ~inside, self.d, 0)
        X, Z = self.X - gx / size * move, self.Z - gz / size * move
        H = np.where(inside, np.maximum(self.h, 0.02), 0)
        index = -np.ones(near.shape, np.int64)
        index[near] = np.arange(near.sum())
        use = near[:-1, :-1] & near[1:, :-1] & near[:-1, 1:] & near[1:, 1:] & (inside[:-1, :-1] | inside[1:, :-1] | inside[:-1, 1:] | inside[1:, 1:])
        quads = np.stack([index[:-1, :-1][use], index[:-1, 1:][use], index[1:, 1:][use], index[1:, :-1][use]], 1)
        total = int(near.sum())
        front = np.stack([X[near], -H[near], Z[near]], 1)
        verts, faces = [front], [quads]
        if both:
            back = front.copy()
            back[:, 1] *= -1
            verts.append(back)
            faces.append(quads[:, ::-1] + total)
        verts, faces = np.concatenate(verts) * 0.001, np.concatenate(faces)
        data = bpy.data.meshes.new(name)
        data.vertices.add(len(verts))
        data.vertices.foreach_set("co", verts.astype(np.float32).ravel())
        data.loops.add(faces.size)
        data.loops.foreach_set("vertex_index", faces.astype(np.int32).ravel())
        data.polygons.add(len(faces))
        data.polygons.foreach_set("loop_start", np.arange(0, faces.size, 4, dtype=np.int32))
        data.polygons.foreach_set("use_smooth", np.ones(len(faces), bool))
        data.update()
        copies = 2 if both else 1
        tone = np.concatenate([self.colour[near], np.ones((total, 1))], 1).astype(np.float32)
        extra = np.stack([self.metal[near], self.rough[near], self.glow[near], np.ones(total)], 1).astype(np.float32)
        for label, values in (("Tone", tone), ("Surface", extra)):
            data.color_attributes.new(label, "FLOAT_COLOR", "POINT").data.foreach_set("color", np.tile(values, (copies, 1)).ravel())
        item = bpy.data.objects.new(name, data)
        bpy.context.scene.collection.objects.link(item)
        shade = bpy.data.materials.new(name)
        shade.use_nodes = True
        nodes, links = shade.node_tree.nodes, shade.node_tree.links
        base = next(n for n in nodes if n.type == "BSDF_PRINCIPLED")
        one, two, split = nodes.new("ShaderNodeVertexColor"), nodes.new("ShaderNodeVertexColor"), nodes.new("ShaderNodeSeparateColor")
        one.layer_name, two.layer_name = "Tone", "Surface"
        links.new(one.outputs[0], base.inputs["Base Color"])
        links.new(two.outputs[0], split.inputs[0])
        links.new(split.outputs[0], base.inputs["Metallic"])
        links.new(split.outputs[1], base.inputs["Roughness"])
        links.new(one.outputs[0], base.inputs["Emission Color"])
        links.new(split.outputs[2], base.inputs["Emission Strength"])
        base.inputs["Coat Weight"].default_value = 0.25
        base.inputs["Coat Roughness"].default_value = 0.12
        data.materials.append(shade)
        return item
