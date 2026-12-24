"""Grade renders of a kit's exported files, with the look the game's reflective shaders give (ref).

    blender -b --factory-startup -P kit_render.py -- <kit.json> <outdir> [--shots a,b] [--res 1024x1280] [--plaza <map spec.json>] [--gold-rough 0.2]

Reads each piece back from <kit out>/<piece>/stream/ with Sollumz (a shared-dictionary kit finds its textures in
stream/<name>/), then renders named shots into <outdir> (one folder, ready for the Gemini pre-grade and the grade board).
prop_verify.py renders the Sollumz node tree as it is: the *_reflect shaders have an environment sampler that Blender has
no node for, so gold looked like matte clay. Here, for materials with a *_reflect shader only, the Principled BSDF gets
Metallic = 1 (gold) or a glossy dark surface (water) and the world is a bright sky/ground gradient the metal can reflect;
corner AO (Color 1) multiplies the base colour for every material. Everything else is the exported material unchanged.
It is an approximation of the game's look, not an in-game capture; the sheet says so.
"""
import json
import math
import os
import sys

import bpy
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', '..', 'tools'))
from sollumz_bridge import SollumzBridge  # noqa: E402
from mathutils import Vector

SHOTS = {
    # name: (pieces [(piece, (x, y, z) offset)], camera position offset from target, target (x, y, z), lens)
    'gazebo_day': ([('gazebo', (0, 0, 0))], (9.5, 12.0, 6.5), (0, 0, 3.0), 45),
    'gazebo_detail': ([('gazebo', (0, 0, 0))], (4.5, 6.5, 4.8), (0, 0, 4.4), 50),
    'gazebo_finial': ([('gazebo', (0, 0, 0))], (1.6, 2.4, 6.9), (0, 0, 6.2), 60),
    'fountain_day': ([('fountain', (0, 0, 0))], (6.5, 9.5, 4.2), (0, 0, 1.2), 40),
    'fountain_detail': ([('fountain', (0, 0, 0))], (1.6, 3.6, 3.6), (0, 0, 2.0), 50),
    'fountain_rim': ([('fountain', (0, 0, 0))], (2.4, 5.5, 1.5), (-0.4, 2.9, 0.5), 50),
    'sign_day': ([('sign', (0, 0, 0))], (4.5, 6.8, 2.4), (0, 0, 2.0), 40),
    'stage_day': ([('stage', (0, 0, 0))], (-9.0, 13.0, 5.5), (0, -0.5, 2.6), 36),
    'wall_base': ([('wall_4m', (0, 0, 0)), ('column', (3.0, 0, 0)), ('wall_4m', (-4.0, 0, 0))], (2.0, 5.5, 2.2), (0, 0, 0.9), 45),
    # plaza shots (--plaza <map spec.json>): camera and target in the plaza's local frame (u right, v toward the casino, z up)
    'plaza_day': ('plaza', (-21.0, -31.0, 17.0), (0.0, 1.5, 0.5), 34),
    'plaza_close': ('plaza', (-6.3, -11.8, 2.5), (1.6, 6.0, 2.0), 24),
    'plaza_top': ('plaza', (0.0, 0.0, 68.0), (0.0, 0.1, 0.0), 44),
    'arch_day': ([('wall_arch_4m', (0, 0, 0)), ('wall_4m', (4.0, 0, 0)), ('wall_4m', (-4.0, 0, 0))], (3.0, 9.0, 3.4), (0, 0, 2.0), 36),
}


GOLD_ROUGH = 0.2   # --gold-rough: the render-only roughness of reflective gold (the game's falloff 180 is about 0.65 on Sollumz's scale)


def enable():
    SollumzBridge.enable()


def engine(sc):
    for eng in ('BLENDER_EEVEE', 'BLENDER_EEVEE_NEXT'):
        try:
            sc.render.engine = eng
            return
        except TypeError:
            pass


