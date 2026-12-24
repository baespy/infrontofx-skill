import math
import os

import bmesh
import bpy
from mathutils import Vector


class OrnateKit:
    def __init__(self, palette):
        self.palette = palette
        self.parts = {}

    def linear(self, value):
        text = value.lstrip("#")
        channels = [int(text[i:i + 2], 16) / 255 for i in (0, 2, 4)]
        return tuple(c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in channels)

    def mix(self, stops, t):
        t = min(max(t, 0.0), 1.0)
        for (t0, c0), (t1, c1) in zip(stops, stops[1:]):
            if t <= t1:
                f = (t - t0) / max(t1 - t0, 1e-6)
                a, b = self.linear(c0), self.linear(c1)
                return tuple(x + (y - x) * f for x, y in zip(a, b))
        return self.linear(stops[-1][1])

    def smooth(self, a, b, x):
        t = min(max((x - a) / (b - a), 0.0), 1.0)
        return t * t * (3 - 2 * t)

    def grid(self, material, rows, colours, closed=True, caps=True, transform=None):
        bm = self.parts.setdefault(material, bmesh.new())
        layer = bm.loops.layers.float_color.get("Tone") or bm.loops.layers.float_color.new("Tone")
        made = [[bm.verts.new(transform(Vector(p)) if transform else Vector(p)) for p in row] for row in rows]
        tone = {}
        for row, colour in zip(made, colours):
            for vert, value in zip(row, colour):
                tone[vert] = value
        faces = []
        count = len(rows[0])
        for i in range(len(made) - 1):
            for j in range(count if closed else count - 1):
                k = (j + 1) % count
                faces.append(bm.faces.new((made[i][j], made[i][k], made[i + 1][k], made[i + 1][j])))
        if caps and closed:
            faces.append(bm.faces.new(list(reversed(made[0]))))
            faces.append(bm.faces.new(made[-1]))
        bmesh.ops.recalc_face_normals(bm, faces=faces)
        for face in faces:
            face.smooth = True
            for loop in face.loops:
                loop[layer] = (*tone[loop.vert], 1.0)

    def spline(self, points, steps):
        pts = [Vector(p) for p in points]
        pts = [pts[0] * 2 - pts[1]] + pts + [pts[-1] * 2 - pts[-2]]
        out = []
        spans = len(pts) - 3
        for n in range(steps + 1):
            u = n / steps * spans
            i = min(int(u), spans - 1)
            t = u - i
            a, b, c, d = pts[i:i + 4]
            out.append(0.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t * t + (3 * b - a - 3 * c + d) * t ** 3))
        return out

    def frames(self, path, up=(0, 1, 0)):
        side = Vector(up)
        out = []
        for i, point in enumerate(path):
            tangent = (path[min(i + 1, len(path) - 1)] - path[max(i - 1, 0)]).normalized()
            side = side - tangent * side.dot(tangent)
            side = side.normalized() if side.length > 1e-6 else tangent.orthogonal().normalized()
            out.append((point, tangent, side, tangent.cross(side)))
        return out

    def talon(self, points, radius, material, stops, flat=0.62, keel=0.35, steps=18, seg=10, power=0.8, up=(0, 1, 0)):
        rows, tones = [], []
        for n, (point, tangent, side, normal) in enumerate(self.frames(self.spline(points, steps), up)):
            t = n / steps
            r = radius * max((1 - t) ** power * (1 + 0.16 * math.sin(t * math.pi)), 0.012)
            row, tone = [], []
            for j in range(seg):
                angle = j / seg * math.tau
                ridge = 1 + keel * max(math.cos(angle), 0) ** 6
                row.append(point + normal * math.cos(angle) * r * ridge + side * math.sin(angle) * r * flat)
                tone.append(self.mix(stops, t * 0.86 + 0.14 * max(math.cos(angle), 0) ** 4))
            rows.append(row)
            tones.append(tone)
        self.grid(material, rows, tones)

    def feather(self, points, width, material, stops, thick=0.0016, steps=16, notch=0.16, barbs=7, up=(0, 1, 0), quill=None, quill_stops=None, tip=0.62):
        rows, tones, line = [], [], []
        for n, (point, _, side, normal) in enumerate(self.frames(self.spline(points, steps), up)):
            t = n / steps
            shape = min(1.0, (t / 0.16) ** 0.6) if t < 0.16 else 1.0 if t < tip else max(1 - ((t - tip) / (1 - tip)) ** 2, 0.0) ** 0.5
            shape = max(shape * (0.72 + 0.28 * t), 0.02)
            cut = 1 - notch * (((t * barbs) % 1.0) ** 3 if 0.2 < t < 0.95 else 0)
            lead, trail = width * 0.42 * shape, width * 0.58 * shape * cut
            dome = thick * (1.6 - t)
            rows.append([point + normal * lead, point + normal * lead * 0.45 + side * dome, point + side * dome * 1.5, point - normal * trail * 0.5 + side * dome * 0.9, point - normal * trail, point - normal * trail * 0.5 - side * dome * 0.9, point - side * dome * 1.5, point + normal * lead * 0.45 - side * dome])
            tones.append([self.mix(stops, min(1.0, 0.08 + 0.72 * t ** 1.3 + extra)) for extra in (0.2, 0.05, 0.0, 0.05, 0.2, 0.05, 0.0, 0.05)])
            line.append((point, side * dome * 1.7))
        self.grid(material, rows, tones)
        if quill:
            for sign in (1, -1):
                self.cord([point + lift * sign for point, lift in line[:-2]], thick * 0.42, quill, quill_stops, seg=5)

    def orb(self, centre, size, material, stops, seg=16, rings=10, bias=0.0):
        rows, tones = [], []
        for i in range(rings + 1):
            a = (i / rings - 0.5) * math.pi * 0.995
            rows.append([(centre[0] + size[0] * math.cos(a) * math.cos(j / seg * math.tau), centre[1] + size[1] * math.cos(a) * math.sin(j / seg * math.tau), centre[2] + size[2] * math.sin(a)) for j in range(seg)])
            tones.append([self.mix(stops, i / rings + bias)] * seg)
        self.grid(material, rows, tones)

    def segments(self, points, radius_fn, count, material, stops, overlap=1.22, flare=0.24, seg=14, flat=1.0, up=(0, 1, 0)):
        path = self.frames(self.spline(points, count * 6), up)
        for s in range(count):
            rows, tones = [], []
            for step, (u, swell, shade) in enumerate(((0.0, 0.70, 0.0), (0.12, 0.96, 0.35), (0.55, 1.0, 0.55), (0.88, 1.0 + flare, 0.9), (1.0, 1.0 + flare, 1.0), (1.02, 0.78 + flare, 0.05))):
                at = min(s * 6 + u * 6 * overlap, len(path) - 1)
                i = min(int(at), len(path) - 2)
                f = at - i
                point, _, side, normal = path[i]
                point = point.lerp(path[i + 1][0], f)
                r = radius_fn((s + u) / count) * swell
                row, tone = [], []
                for j in range(seg):
                    angle = j / seg * math.tau
                    ridge = 1 + 0.14 * max(math.cos(angle), 0) ** 4
                    row.append(point + normal * math.cos(angle) * r * ridge + side * math.sin(angle) * r * flat)
                    tone.append(self.mix(stops, shade))
                rows.append(row)
                tones.append(tone)
            self.grid(material, rows, tones)

    def blade(self, z0, z1, back_fn, edge_fn, thick, material, stops, steps=72, lean=0.0, rib=0.0, bevel=0.34):
        profile = [(0.0, 0.18), (0.05, 0.62), (0.13, 1.0), (0.20, 1.0), (0.25, 0.72), (1 - bevel - 0.08, 0.72), (1 - bevel - 0.03, 0.94), (1 - bevel, 0.88), (1 - bevel * 0.45, 0.42), (1.0, 0.02)]
        rows, tones = [], []
        for n in range(steps + 1):
            t = n / steps
            z = z0 + (z1 - z0) * t
            back, edge = back_fn(t), edge_fn(t)
            half = thick * 0.5 * (1 - 0.55 * t) * min(1.0, (1 - t) * 9 + 0.02)
            row, tone = [], []
            for sign in (1, -1):
                for u, h in (profile if sign > 0 else list(reversed(profile))):
                    pulse = 1 + rib * math.sin(t * 46) * self.smooth(0.24, 0.3, u) * (1 - self.smooth(0.55, 0.62, u))
                    row.append((back + (edge - back) * u, sign * half * h * pulse, z + lean * u))
                    glow = self.smooth(1 - bevel, 1.0, u)
                    tone.append(self.mix(stops, 0.10 + 0.42 * t + 0.48 * glow) if u > 0.22 else self.mix(stops, 0.02 + 0.12 * t))
            rows.append(row)
            tones.append(tone)
        self.grid(material, rows, tones)

    def crystal_blade(self, z0, z1, back_fn, edge_fn, thick, material, stops, rows_=13, cols=4, seed=3, bevel=0.30, lean=0.02, move=(0, 0, 0), yaw=0.0, jitter=0.34, rim_stops=None):
        def noise(i, j):
            value = math.sin(i * 127.1 + j * 311.7 + seed * 74.7) * 43758.5453
            return value - math.floor(value)
        bm = self.parts.setdefault(material, bmesh.new())
        layer = bm.loops.layers.float_color.get("Tone") or bm.loops.layers.float_color.new("Tone")
        marks = [0.0] + [0.16 + (1 - bevel - 0.16) * j / (cols - 1) for j in range(cols)] + [1.0]
        faces = []
        shells = []
        for sign in (1, -1):
            shell = []
            for i in range(rows_ + 1):
                row = []
                for j, u in enumerate(marks):
                    inner = 0 < j < len(marks) - 1
                    t = i / rows_ + ((noise(i, j) - 0.5) * 0.62 / rows_ if inner and 0 < i < rows_ else 0)
                    if inner and j < len(marks) - 2:
                        u += (noise(i + 40, j) - 0.5) * 0.12
                    back, edge = back_fn(t), max(edge_fn(t), back_fn(t) + 0.0012)
                    height = 0.0 if j == len(marks) - 1 else 0.45 if j == 0 else 0.72 + 0.5 * noise(i + 9, j + 5)
                    taper = max(min(1.0, (1 - t) * 6) * (1 - 0.45 * t), 0.12)
                    x, y = back + (edge - back) * u, sign * thick * 0.5 * height * taper
                    row.append(bm.verts.new((move[0] + x * math.cos(yaw) - y * math.sin(yaw), move[1] + x * math.sin(yaw) + y * math.cos(yaw), move[2] + z0 + (z1 - z0) * t + lean * u * (1 - t))))
                shell.append(row)
            shells.append(shell)
            for i in range(rows_):
                for j in range(len(marks) - 1):
                    a, b, c, d = shell[i][j], shell[i][j + 1], shell[i + 1][j + 1], shell[i + 1][j]
                    for n, tri in enumerate(((a, b, c), (a, c, d)) if (i + j) % 2 else ((a, b, d), (b, c, d))):
                        face = bm.faces.new(tri)
                        rim = j == len(marks) - 2
                        along = (i + 0.5) / rows_
                        if rim_stops:
                            shade = along * (1 - jitter) + jitter * noise(i * 2 + n, j + 17)
                        else:
                            shade = 0.12 + 0.36 * along + jitter * noise(i * 2 + n, j + 17) if not rim else 0.62 + 0.38 * noise(i, n)
                        for loop in face.loops:
                            loop[layer] = (*self.mix(rim_stops if rim and rim_stops else stops, shade), 1.0)
                        faces.append(face)
        front, rear = shells
        for line in ([row[0] for row in front], [row[0] for row in rear]), ([row[-1] for row in front], [row[-1] for row in rear]), (front[0], rear[0]), (front[-1], rear[-1]):
            for i in range(len(line[0]) - 1):
                face = bm.faces.new((line[0][i], line[0][i + 1], line[1][i + 1], line[1][i]))
                for loop in face.loops:
                    loop[layer] = (*self.mix(stops, 0.5), 1.0)
                faces.append(face)
        bmesh.ops.remove_doubles(bm, verts=list({v for f in faces for v in f.verts}), dist=1e-6)
        bmesh.ops.recalc_face_normals(bm, faces=[f for f in faces if f.is_valid])

    def spine(self, z0, z1, back_fn, thick, material, stops, hooks=6, height=0.012, sweep=0.020, cover=0.30, edge_fn=None, trim=None, trim_stops=None):
        steps = hooks * 8
        rows, tones, line = [], [], []
        for n in range(steps + 1):
            t = n / steps
            phase = (t * hooks) % 1.0 if n < steps else 0.0
            tooth = (1 - phase) ** 1.7 * height * (1 - 0.45 * t)
            at = back_fn(t) - 0.0018
            width = cover * ((edge_fn(t) if edge_fn else at + 0.04) - at) * (1 - 0.5 * t)
            half = thick * 0.5 * (1 - 0.35 * t) + 0.0008
            z = z0 + (z1 - z0) * t
            outer = at - tooth
            rows.append([(at + width, half * 0.45, z), (at + width * 0.8, half, z), (at, half * 0.95, z), (outer, half * 0.12, z - sweep * (tooth / height) * 0.5), (outer, -half * 0.12, z - sweep * (tooth / height) * 0.5), (at, -half * 0.95, z), (at + width * 0.8, -half, z), (at + width, -half * 0.45, z)])
            tones.append([self.mix(stops, v) for v in (0.15, 0.4, 0.3, 1.0, 1.0, 0.3, 0.4, 0.15)])
            line.append((at + width, half, z))
        self.grid(material, rows, tones)
        if trim:
            for sign in (1, -1):
                self.cord([(x, sign * y * 0.86, z) for x, y, z in line[::2]], 0.0011, trim, trim_stops)

    def cord(self, points, radius, material, stops, seg=6, taper=True):
        path = [Vector(p) for p in points]
        rows, tones = [], []
        for n, (point, _, side, normal) in enumerate(self.frames(path)):
            r = radius * (max(math.sin(n / (len(path) - 1) * math.pi), 0.12) ** 0.5 if taper else 1)
            rows.append([point + normal * math.cos(a) * r + side * math.sin(a) * r for a in (j / seg * math.tau for j in range(seg))])
            tones.append([self.mix(stops, 0.45 + 0.55 * abs(math.sin(j / seg * math.tau))) for j in range(seg)])
        self.grid(material, rows, tones)

    def scroll(self, start, size, material, stops, face=1, turn=1, radius=0.0011, y=0.01, curls=1.35, lean=0.0):
        path = []
        for n in range(31):
            t = n / 30
            angle = lean + turn * t * curls * math.tau
            r = size * (1 - t) ** 0.8 * 0.5
            path.append((start[0] + size * 0.5 * math.cos(lean) - r * math.cos(angle), face * y, start[1] + size * 0.5 * math.sin(lean) - r * math.sin(angle)))
        self.cord(path, radius, material, stops)

    def lathe(self, profile, material, stops, seg=28, oval=1.0, centre=(0, 0)):
        low, high = profile[0][1], profile[-1][1]
        peak = max(r for r, _ in profile)
        rows = [[(centre[0] + r * math.cos(j / seg * math.tau), centre[1] + r * oval * math.sin(j / seg * math.tau), z) for j in range(seg)] for r, z in profile]
        tones = [[self.mix(stops, 0.5 * (z - low) / max(high - low, 1e-6) + 0.5 * r / peak)] * seg for r, z in profile]
        self.grid(material, rows, tones)

    def wrap(self, z0, z1, radius, turns, width, material, stops, phase=0.0, taper=True, steps=90, oval=1.0, raise_=0.5):
        path = []
        for n in range(steps + 1):
            t = n / steps
            angle = phase + turns * math.tau * t
            path.append(Vector((math.cos(angle) * radius, math.sin(angle) * radius * oval, z0 + (z1 - z0) * t)))
        rows, tones = [], []
        for n, point in enumerate(path):
            t = n / steps
            tangent = (path[min(n + 1, steps)] - path[max(n - 1, 0)]).normalized()
            out = Vector((point.x, point.y / max(oval, 1e-3), 0)).normalized()
            across = tangent.cross(out).normalized()
            w = width * (max(math.sin(t * math.pi), 0.06) ** 0.4 if taper else 1.0)
            rows.append([point + across * math.cos(a) * w + out * math.sin(a) * w * raise_ for a in (j / 8 * math.tau for j in range(8))])
            tones.append([self.mix(stops, 0.3 + 0.7 * max(math.sin(j / 8 * math.tau), 0)) for j in range(8)])
        self.grid(material, rows, tones)

    def gem(self, centre, radius, material, stops, normal=(0, 1, 0), stretch=1.35, depth=0.62, sides=8):
        out = Vector(normal).normalized()
        long = Vector((0, 0, 1)) if abs(out.z) < 0.9 else Vector((1, 0, 0))
        across = out.cross(long).normalized()
        rows, tones = [], []
        for scale, height, shade in ((1.0, -0.35, 0.0), (1.0, 0.0, 0.35), (0.74, 0.62, 0.75), (0.42, 1.0, 1.0)):
            rows.append([Vector(centre) + across * math.cos(a) * radius * scale + long * math.sin(a) * radius * scale * stretch + out * height * radius * depth for a in ((j + 0.5) / sides * math.tau for j in range(sides))])
            tones.append([self.mix(stops, shade * (0.75 + 0.25 * math.sin(j * 2.4))) for j in range(sides)])
        self.grid(material, rows, tones)

    def setting(self, centre, radius, material, stops, normal=(0, 1, 0), stretch=1.35, wire=0.2, claws=4):
        out = Vector(normal).normalized()
        long = Vector((0, 0, 1)) if abs(out.z) < 0.9 else Vector((1, 0, 0))
        across = out.cross(long).normalized()
        ring = [Vector(centre) + across * math.cos(a) * radius * 1.12 + long * math.sin(a) * radius * 1.12 * stretch for a in (j / 24 * math.tau for j in range(25))]
        rows, tones = [], []
        for n, point in enumerate(ring):
            away = (point - Vector(centre)).normalized()
            rows.append([point + away * math.cos(a) * radius * wire + out * math.sin(a) * radius * wire for a in (j / 7 * math.tau for j in range(7))])
            tones.append([self.mix(stops, 0.35 + 0.65 * max(math.sin(j / 7 * math.tau), 0)) for j in range(7)])
        self.grid(material, rows, tones, caps=False)
        for c in range(claws):
            angle = (c + 0.5) / claws * math.tau
            rim = Vector(centre) + across * math.cos(angle) * radius * 1.12 + long * math.sin(angle) * radius * 1.12 * stretch
            inner = Vector(centre) + (rim - Vector(centre)) * 0.62 + out * radius * 0.62
            self.talon((rim - out * radius * 0.2, rim + out * radius * 0.42, inner), radius * 0.17, material, stops, steps=6, seg=6, up=tuple(across))

    def shader(self, name, metallic, roughness, emission=0.0, coat=0.0, wear=0.0, edge="#ffffff", grain=0.0):
        mat = bpy.data.materials.new(name)
        mat.use_nodes = True
        nodes, links = mat.node_tree.nodes, mat.node_tree.links
        surface = next(n for n in nodes if n.type == "BSDF_PRINCIPLED")
        tone = nodes.new("ShaderNodeVertexColor")
        tone.layer_name = "Tone"
        hidden = nodes.new("ShaderNodeAmbientOcclusion")
        hidden.inputs["Distance"].default_value = 0.012
        hidden.samples = 8
        ramp = nodes.new("ShaderNodeMapRange")
        ramp.inputs["From Min"].default_value = 0.25
        ramp.inputs["To Min"].default_value = 0.16
        links.new(hidden.outputs["AO"], ramp.inputs["Value"])
        shade = nodes.new("ShaderNodeMix")
        shade.data_type = "RGBA"
        shade.blend_type = "MULTIPLY"
        shade.inputs["Factor"].default_value = 0.8
        links.new(tone.outputs["Color"], shade.inputs["A"])
        links.new(ramp.outputs["Result"], shade.inputs["B"])
        colour = shade.outputs["Result"]
        if wear > 0:
            bevel = nodes.new("ShaderNodeBevel")
            bevel.inputs["Radius"].default_value = 0.0016
            bevel.samples = 6
            flat = nodes.new("ShaderNodeNewGeometry")
            dot = nodes.new("ShaderNodeVectorMath")
            dot.operation = "DOT_PRODUCT"
            links.new(bevel.outputs["Normal"], dot.inputs[0])
            links.new(flat.outputs["Normal"], dot.inputs[1])
            rim = nodes.new("ShaderNodeMapRange")
            rim.inputs["From Min"].default_value = 0.99
            rim.inputs["From Max"].default_value = 0.86
            rim.inputs["To Max"].default_value = wear
            links.new(dot.outputs["Value"], rim.inputs["Value"])
            bright = nodes.new("ShaderNodeMix")
            bright.data_type = "RGBA"
            bright.inputs["B"].default_value = (*self.linear(edge), 1)
            links.new(rim.outputs["Result"], bright.inputs["Factor"])
            links.new(colour, bright.inputs["A"])
            colour = bright.outputs["Result"]
        links.new(colour, surface.inputs["Base Color"])
        surface.inputs["Metallic"].default_value = metallic
        surface.inputs["Roughness"].default_value = roughness
        surface.inputs["Coat Weight"].default_value = coat
        if grain > 0:
            noise = nodes.new("ShaderNodeTexNoise")
            noise.inputs["Scale"].default_value = 260
            bump = nodes.new("ShaderNodeBump")
            bump.inputs["Strength"].default_value = grain
            bump.inputs["Distance"].default_value = 0.0006
            links.new(noise.outputs["Fac"], bump.inputs["Height"])
            links.new(bump.outputs["Normal"], surface.inputs["Normal"])
        if emission > 0:
            links.new(tone.outputs["Color"], surface.inputs["Emission Color"])
            surface.inputs["Emission Strength"].default_value = emission
        return mat

    def materials(self):
        made = {}
        for name, options in self.palette.items():
            made[name] = self.shader(name, **options)
        return made

    def build(self, name, materials, sharp=38):
        mesh = bpy.data.meshes.new(name)
        whole = bmesh.new()
        layer = whole.loops.layers.float_color.new("Tone")
        order = list(self.parts)
        for index, key in enumerate(order):
            part = self.parts[key]
            source = part.loops.layers.float_color["Tone"]
            link = {vert: whole.verts.new(vert.co) for vert in part.verts}
            for face in part.faces:
                copy = whole.faces.new([link[vert] for vert in face.verts])
                copy.smooth = True
                copy.material_index = index
                for old, new in zip(face.loops, copy.loops):
                    new[layer] = old[source]
            part.free()
        whole.to_mesh(mesh)
        whole.free()
        self.parts = {}
        for key in order:
            mesh.materials.append(materials[key])
        mesh.set_sharp_from_angle(angle=math.radians(sharp))
        item = bpy.data.objects.new(name, mesh)
        bpy.context.scene.collection.objects.link(item)
        return item

    def finish(self, sid, slot, materials, out_dir, ydr_dir="", bake=1024, samples=24, icons=False, sharp=38):
        import lib_weapon_craft as craft

        item = self.build(sid, materials, sharp)
        mesh = item.data
        work = bmesh.new()
        work.from_mesh(mesh)
        bmesh.ops.remove_doubles(work, verts=work.verts, dist=2e-5)
        bmesh.ops.triangulate(work, faces=work.faces)
        flat = [face for face in work.faces if face.calc_area() < 1e-10]
        bmesh.ops.delete(work, geom=flat, context="FACES")
        work.to_mesh(mesh)
        work.free()
        mesh.uv_layers.new(name="UVMap 0")
        self.lights([item], "#fff1dc", "#d9dcf2", "#14161c", Vector((0.35, -1, 0.12)), power=0.55)
        self.lights([item], "#fff1dc", "#d9dcf2", "#14161c", Vector((-0.35, 1, 0.12)), power=0.55)
        bpy.context.scene.render.engine = "CYCLES"
        bpy.context.scene.cycles.use_denoising = False
        bpy.context.scene.collection.objects.unlink(item)
        paint = mesh.color_attributes.new(name="Color 1", type="BYTE_COLOR", domain="CORNER")
        paint.data.foreach_set("color", [1.0] * (len(paint.data) * 4))
        if slot == "kill_prop":
            return craft.finish_kill_prop(None, materials, sid, out_dir, ydr_dir=ydr_dir, bake=bake, samples=samples, pbr=True, prepared=item)
        return craft.finish_weapon(None, materials, sid, slot, out_dir, ydr_dir=ydr_dir, bake=bake, samples=samples, icons=icons, pbr=True, prepared=item)

    def tris(self, item):
        return sum(len(face.vertices) - 2 for face in item.data.polygons)

    def lights(self, items, key, rim, back, direction, power=1.0):
        world = bpy.data.worlds.new("Studio")
        world.use_nodes = True
        nodes, links = world.node_tree.nodes, world.node_tree.links
        where = nodes.new("ShaderNodeTexCoord")
        bands = nodes.new("ShaderNodeTexWave")
        bands.inputs["Scale"].default_value = 0.55
        bands.inputs["Distortion"].default_value = 2.2
        glow = nodes.new("ShaderNodeValToRGB")
        glow.color_ramp.elements[0].position = 0.42
        glow.color_ramp.elements[0].color = (*self.linear(back), 1)
        glow.color_ramp.elements[1].position = 0.95
        glow.color_ramp.elements[1].color = (0.62, 0.58, 0.54, 1)
        seen = nodes.new("ShaderNodeLightPath")
        pick = nodes.new("ShaderNodeMix")
        pick.data_type = "RGBA"
        pick.inputs["B"].default_value = (*self.linear(back), 1)
        links.new(where.outputs["Generated"], bands.inputs["Vector"])
        links.new(bands.outputs["Fac"], glow.inputs["Fac"])
        links.new(seen.outputs["Is Camera Ray"], pick.inputs["Factor"])
        links.new(glow.outputs["Color"], pick.inputs["A"])
        links.new(pick.outputs["Result"], world.node_tree.nodes["Background"].inputs[0])
        bpy.context.scene.world = world
        corners = [item.matrix_world @ Vector(c) for item in items for c in item.bound_box]
        centre = sum(corners, Vector()) / len(corners)
        turn = (-direction).to_track_quat("-Z", "Y")
        right, up = turn @ Vector((1, 0, 0)), turn @ Vector((0, 1, 0))
        xs = [(c - centre).dot(right) for c in corners]
        ys = [(c - centre).dot(up) for c in corners]
        reach = max(max(c.length for c in (corner - centre for corner in corners)), 0.05)
        for offset, energy, colour, width in (((-1.1, 1.2, 1.1), 26, key, 0.9), ((1.5, 0.3, -0.5), 30, rim, 0.35), ((-1.5, -0.2, -0.6), 14, rim, 0.3), ((0.2, -1.2, 1.2), 7, key, 1.4)):
            lamp = bpy.data.lights.new("Area", "AREA")
            lamp.size = width * reach * 2
            lamp.energy = energy * power * reach * reach * 4
            lamp.color = self.linear(colour)
            light = bpy.data.objects.new("Area", lamp)
            light.location = centre + (right * offset[0] + up * offset[1] + direction * offset[2]) * reach * 1.7
            light.rotation_euler = (centre - light.location).to_track_quat("-Z", "Y").to_euler()
            bpy.context.scene.collection.objects.link(light)
        return centre, right, up, xs, ys, reach, turn

    def studio(self, path, items, size=(1600, 1000), samples=40, view=(0.35, -1, 0.12), key="#fff1dc", rim="#7fb4ff", back="#14161c", zoom=1.08, transparent=False):
        scene = bpy.context.scene
        scene.render.engine = "CYCLES"
        scene.cycles.samples = samples
        scene.cycles.use_denoising = True
        scene.render.film_transparent = transparent or scene.render.film_transparent
        scene.render.resolution_x, scene.render.resolution_y = size
        scene.view_settings.view_transform = "Standard"
        scene.view_settings.look = "Medium High Contrast"
        direction = Vector(view).normalized()
        centre, right, up, xs, ys, reach, turn = self.lights(items, key, rim, back, direction)
        camera = bpy.data.objects.new("Camera", bpy.data.cameras.new("Camera"))
        camera.data.type = "ORTHO"
        camera.data.ortho_scale = max(max(xs) - min(xs), (max(ys) - min(ys)) * size[0] / size[1]) * zoom
        camera.location = centre + direction * reach * 6 + right * (max(xs) + min(xs)) / 2 + up * (max(ys) + min(ys)) / 2
        camera.rotation_euler = turn.to_euler()
        scene.collection.objects.link(camera)
        scene.camera = camera
        scene.render.filepath = os.path.abspath(path)
        bpy.ops.render.render(write_still=True)
