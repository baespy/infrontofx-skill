"""weapon-forge: render original 3D ice or crystal sprites as transparent PNG cells for ptfx sheets.

Headless (Blender 4.2.3 and 5.x, Cycles CPU, one process):
  blender -b --factory-startup -t 10 --python-exit-code 1 -P render_crystal_sprites.py -- --out DIR --prefix glacia_ice
      [--crystals 8] [--shards 8] [--size 256] [--samples 64] [--tint "#bdeeff"] [--deep "#1486d6"] [--seed 7] [--gain 1,1,1]
      [--preview contact.png]

Writes DIR/<prefix>_crystal_<n>.png (upright clusters of faceted prisms, base at the bottom) and
DIR/<prefix>_shard_<n>.png (thin irregular slivers, long axis vertical). Refractive glass with an internal glow,
flat facets, studio softboxes, then up to three star glints on the brightest facets. Use the cells in a design sheet
as { "shape": "image", "file": "..." } entries, blend normal, align velocity so the long axis follows the flight.
Prints one line "@@CRYSTALS {json}" and exits 1 on failure.
"""

import argparse
import json
import math
import os
import random
import sys

import bmesh
import bpy
import numpy as np
from mathutils import Euler, Vector

MARK = "@@CRYSTALS "


class CrystalSprites:
    def __init__(self, out, prefix, size, samples, tint, deep, seed, gain=(1.0, 1.0, 1.0)):
        self.out = out
        self.prefix = prefix
        self.size = size
        self.samples = samples
        self.tint = tint
        self.deep = deep
        self.gain = tuple(gain)
        self.rng = random.Random(seed)
        self.written = []

    def linear(self, hex_color):
        text = hex_color.strip().lstrip("#")
        values = [int(text[i:i + 2], 16) / 255.0 for i in (0, 2, 4)]
        return [c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in values]

    def reset(self):
        bpy.ops.wm.read_factory_settings(use_empty=True)
        scene = bpy.context.scene
        scene.render.engine = "CYCLES"
        scene.cycles.device = "CPU"
        scene.cycles.samples = self.samples
        scene.cycles.use_denoising = True
        scene.cycles.max_bounces = 12
        scene.cycles.transmission_bounces = 10
        scene.cycles.glossy_bounces = 6
        scene.cycles.caustics_reflective = False
        scene.cycles.caustics_refractive = False
        scene.render.film_transparent = True
        scene.render.resolution_x = self.size
        scene.render.resolution_y = self.size
        scene.render.resolution_percentage = 100
        scene.render.image_settings.file_format = "PNG"
        scene.render.image_settings.color_mode = "RGBA"
        scene.render.image_settings.color_depth = "8"
        scene.view_settings.view_transform = "Standard"
        scene.view_settings.look = "None"
        scene.render.threads_mode = "FIXED"
        scene.render.threads = 10
        return scene

    def build_world(self, scene):
        world = bpy.data.worlds.new("CrystalWorld")
        scene.world = world
        world.use_nodes = True
        nodes = world.node_tree.nodes
        links = world.node_tree.links
        nodes.clear()
        coord = nodes.new("ShaderNodeTexCoord")
        mapping = nodes.new("ShaderNodeMapping")
        gradient = nodes.new("ShaderNodeTexGradient")
        ramp = nodes.new("ShaderNodeValToRGB")
        background = nodes.new("ShaderNodeBackground")
        output = nodes.new("ShaderNodeOutputWorld")
        mapping.inputs["Rotation"].default_value = (0.0, math.radians(-90.0), 0.0)
        gradient.gradient_type = "LINEAR"
        deep = self.linear(self.deep)
        tint = self.linear(self.tint)
        ramp.color_ramp.elements[0].position = 0.15
        ramp.color_ramp.elements[0].color = (deep[0] * 0.5, deep[1] * 0.6, deep[2] * 0.8, 1.0)
        ramp.color_ramp.elements[1].position = 0.95
        ramp.color_ramp.elements[1].color = (min(1.0, tint[0] * 2.6), min(1.0, tint[1] * 2.6), min(1.0, tint[2] * 2.6), 1.0)
        background.inputs["Strength"].default_value = 1.5
        links.new(coord.outputs["Generated"], mapping.inputs["Vector"])
        links.new(mapping.outputs["Vector"], gradient.inputs["Vector"])
        links.new(gradient.outputs["Fac"], ramp.inputs["Fac"])
        links.new(ramp.outputs["Color"], background.inputs["Color"])
        links.new(background.outputs["Background"], output.inputs["Surface"])

    def add_light(self, name, location, energy, size, color):
        data = bpy.data.lights.new(name, "AREA")
        data.energy = energy
        data.size = size
        data.color = color
        obj = bpy.data.objects.new(name, data)
        bpy.context.scene.collection.objects.link(obj)
        obj.location = location
        direction = Vector((0.0, 0.0, 0.0)) - Vector(location)
        obj.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()
        return obj

    def build_lights(self):
        self.add_light("Key", (-2.2, -3.0, 2.4), 380.0, 2.8, (1.0, 1.0, 1.0))
        self.add_light("Rim", (2.8, 1.2, 1.2), 420.0, 2.6, (0.45, 0.85, 1.0))
        self.add_light("Top", (0.0, -0.6, 3.2), 220.0, 3.2, (0.8, 0.95, 1.0))
        self.add_light("Under", (0.4, -2.6, -1.8), 120.0, 2.0, (0.35, 0.6, 1.0))

    def build_material(self, glow):
        material = bpy.data.materials.new("IceGlass")
        material.use_nodes = True
        nodes = material.node_tree.nodes
        links = material.node_tree.links
        nodes.clear()
        principled = nodes.new("ShaderNodeBsdfPrincipled")
        absorb = nodes.new("ShaderNodeVolumeAbsorption")
        scatter = nodes.new("ShaderNodeVolumeScatter")
        mix = nodes.new("ShaderNodeAddShader")
        output = nodes.new("ShaderNodeOutputMaterial")
        tint = self.linear(self.tint)
        deep = self.linear(self.deep)
        principled.inputs["Base Color"].default_value = (tint[0], tint[1], tint[2], 1.0)
        principled.inputs["Roughness"].default_value = 0.08
        principled.inputs["IOR"].default_value = 1.31
        principled.inputs["Transmission Weight"].default_value = 1.0
        principled.inputs["Emission Color"].default_value = (tint[0], tint[1], tint[2], 1.0)
        principled.inputs["Emission Strength"].default_value = glow
        absorb.inputs["Color"].default_value = (0.5 + deep[0], 0.8, 1.0, 1.0)
        absorb.inputs["Density"].default_value = 2.6
        scatter.inputs["Color"].default_value = (0.85, 0.96, 1.0, 1.0)
        scatter.inputs["Density"].default_value = 1.4
        scatter.inputs["Anisotropy"].default_value = 0.3
        links.new(principled.outputs["BSDF"], output.inputs["Surface"])
        links.new(absorb.outputs["Volume"], mix.inputs[0])
        links.new(scatter.outputs["Volume"], mix.inputs[1])
        links.new(mix.outputs["Shader"], output.inputs["Volume"])
        return material

    def prism(self, bm, rng, base, radius, height, tip, sides, tilt_x, tilt_y, spin):
        rot = Euler((tilt_x, tilt_y, spin), "XYZ").to_matrix()
        low = []
        high = []
        taper = rng.uniform(0.78, 0.96)
        for i in range(sides):
            angle = 2.0 * math.pi * i / sides + rng.uniform(-0.18, 0.18)
            jitter = rng.uniform(0.86, 1.1)
            low.append(Vector((math.cos(angle) * radius * jitter, math.sin(angle) * radius * jitter, 0.0)))
            high.append(Vector((math.cos(angle) * radius * taper * jitter, math.sin(angle) * radius * taper * jitter, height)))
        apex = Vector((rng.uniform(-0.2, 0.2) * radius, rng.uniform(-0.2, 0.2) * radius, height + tip))
        low_v = [bm.verts.new(base + rot @ p) for p in low]
        high_v = [bm.verts.new(base + rot @ p) for p in high]
        apex_v = bm.verts.new(base + rot @ apex)
        for i in range(sides):
            j = (i + 1) % sides
            bm.faces.new((low_v[i], low_v[j], high_v[j], high_v[i]))
            bm.faces.new((high_v[i], high_v[j], apex_v))
        bm.faces.new(list(reversed(low_v)))

    def cluster(self, index):
        rng = random.Random(self.rng.random() * 1000 + index)
        bm = bmesh.new()
        count = rng.choice((1, 3, 4, 5, 6, 7, 8, 9))
        spread = 0.24 if count > 1 else 0.0
        for k in range(count):
            lead = k == 0
            height = rng.uniform(1.1, 1.5) if lead else rng.uniform(0.25, 1.0)
            radius = rng.uniform(0.17, 0.24) if lead else rng.uniform(0.06, 0.16)
            tip = radius * rng.uniform(1.6, 2.6)
            angle = rng.uniform(0.0, 2.0 * math.pi)
            dist = 0.0 if lead else rng.uniform(0.08, spread)
            base = Vector((math.cos(angle) * dist, math.sin(angle) * dist, 0.0))
            tilt = 0.0 if lead else rng.uniform(0.12, 0.42)
            tilt_x = math.cos(angle) * tilt
            tilt_y = math.sin(angle) * tilt
            self.prism(bm, rng, base, radius, height, tip, rng.choice((5, 6, 6, 7)), tilt_x, tilt_y, rng.uniform(0.0, 1.0))
        return self.finish_mesh(bm, "Crystal%d" % index)

    def sliver(self, index):
        rng = random.Random(self.rng.random() * 1000 + index)
        bm = bmesh.new()
        length = rng.uniform(1.4, 2.0)
        width = rng.uniform(0.32, 0.55)
        thick = rng.uniform(0.1, 0.2)
        points = []
        for _ in range(rng.randint(12, 17)):
            u = rng.uniform(-1.0, 1.0)
            envelope = 1.0 - abs(u) ** rng.uniform(1.2, 2.2)
            points.append(Vector((rng.uniform(-1.0, 1.0) * width * envelope, rng.uniform(-1.0, 1.0) * thick * envelope, u * length * 0.5)))
        points.append(Vector((rng.uniform(-0.08, 0.08), 0.0, length * 0.55)))
        points.append(Vector((rng.uniform(-0.08, 0.08), 0.0, -length * 0.5)))
        for p in points:
            bm.verts.new(p)
        hull = bmesh.ops.convex_hull(bm, input=list(bm.verts))
        bmesh.ops.delete(bm, geom=hull["geom_interior"], context="VERTS")
        bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
        rot = Euler((rng.uniform(-0.3, 0.3), rng.uniform(-0.5, 0.5), rng.uniform(-0.18, 0.18)), "XYZ").to_matrix()
        for v in bm.verts:
            v.co = rot @ v.co
        return self.finish_mesh(bm, "Shard%d" % index)

    def finish_mesh(self, bm, name):
        mesh = bpy.data.meshes.new(name)
        bm.to_mesh(mesh)
        bm.free()
        obj = bpy.data.objects.new(name, mesh)
        bpy.context.scene.collection.objects.link(obj)
        for poly in mesh.polygons:
            poly.use_smooth = False
        bevel = obj.modifiers.new("Bevel", "BEVEL")
        bevel.width = 0.012
        bevel.segments = 1
        bevel.limit_method = "ANGLE"
        return obj

    def frame_camera(self, scene, obj):
        scene.camera = scene.camera or self.make_camera(scene)
        camera = scene.camera
        bpy.context.view_layer.update()
        corners = [obj.matrix_world @ Vector(c) for c in obj.bound_box]
        lo = Vector((min(c.x for c in corners), min(c.y for c in corners), min(c.z for c in corners)))
        hi = Vector((max(c.x for c in corners), max(c.y for c in corners), max(c.z for c in corners)))
        center = (lo + hi) * 0.5
        extent = max(hi.x - lo.x, hi.z - lo.z)
        camera.data.ortho_scale = extent * 1.22
        camera.location = (center.x, -6.0, center.z)
        camera.rotation_euler = (math.radians(90.0), 0.0, 0.0)

    def make_camera(self, scene):
        data = bpy.data.cameras.new("Cam")
        data.type = "ORTHO"
        camera = bpy.data.objects.new("Cam", data)
        scene.collection.objects.link(camera)
        return camera

    def render_cell(self, scene, obj, path):
        self.frame_camera(scene, obj)
        scene.render.filepath = path
        bpy.ops.render.render(write_still=True)

    def grade(self, path):
        if self.gain == (1.0, 1.0, 1.0):
            return
        image = bpy.data.images.load(path)
        pixels = np.array(image.pixels[:], dtype=np.float32).reshape(self.size, self.size, 4)
        bpy.data.images.remove(image)
        for channel in range(3):
            pixels[..., channel] = np.clip(pixels[..., channel] * self.gain[channel], 0.0, 1.0)
        out = bpy.data.images.new("graded", self.size, self.size, alpha=True)
        out.pixels = pixels.reshape(-1).tolist()
        out.filepath_raw = path
        out.file_format = "PNG"
        out.save()
        bpy.data.images.remove(out)

    def glints(self, path, count):
        image = bpy.data.images.load(path)
        pixels = np.array(image.pixels[:], dtype=np.float32).reshape(self.size, self.size, 4)
        bpy.data.images.remove(image)
        luminance = pixels[..., 0] * 0.2126 + pixels[..., 1] * 0.7152 + pixels[..., 2] * 0.0722
        luminance = luminance * (pixels[..., 3] > 0.6)
        yy, xx = np.mgrid[0:self.size, 0:self.size].astype(np.float32)
        work = luminance.copy()
        for _ in range(count):
            peak = np.unravel_index(int(np.argmax(work)), work.shape)
            if work[peak] < 0.8:
                break
            py, px = float(peak[0]), float(peak[1])
            length = self.size * self.rng.uniform(0.09, 0.16)
            dx = xx - px
            dy = yy - py
            horizontal = np.exp(-(dx / length) ** 2) * np.exp(-(dy / 1.1) ** 2)
            vertical = np.exp(-(dy / length) ** 2) * np.exp(-(dx / 1.1) ** 2)
            core = np.exp(-((dx ** 2 + dy ** 2) / (length * 0.2) ** 2))
            star = np.clip(horizontal + vertical + core, 0.0, 1.0)
            color = np.array((0.92, 0.98, 1.0), dtype=np.float32)
            alpha_old = pixels[..., 3]
            premult = pixels[..., :3] * alpha_old[..., None] + star[..., None] * color
            alpha_new = np.clip(alpha_old + star * (1.0 - alpha_old), 0.0, 1.0)
            pixels[..., :3] = np.clip(premult / np.maximum(alpha_new[..., None], 1e-4), 0.0, 1.0)
            pixels[..., 3] = alpha_new
            work[max(0, int(py) - 24):int(py) + 24, max(0, int(px) - 24):int(px) + 24] = 0.0
        out = bpy.data.images.new("glint", self.size, self.size, alpha=True)
        out.pixels = pixels.reshape(-1).tolist()
        out.filepath_raw = path
        out.file_format = "PNG"
        out.save()
        bpy.data.images.remove(out)

    def contact_sheet(self, preview):
        columns = 8
        rows = max(1, math.ceil(len(self.written) / columns))
        cell = self.size
        sheet = np.zeros((rows * cell, columns * cell, 3), dtype=np.float32)
        sheet[:] = (0.52, 0.66, 0.78)
        for n, path in enumerate(self.written):
            image = bpy.data.images.load(path)
            cell_px = np.array(image.pixels[:], dtype=np.float32).reshape(cell, cell, 4)
            bpy.data.images.remove(image)
            r, c = divmod(n, columns)
            region = sheet[r * cell:(r + 1) * cell, c * cell:(c + 1) * cell]
            alpha = cell_px[..., 3:4]
            sheet[r * cell:(r + 1) * cell, c * cell:(c + 1) * cell] = region * (1.0 - alpha) + cell_px[..., :3] * alpha
        rgba = np.concatenate([sheet, np.ones((sheet.shape[0], sheet.shape[1], 1), dtype=np.float32)], axis=2)
        out = bpy.data.images.new("contact", sheet.shape[1], sheet.shape[0], alpha=False)
        out.pixels = rgba.reshape(-1).tolist()
        out.filepath_raw = preview
        out.file_format = "PNG"
        out.save()
        bpy.data.images.remove(out)

    def run(self, crystals, shards, preview):
        os.makedirs(self.out, exist_ok=True)
        scene = self.reset()
        self.build_world(scene)
        self.build_lights()
        material = self.build_material(0.12)
        jobs = [("crystal", i) for i in range(crystals)] + [("shard", i) for i in range(shards)]
        for kind, index in jobs:
            obj = self.cluster(index) if kind == "crystal" else self.sliver(index)
            obj.data.materials.append(material)
            path = os.path.join(self.out, "%s_%s_%d.png" % (self.prefix, kind, index))
            self.render_cell(scene, obj, path)
            self.grade(path)
            self.glints(path, 3 if kind == "crystal" else 2)
            self.written.append(path)
            bpy.data.objects.remove(obj)
        if preview:
            self.contact_sheet(preview)
        return {"ok": True, "cells": len(self.written), "size": self.size, "out": self.out}


def parse(argv):
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", required=True)
    parser.add_argument("--prefix", default="ice")
    parser.add_argument("--crystals", type=int, default=8)
    parser.add_argument("--shards", type=int, default=8)
    parser.add_argument("--size", type=int, default=256)
    parser.add_argument("--samples", type=int, default=96)
    parser.add_argument("--tint", default="#bdeeff")
    parser.add_argument("--deep", default="#1486d6")
    parser.add_argument("--seed", type=int, default=7)
    parser.add_argument("--gain", default="1,1,1")
    parser.add_argument("--preview", default="")
    return parser.parse_args(argv)


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    args = parse(argv)
    try:
        gain = [float(v) for v in args.gain.split(",")]
        tool = CrystalSprites(args.out, args.prefix, args.size, args.samples, args.tint, args.deep, args.seed, gain)
        result = tool.run(args.crystals, args.shards, args.preview)
        print(MARK + json.dumps(result))
    except Exception as error:
        print(MARK + json.dumps({"ok": False, "error": str(error)}))
        sys.exit(1)


if __name__ == "__main__":
    main()