def world_sky(sc):
    """Bright sky, brighter horizon, mid-grey ground: gives polished parts something to reflect (a flat colour does not)."""
    w = bpy.data.worlds.new('sky')
    w.use_nodes = True
    nt = w.node_tree
    nt.nodes.clear()
    out = nt.nodes.new('ShaderNodeOutputWorld')
    bg = nt.nodes.new('ShaderNodeBackground')
    tc = nt.nodes.new('ShaderNodeTexCoord')
    sep = nt.nodes.new('ShaderNodeSeparateXYZ')
    nrm = nt.nodes.new('ShaderNodeVectorMath')
    nrm.operation = 'NORMALIZE'
    ramp = nt.nodes.new('ShaderNodeValToRGB')
    nt.links.new(tc.outputs['Object'], nrm.inputs[0])
    nt.links.new(nrm.outputs[0], sep.inputs[0])
    ma = nt.nodes.new('ShaderNodeMath')
    ma.operation = 'MULTIPLY_ADD'
    ma.inputs[1].default_value = 0.5
    ma.inputs[2].default_value = 0.5
    nt.links.new(sep.outputs['Z'], ma.inputs[0])
    nt.links.new(ma.outputs[0], ramp.inputs['Fac'])
    ramp.color_ramp.interpolation = 'LINEAR'
    el = ramp.color_ramp.elements
    el[0].position, el[0].color = 0.495, (0.16, 0.165, 0.17, 1)    # below the horizon: ground
    el[1].position, el[1].color = 0.80, (0.42, 0.55, 0.80, 1)      # zenith (kept pale: a deep blue turned gold green)
    mid = el.new(0.52)
    mid.color = (0.96, 0.96, 0.95, 1)                              # horizon glow
    nt.links.new(ramp.outputs['Color'], bg.inputs['Color'])
    bg.inputs['Strength'].default_value = 1.1
    nt.links.new(bg.outputs[0], out.inputs[0])
    sc.world = w


def import_piece(kit_out, piece, name):
    stream = os.path.join(kit_out, piece, 'stream')
    before = set(bpy.data.objects)
    SollumzBridge.load(stream, name + '.ydr')
    bpy.context.view_layer.update()
    new = [o for o in bpy.data.objects if o not in before]
    return new


def restyle(objs):
    """Reflective shaders -> metal / water look for the render only; corner AO multiplies the base colour."""
    seen = set()
    for o in objs:
        if o.type != 'MESH':
            continue
        for m in o.data.materials:
            if m is None or m.name in seen or not m.use_nodes:
                continue
            seen.add(m.name)
            nt = m.node_tree
            b = next((n for n in nt.nodes if n.type == 'BSDF_PRINCIPLED'), None)
            if b is None:
                continue
            # corner AO (propkit writes it to Color 1)
            if 'Color 1' in o.data.color_attributes and b.inputs['Base Color'].is_linked:
                src = b.inputs['Base Color'].links[0].from_socket
                attr = nt.nodes.new('ShaderNodeAttribute')
                attr.attribute_name = 'Color 1'
                mix = nt.nodes.new('ShaderNodeMix')
                mix.data_type = 'RGBA'
                mix.blend_type = 'MULTIPLY'
                mix.inputs['Factor'].default_value = 1.0
                nt.links.new(src, mix.inputs['A'])
                nt.links.new(attr.outputs['Color'], mix.inputs['B'])
                nt.links.new(mix.outputs['Result'], b.inputs['Base Color'])
            env = nt.nodes.get('EnvironmentSampler')
            dif = nt.nodes.get('DiffuseSampler')
            dn = dif.image.name.lower() if dif is not None and dif.image else ''
            if env is not None and env.image is not None:
                if 'gold' in dn:
                    b.inputs['Metallic'].default_value = 1.0
                    b.inputs['Roughness'].default_value = GOLD_ROUGH
                    if b.inputs['Roughness'].is_linked:
                        for l in list(b.inputs['Roughness'].links):
                            nt.links.remove(l)
                else:   # water
                    b.inputs['Metallic'].default_value = 0.0
                    b.inputs['Roughness'].default_value = 0.03
                    b.inputs['Specular IOR Level'].default_value = 1.0
                    b.inputs['Coat Weight'].default_value = 0.35


def place_plaza(kit, spec_path):
    """Import each piece once and put linked copies at every placement of the map spec (world -> local, ground = z 0)."""
    import math
    spec = json.load(open(spec_path, encoding='utf-8'))
    pl = spec['placements']
    ox, oy = spec['frame']['x'], spec['frame']['y']
    cache = {}
    for e in pl:
        piece = e['archetype'][len('ez_wp_'):]
        if piece not in cache:
            objs = import_piece(kit['out'], piece, kit['prefix'] + piece)
            for o in objs:
                if o.sollum_type and o.sollum_type.startswith('sollumz_bound'):
                    o.hide_render = True
            restyle(objs)
            cache[piece] = objs
        src = cache[piece]
        copies = {}
        for o in src:
            c = o.copy()
            c.data = o.data if o.type == 'MESH' else None
            bpy.context.scene.collection.objects.link(c)
            copies[o] = c
        for o, c in copies.items():
            if o.parent in copies:
                c.parent = copies[o.parent]
                c.matrix_parent_inverse = o.matrix_parent_inverse.copy()
        for o, c in copies.items():
            if o.parent is None:
                c.location = Vector((e['x'] - ox, e['y'] - oy, e.get('z_offset', 0.0)))
                c.rotation_euler = (0, 0, math.radians(e['heading']))
    for objs in cache.values():
        for o in objs:
            o.hide_render = True
            o.hide_viewport = True
    return cache


