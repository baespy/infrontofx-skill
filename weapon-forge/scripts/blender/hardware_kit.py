import math
import os

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector


class HardwareKit:
    def __init__(self, work):
        self.work = work
        self.scale = 0.001
        self.mats = {}
        self.colours = {}
        os.makedirs(work, exist_ok=True)

    def linear(self, value):
        text = value.lstrip("#")
        channels = [int(text[i:i + 2], 16) / 255 for i in (0, 2, 4)]
        return tuple(c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in channels) + (1,)

    def link(self, item):
        bpy.context.scene.collection.objects.link(item)
        return item

    def decal(self, name, size, items):
        scene = bpy.data.scenes.new("decal")
        width, height = size
        for item in items:
            if "text" in item:
                data = bpy.data.curves.new("text", "FONT")
                data.body = item["text"]
                data.size = item["size"]
                data.space_character = item.get("track", 1.0)
                if item.get("font"):
                    data.font = bpy.data.fonts.load(item["font"], check_existing=True)
            elif "poly" in item:
                data = bpy.data.meshes.new("shape")
                data.from_pydata([(x, y, 0) for x, y in item["poly"]], [], [tuple(range(len(item["poly"])))])
            else:
                x0, y0, x1, y1 = item["box"]
                data = bpy.data.meshes.new("box")
                data.from_pydata([(0, 0, 0), (x1 - x0, 0, 0), (x1 - x0, y1 - y0, 0), (0, y1 - y0, 0)], [], [(0, 1, 2, 3)])
            shade = bpy.data.materials.new("ink")
            shade.use_nodes = True
            nodes = shade.node_tree.nodes
            nodes.clear()
            glow = nodes.new("ShaderNodeEmission")
            glow.inputs[0].default_value = self.linear(item["color"])
            shade.node_tree.links.new(glow.outputs[0], nodes.new("ShaderNodeOutputMaterial").inputs[0])
            data.materials.append(shade)
            piece = bpy.data.objects.new("ink", data)
            place = item["at"] if "text" in item else item["box"][:2] if "box" in item else (0, 0)
            piece.location = (*place, item.get("over", 0))
            scene.collection.objects.link(piece)
        camera = bpy.data.objects.new("camera", bpy.data.cameras.new("camera"))
        camera.data.type = "ORTHO"
        camera.data.ortho_scale = max(width, height)
        camera.data.clip_end = 100
        camera.location = (width / 2, height / 2, 10)
        scene.collection.objects.link(camera)
        scene.camera = camera
        scene.render.engine = "CYCLES"
        scene.cycles.samples = 16
        scene.cycles.use_denoising = False
        scene.render.film_transparent = True
        scene.render.image_settings.color_mode = "RGBA"
        scene.view_settings.view_transform = "Standard"
        scene.render.resolution_x, scene.render.resolution_y = width, height
        front = os.path.join(self.work, name + ".png")
        scene.render.filepath = front
        bpy.ops.render.render(write_still=True, scene=scene.name)
        bpy.data.scenes.remove(scene)
        image = bpy.data.images.load(front)
        pixels = np.empty(width * height * 4, dtype=np.float32)
        image.pixels.foreach_get(pixels)
        pixels = pixels.reshape(height, width, 4)
        used = np.where(pixels[..., 3].max(axis=0) > 0.01)[0]
        back = np.zeros_like(pixels)
        back[:, used[0]:used[-1] + 1] = pixels[:, used[0]:used[-1] + 1][:, ::-1]
        mirrored = bpy.data.images.new(name + "_back", width, height, alpha=True)
        mirrored.pixels.foreach_set(back.ravel())
        mirrored.filepath_raw = os.path.join(self.work, name + "_back.png")
        mirrored.file_format = "PNG"
        mirrored.save()
        return name

    def material(self, name, colour, metallic=0.0, roughness=0.5, coat=0.0, grain=0.0, brush=0.0, decal=None, ramp=None, glow=0.0, skin=0.0):
        made = bpy.data.materials.new(name)
        made.use_nodes = True
        nodes, links = made.node_tree.nodes, made.node_tree.links
        base = next(n for n in nodes if n.type == "BSDF_PRINCIPLED")
        base.inputs["Base Color"].default_value = self.linear(colour)
        base.inputs["Metallic"].default_value = metallic
        base.inputs["Roughness"].default_value = roughness
        base.inputs["Coat Weight"].default_value = coat
        if skin:
            base.inputs["Subsurface Weight"].default_value = skin
            base.inputs["Subsurface Radius"].default_value = (0.004, 0.002, 0.0015)
        where = nodes.new("ShaderNodeTexCoord")
        tint = None
        if grain or brush:
            stretch = nodes.new("ShaderNodeMapping")
            stretch.inputs["Scale"].default_value = (60, 1, 2200) if brush else (1, 1, 1)
            noise = nodes.new("ShaderNodeTexNoise")
            noise.inputs["Scale"].default_value = 1 if brush else 2600
            noise.inputs["Detail"].default_value = 4
            bump = nodes.new("ShaderNodeBump")
            bump.inputs["Strength"].default_value = brush or grain
            bump.inputs["Distance"].default_value = 0.0002
            links.new(where.outputs["Object"], stretch.inputs[0])
            links.new(stretch.outputs[0], noise.inputs["Vector"])
            links.new(noise.outputs[0], bump.inputs["Height"])
            links.new(bump.outputs[0], base.inputs["Normal"])
        if ramp:
            axis, start, end, stops = ramp
            split = nodes.new("ShaderNodeSeparateXYZ")
            span = nodes.new("ShaderNodeMapRange")
            span.inputs[1].default_value, span.inputs[2].default_value = start * self.scale, end * self.scale
            blend = nodes.new("ShaderNodeValToRGB")
            while len(blend.color_ramp.elements) < len(stops):
                blend.color_ramp.elements.new(0.5)
            for mark, (place, shade) in zip(blend.color_ramp.elements, stops):
                mark.position = place
                mark.color = self.linear(shade)
            links.new(where.outputs["Object"], split.inputs[0])
            links.new(split.outputs[axis], span.inputs[0])
            links.new(span.outputs[0], blend.inputs[0])
            tint = blend.outputs[0]
        if decal:
            tint = self.print_decal(nodes, links, where, base, decal, colour, metallic, tint)
        if tint:
            links.new(tint, base.inputs["Base Color"])
        if glow:
            base.inputs["Emission Strength"].default_value = glow
            base.inputs["Emission Color"].default_value = self.linear(colour)
            if tint:
                links.new(tint, base.inputs["Emission Color"])
        self.mats[name] = made
        self.colours[name] = colour
        return made

    def print_decal(self, nodes, links, where, base, decal, colour, metallic, under):
        name, z0, length, x_low, x_high = decal
        split = nodes.new("ShaderNodeSeparateXYZ")
        join = nodes.new("ShaderNodeCombineXYZ")
        links.new(where.outputs["Object"], split.inputs[0])
        for axis, start, end, slot in (("Z", z0, z0 + length, 0), ("X", x_low, x_high, 1)):
            span = nodes.new("ShaderNodeMapRange")
            span.clamp = False
            span.inputs[1].default_value, span.inputs[2].default_value = start * self.scale, end * self.scale
            links.new(split.outputs[axis], span.inputs[0])
            links.new(span.outputs[0], join.inputs[slot])
        side = nodes.new("ShaderNodeMath")
        side.operation = "GREATER_THAN"
        side.inputs[1].default_value = 0
        links.new(split.outputs["Y"], side.inputs[0])
        faces = []
        for ending in ("", "_back"):
            picture = nodes.new("ShaderNodeTexImage")
            picture.image = bpy.data.images.load(os.path.join(self.work, name + ending + ".png"), check_existing=True)
            picture.extension = "CLIP"
            links.new(join.outputs[0], picture.inputs[0])
            faces.append(picture)
        ink = nodes.new("ShaderNodeMix")
        ink.data_type = "RGBA"
        mask = nodes.new("ShaderNodeMix")
        for mixer, first, output in ((ink, 6, 0), (mask, 2, 1)):
            links.new(side.outputs[0], mixer.inputs[0])
            links.new(faces[0].outputs[output], mixer.inputs[first])
            links.new(faces[1].outputs[output], mixer.inputs[first + 1])
        over = nodes.new("ShaderNodeMix")
        over.data_type = "RGBA"
        over.inputs[6].default_value = self.linear(colour)
        if under:
            links.new(under, over.inputs[6])
        links.new(ink.outputs[2], over.inputs[7])
        links.new(mask.outputs[0], over.inputs[0])
        dull = nodes.new("ShaderNodeMath")
        dull.operation = "MULTIPLY_ADD"
        dull.inputs[1].default_value = -metallic
        dull.inputs[2].default_value = metallic
        links.new(mask.outputs[0], dull.inputs[0])
        links.new(dull.outputs[0], base.inputs["Metallic"])
        return over.outputs[2]

    def item(self, name, work, *materials):
        mesh = bpy.data.meshes.new(name)
        work.to_mesh(mesh)
        work.free()
        for material in materials:
            mesh.materials.append(self.mats[material])
        return self.link(bpy.data.objects.new(name, mesh))

    def prism(self, points, y0, y1):
        s = self.scale
        y0, y1 = sorted((y0, y1))
        work = bmesh.new()
        rows = [[work.verts.new((x * s, y * s, z * s)) for x, z in points] for y in (y0, y1)]
        work.faces.new(rows[0])
        work.faces.new(rows[1][::-1])
        count = len(points)
        for i in range(count):
            j = (i + 1) % count
            work.faces.new((rows[0][i], rows[1][i], rows[1][j], rows[0][j]))
        bmesh.ops.recalc_face_normals(work, faces=work.faces)
        return work

    def disc(self, x, z, radius, count=32):
        return [(x + radius * math.cos(i / count * math.tau), z + radius * math.sin(i / count * math.tau)) for i in range(count)]

    def rounded(self, points, radii, steps=8):
        out = []
        count = len(points)
        radii = radii if isinstance(radii, (list, tuple)) else [radii] * count
        for i, (point, radius) in enumerate(zip(points, radii)):
            here = Vector(point)
            before, after = Vector(points[i - 1]) - here, Vector(points[(i + 1) % count]) - here
            if radius <= 0:
                out.append(tuple(here))
                continue
            reach = min(radius / math.tan(before.angle(after) / 2), before.length * 0.49, after.length * 0.49)
            a, b = here + before.normalized() * reach, here + after.normalized() * reach
            for step in range(steps + 1):
                t = step / steps
                out.append(tuple(a * (1 - t) ** 2 + here * 2 * t * (1 - t) + b * t * t))
        return out

    def pill(self, x, z, length, width, steps=12):
        out = []
        for side in (1, -1):
            for i in range(steps + 1):
                a = math.radians(-90 + 180 * i / steps)
                out.append((x + width / 2 * math.sin(a) * side, z + side * (length / 2 - width / 2) + side * width / 2 * math.cos(a)))
        return out

    def finish(self, item, cuts=(), bevel=0.35, segments=2, angle=28, weighted=False):
        for i, cut in enumerate(cuts):
            step = item.modifiers.new(f"cut{i}", "BOOLEAN")
            step.object, step.operation, step.solver = cut, "DIFFERENCE", "EXACT"
            cut.hide_render = True
        if bevel:
            step = item.modifiers.new("bevel", "BEVEL")
            step.width, step.segments = bevel * self.scale, segments
            step.limit_method = "WEIGHT" if weighted else "ANGLE"
            step.angle_limit = math.radians(angle)
            step.harden_normals = True
            step.miter_outer = "MITER_ARC"
        for face in item.data.polygons:
            face.use_smooth = True
        item.data.set_sharp_from_angle(angle=math.radians(angle))
        item.modifiers.new("normals", "WEIGHTED_NORMAL").keep_sharp = True
        return item

    def blade(self, outline, half, grinds, plate, ground, slots=(), jimping=(), edge=0.35):
        s = self.scale
        work = self.prism(outline, -half, half)
        for g0, g1, e0, e1 in grinds:
            for side in (1, -1):
                a, b, c = (Vector((p[0], side * y, p[1])) * s for p, y in ((g0, half), (g1, half), (e0, edge)))
                normal = (b - a).cross(c - a).normalized()
                normal = -normal if normal.y * side < 0 else normal
                cut = bmesh.ops.bisect_plane(work, geom=work.verts[:] + work.edges[:] + work.faces[:], plane_co=a, plane_no=normal, clear_outer=True)
                rim = [x for x in cut["geom_cut"] if isinstance(x, bmesh.types.BMEdge)]
                for face in bmesh.ops.contextual_create(work, geom=rim)["faces"]:
                    face.material_index = 1
        bmesh.ops.recalc_face_normals(work, faces=work.faces)
        weight = work.edges.layers.float.new("bevel_weight_edge")
        for line in work.edges:
            flat = all(abs(v.co.y) > half * 0.9 * s for v in line.verts)
            line[weight] = 1.0 if flat and len(line.link_faces) == 2 and line.calc_face_angle(0) > 0.6 else 0.0
        item = self.item("blade", work, plate, ground)
        cuts = [self.item("cut", self.prism(self.pill(*slot), -9, 9), plate) for slot in slots]
        cuts += [self.item("cut", self.prism([(x - 1.6, z - 0.8), (x + 1.6, z - 0.8), (x + 1.6, z + 0.8), (x - 1.6, z + 0.8)], -9, 9), plate) for x, z in jimping]
        return self.finish(item, cuts, 0.25, 2, 20, weighted=True)

    def curved_blade(self, z0, z1, back, edge, half, plate, ground, shoulder=0.68, rows=44, lip=0.4, tip=0.06):
        s = self.scale
        work = bmesh.new()
        rings = []
        for i in range(rows + 1):
            t = i / rows
            a, b = back(t), max(edge(t), back(t) + 1.2)
            z = (z0 + (z1 - z0) * t) * s
            thin = half * min(1.0, 0.25 + (1 - t) / tip * 0.75)
            middle = a + (b - a) * shoulder
            low = min(lip, thin)
            rings.append([work.verts.new((x * s, y * s, z)) for x, y in ((a, -thin), (middle, -thin), (b, -low), (b, low), (middle, thin), (a, thin))])
        for one, two in zip(rings, rings[1:]):
            for j in range(6):
                face = work.faces.new((one[j], one[(j + 1) % 6], two[(j + 1) % 6], two[j]))
                face.material_index = 1 if j in (1, 2, 3) else 0
        work.faces.new(rings[0][::-1])
        work.faces.new(rings[-1])
        bmesh.ops.recalc_face_normals(work, faces=work.faces)
        weight = work.edges.layers.float.new("bevel_weight_edge")
        for one, two in zip(rings, rings[1:]):
            for j in (0, 5):
                work.edges.get((one[j], two[j]))[weight] = 1.0
        return self.finish(self.item("blade", work, plate, ground), (), 0.5, 2, 20, weighted=True)

    def handle(self, half, tang, tang_radii, scale, scale_radii, hole, screws, grooves, thick, screw, frame, liner, grip, bolt):
        cut = self.item("cut", self.prism(self.disc(*hole, 28), -20, 20), frame)
        self.finish(self.item("tang", self.prism(self.rounded(tang, tang_radii), -half - 1.1, half + 1.1), frame), [cut], 0.5)
        for side in (1, -1):
            span = lambda a, b: (side * (half + a), side * (half + b))
            wide = [(x * 1.045, z * 1.012) for x, z in scale]
            self.finish(self.item("liner", self.prism(self.rounded(wide, scale_radii), *span(1.1, 2.3)), liner), (), 0.2)
            cuts = [self.item("cut", self.prism([(-20, z - 5.2), (-20, z - 3.1), (20, z + 5.2), (20, z + 3.1)], *span(thick - 1.2, 20)), grip) for z in grooves]
            cuts += [self.item("cut", self.prism(self.disc(x, z, screw + 0.7), *span(thick - 3.1, 20)), grip) for x, z in screws]
            pad = self.item("grip", self.prism(self.rounded(scale, scale_radii), *span(2.3, thick)), grip)
            soft = pad.modifiers.new("soft", "BEVEL")
            soft.width, soft.segments = min(2.6, (thick - 2.3) * 0.42) * self.scale, 4
            soft.limit_method, soft.angle_limit = "ANGLE", math.radians(60)
            self.finish(pad, cuts, 0.28, 2, 30)
            for x, z in screws:
                k = screw / 3.9
                star = []
                for i in range(24):
                    r = (1.9 if i % 4 < 2 else 1.35) * k
                    star.append((x + r * math.cos(i / 24 * math.tau + 0.3), z + r * math.sin(i / 24 * math.tau + 0.3)))
                socket = self.item("cut", self.prism(star, *span(thick - 1.8, 20)), bolt)
                self.finish(self.item("screw", self.prism(self.disc(x, z, screw), *span(max(thick - 4.4, 3.36), thick - 1.1)), bolt), [socket], 0.25)

    def loop(self, x, z0, z1, y, radius, material, count=40, sides=10):
        s = self.scale
        half = (z0 - z1) / 2
        work = bmesh.new()
        rows = []
        for i in range(count):
            a = i / count * math.tau
            c, n = math.cos(a), math.sin(a)
            centre = (y * math.copysign(abs(c) ** 0.62, c), (z0 + z1) / 2 + half * math.copysign(abs(n) ** 0.62, n))
            out = Vector((0, c / y, n / half)).normalized()
            rows.append([work.verts.new(((x + radius * math.sin(q)) * s, (centre[0] + out.y * radius * math.cos(q)) * s, (centre[1] + out.z * radius * math.cos(q)) * s)) for q in (k / sides * math.tau for k in range(sides))])
        self.skin(work, rows, True)
        return self.finish(self.item("loop", work, material), (), 0)

    def skin(self, work, rows, ring=False):
        sides = len(rows[0])
        for i in range(len(rows) if ring else len(rows) - 1):
            a, b = rows[i], rows[(i + 1) % len(rows)]
            for j in range(sides):
                work.faces.new((a[j], a[(j + 1) % sides], b[(j + 1) % sides], b[j]))
        bmesh.ops.recalc_face_normals(work, faces=work.faces)

    def circle(self, work, radius, z, sides):
        s = self.scale
        return [work.verts.new((radius * s * math.cos(i / sides * math.tau), radius * s * math.sin(i / sides * math.tau), z * s)) for i in range(sides)]

    def lathe(self, profile, *materials, sides=48, bevel=0.5, cuts=(), split=None, segments=2):
        work = bmesh.new()
        rows = [self.circle(work, radius, z, sides) for radius, z in profile]
        self.skin(work, rows)
        work.faces.new(rows[0][::-1])
        work.faces.new(rows[-1])
        bmesh.ops.recalc_face_normals(work, faces=work.faces)
        if split:
            height, slope = split
            centre, normal = Vector((0, 0, height * self.scale)), Vector((slope, 0, -1)).normalized()
            bmesh.ops.bisect_plane(work, geom=work.verts[:] + work.edges[:] + work.faces[:], plane_co=centre, plane_no=normal)
            for face in work.faces:
                face.material_index = 1 if (face.calc_center_median() - centre).dot(normal) < 0 else 0
        return self.finish(self.item("lathe", work, *materials), cuts, bevel, segments, 30)

    def groove(self, z, width, inner, outer, tilt, material, sides=37):
        work = bmesh.new()
        rows = [self.circle(work, radius, height, sides) for radius, height in ((inner, -width / 2), (outer, -width / 2), (outer, width / 2), (inner, width / 2))]
        self.skin(work, rows, True)
        made = self.item("cut", work, material)
        made.rotation_euler = (0, tilt, 0)
        made.location = (0, 0, z * self.scale)
        return made

    def soft(self, name, balls, material, voxel=1.0, smooth=6, tris=0, move=None):
        s = self.scale
        work = bmesh.new()
        for centre, radii, *turn in balls:
            radii = radii if isinstance(radii, (list, tuple)) else (radii,) * 3
            spin = Matrix.Rotation(math.radians(turn[0]), 4, turn[1]) if turn else Matrix.Identity(4)
            place = Matrix.Translation(Vector(centre) * s) @ spin @ Matrix.Diagonal((*[r * s for r in radii], 1))
            bmesh.ops.create_icosphere(work, subdivisions=4, radius=1, matrix=place)
        item = self.item(name, work, material)
        merge = item.modifiers.new("merge", "REMESH")
        merge.mode, merge.voxel_size, merge.use_smooth_shade = "VOXEL", voxel * s, True
        relax = item.modifiers.new("relax", "SMOOTH")
        relax.factor, relax.iterations = 0.5, smooth
        if tris:
            bpy.context.view_layer.update()
            seen = item.evaluated_get(bpy.context.evaluated_depsgraph_get())
            count = sum(len(face.vertices) - 2 for face in seen.data.polygons)
            less = item.modifiers.new("less", "DECIMATE")
            less.ratio = min(1.0, tris / max(count, 1))
        if move:
            item.matrix_world = move
        return item

    def tube(self, points, radius, material, sides=12, steps=8, taper=None):
        s = self.scale
        path = []
        ends = [points[0]] + list(points) + [points[-1]]
        for i in range(1, len(ends) - 2):
            p0, p1, p2, p3 = (Vector(p) for p in ends[i - 1:i + 3])
            for step in range(steps):
                t = step / steps
                path.append(0.5 * (2 * p1 + (p2 - p0) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t * t + (3 * p1 - p0 - 3 * p2 + p3) * t ** 3))
        path.append(Vector(points[-1]))
        work = bmesh.new()
        rows, up = [], Vector((0.13, 0.97, 0.21))
        for i, here in enumerate(path):
            along = (path[min(i + 1, len(path) - 1)] - path[max(i - 1, 0)]).normalized()
            side = along.cross(up).normalized()
            up = side.cross(along).normalized()
            size = radius * (taper(i / (len(path) - 1)) if taper else 1)
            rows.append([work.verts.new((here + (side * math.cos(q) + up * math.sin(q)) * size) * s) for q in (k / sides * math.tau for k in range(sides))])
        self.skin(work, rows)
        work.faces.new(rows[0][::-1])
        work.faces.new(rows[-1])
        bmesh.ops.recalc_face_normals(work, faces=work.faces)
        return self.finish(self.item("tube", work, material), (), 0, angle=50)

    def join(self, name):
        parts = [o for o in bpy.context.scene.objects if o.type == "MESH"]
        cuts = [o for o in parts if o.hide_render]
        shown = [o for o in parts if not o.hide_render]
        bpy.ops.object.select_all(action="DESELECT")
        for part in shown:
            part.select_set(True)
        bpy.context.view_layer.objects.active = shown[0]
        bpy.ops.object.convert(target="MESH")
        for cut in cuts:
            bpy.data.objects.remove(cut)
        bpy.ops.object.join()
        item = bpy.context.view_layer.objects.active
        bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
        item.name = name
        return item

    def tris(self, item):
        return sum(len(face.vertices) - 2 for face in item.data.polygons)

    def lamp(self, place, size, power, colour="#ffffff"):
        data = bpy.data.lights.new("lamp", "AREA")
        data.shape = "RECTANGLE"
        data.size, data.size_y = size
        data.energy = power
        data.color = self.linear(colour)[:3]
        item = self.link(bpy.data.objects.new("lamp", data))
        item.location = place
        item.rotation_euler = (-Vector(place)).to_track_quat("-Z", "Y").to_euler()

    def shop(self, path, items, floor="#c9c6c0", span=None, size=(1600, 937), samples=24, view=(0.08, -1, -0.26), depth=0.036, contrast=True, power=1.0):
        scene = bpy.context.scene
        bpy.context.view_layer.update()
        corners = [item.matrix_world @ Vector(c) for item in items for c in item.bound_box]
        low = Vector([min(c[i] for c in corners) for i in range(3)])
        high = Vector([max(c[i] for c in corners) for i in range(3)])
        middle = (low + high) / 2
        span = span or max(high.x - low.x, (high.z - low.z) * size[0] / size[1]) * 1.16
        k = span / 0.55
        self.material("floor", floor, roughness=0.62)
        work = bmesh.new()
        bmesh.ops.create_grid(work, size=6)
        ground = self.item("floor", work, "floor")
        ground.rotation_euler = (math.pi / 2, 0, 0)
        ground.location = (0, high.y + depth * 0.4, 0)
        world = bpy.data.worlds.new("shop")
        world.use_nodes = True
        world.node_tree.nodes["Background"].inputs[0].default_value = (0.75, 0.78, 0.82, 1)
        world.node_tree.nodes["Background"].inputs[1].default_value = 0.16 * power
        scene.world = world
        for place, area, watts, colour in (((-0.65, -0.70, 0.80), (0.5, 0.8), 19, "#fff2e0"), ((0.80, -0.50, 0.45), (0.10, 1.0), 7, "#e8f0ff"), ((0.18, -1.05, 0.62), (0.10, 0.42), 5.5, "#ffffff"), ((-0.25, -0.9, -0.75), (0.5, 0.12), 2.5, "#dfe9ff")):
            self.lamp(Vector(place) * k, (area[0] * k, area[1] * k), watts * power * k * k, colour)
        camera = self.link(bpy.data.objects.new("camera", bpy.data.cameras.new("camera")))
        camera.data.lens = 85
        away = Vector(view).normalized() * span * 85 / 36
        camera.location = middle + away
        camera.rotation_euler = (-away).to_track_quat("-Z", "Y").to_euler()
        scene.camera = camera
        scene.render.engine = "CYCLES"
        scene.cycles.samples = samples
        scene.cycles.use_denoising = True
        scene.view_settings.view_transform = "AgX" if contrast else "Standard"
        if contrast:
            scene.view_settings.look = "AgX - Medium High Contrast"
            scene.view_settings.exposure = 0.15
        scene.render.resolution_x, scene.render.resolution_y = size
        scene.render.filepath = path
        bpy.ops.render.render(write_still=True)

    def game(self, item, sid, slot, out, stream="", bake=1024, samples=16, power=0.5):
        import lib_weapon_craft as craft
        from ornate_kit import OrnateKit

        mesh = item.data
        work = bmesh.new()
        work.from_mesh(mesh)
        bmesh.ops.remove_doubles(work, verts=work.verts, dist=2e-5)
        bmesh.ops.triangulate(work, faces=work.faces)
        bmesh.ops.delete(work, geom=[f for f in work.faces if f.calc_area() < 1e-10], context="FACES")
        work.to_mesh(mesh)
        work.free()
        while mesh.uv_layers:
            mesh.uv_layers.remove(mesh.uv_layers[0])
        mesh.uv_layers.new(name="UVMap 0")
        for name in [a.name for a in mesh.color_attributes]:
            mesh.color_attributes.remove(mesh.color_attributes[name])
        lights = OrnateKit({})
        for side in (-1, 1):
            lights.lights([item], "#ffffff", "#eef2ff", "#2a2d33", Vector((0.35 * -side, side, 0.12)), power=power)
        scene = bpy.context.scene
        scene.render.engine = "CYCLES"
        scene.cycles.use_denoising = False
        for material in mesh.materials:
            base = next((n for n in material.node_tree.nodes if n.type == "BSDF_PRINCIPLED"), None)
            if base and not base.inputs["Metallic"].is_linked and base.inputs["Metallic"].default_value > 0.45:
                base.inputs["Metallic"].default_value = 0.45
        scene.collection.objects.unlink(item)
        paint = mesh.color_attributes.new(name="Color 1", type="BYTE_COLOR", domain="CORNER")
        paint.data.foreach_set("color", [1.0] * (len(paint.data) * 4))
        return craft.finish_weapon(None, list(mesh.materials), sid, slot, out, ydr_dir=stream, bake=bake, samples=samples, pbr=True, prepared=item)