def local_to_world(frame, u, v, z):
    """Plaza frame (u right, v along its heading) -> world axes, relative to the frame's origin."""
    h = math.radians(frame['heading'])
    f = (-math.sin(h), math.cos(h))
    r = (f[1], -f[0])
    return Vector((u * r[0] + v * f[0], u * r[1] + v * f[1], z))


def main():
    a = sys.argv[sys.argv.index('--') + 1:]
    global GOLD_ROUGH
    if '--gold-rough' in a:
        GOLD_ROUGH = float(a[a.index('--gold-rough') + 1])
    kit = json.load(open(a[0], encoding='utf-8'))
    outdir = os.path.abspath(a[1])
    os.makedirs(outdir, exist_ok=True)
    shots = a[a.index('--shots') + 1].split(',') if '--shots' in a else list(SHOTS)
    rx, ry = (int(v) for v in (a[a.index('--res') + 1] if '--res' in a else '1024x1280').split('x'))
    kit_out = kit['out']
    for shot in shots:
        pieces, cam_off, tgt, lens = SHOTS[shot]
        plaza = pieces == 'plaza'
        if plaza:
            frame = json.load(open(a[a.index('--plaza') + 1], encoding='utf-8'))['frame']   # spec key "frame": {x, y, heading}
            cam_off, tgt = local_to_world(frame, *cam_off), local_to_world(frame, *tgt)
            pieces = []
        bpy.ops.wm.read_factory_settings(use_empty=True)
        enable()
        sc = bpy.context.scene
        engine(sc)
        sc.render.resolution_x, sc.render.resolution_y = rx, ry
        sc.render.film_transparent = False
        sc.view_settings.view_transform = 'AgX' if 'AgX' in [i.identifier for i in bpy.types.ColorManagedViewSettings.bl_rna.properties['view_transform'].enum_items] else 'Filmic'
        world_sky(sc)
        for piece, off in pieces:
            objs = import_piece(kit_out, piece, kit['prefix'] + piece)
            roots = [o for o in objs if o.parent is None]
            for r in roots:
                r.location = Vector(off)
            bpy.context.view_layer.update()
            for o in objs:
                if o.sollum_type and o.sollum_type.startswith('sollumz_bound'):
                    o.hide_render = True
            restyle(objs)
        if plaza:
            place_plaza(kit, a[a.index('--plaza') + 1])
        me = bpy.data.meshes.new('ground')
        import bmesh
        bm = bmesh.new()
        bmesh.ops.create_grid(bm, x_segments=1, y_segments=1, size=60)
        bm.to_mesh(me)
        bm.free()
        g = bpy.data.objects.new('ground', me)
        gm = bpy.data.materials.new('ground')
        gm.use_nodes = True
        gb = next(n for n in gm.node_tree.nodes if n.type == 'BSDF_PRINCIPLED')
        gb.inputs['Base Color'].default_value = (0.11, 0.11, 0.105, 1)
        gb.inputs['Roughness'].default_value = 0.9
        me.materials.append(gm)
        g.location = (0, 0, -0.01 if not plaza else -0.05)
        sc.collection.objects.link(g)
        sun = bpy.data.objects.new('sun', bpy.data.lights.new('sun', 'SUN'))
        sc.collection.objects.link(sun)
        sun.rotation_euler = (math.radians(48), 0, math.radians(30))
        sun.data.energy = 3.6
        sun.data.angle = math.radians(2.0)
        cam = bpy.data.objects.new('cam', bpy.data.cameras.new('cam'))
        sc.collection.objects.link(cam)
        sc.camera = cam
        cam.data.lens = lens
        cam.data.clip_end = 300
        cam.location = Vector(cam_off)
        cam.rotation_euler = (Vector(tgt) - cam.location).to_track_quat('-Z', 'Y').to_euler()
        if plaza:
            cam.data.clip_end = 600
            if shot == 'plaza_top':     # a plan: perspective made tall pieces look as if they stood past the paving edge
                cam.data.type, cam.data.ortho_scale = 'ORTHO', 46.0
        sc.render.filepath = os.path.join(outdir, shot + '.png')
        sc.render.image_settings.file_format = 'PNG'
        bpy.ops.render.render(write_still=True)
        print('RENDERED', shot)


if __name__ == '__main__':
    main()
