"""Blender side of road_render_job.py (run with blender -b --factory-startup -P road_render.py -- job.json).
Imports the chunk OBJs (their MTL carries the CC0 textures), the base surroundings and street lights, adds sun, sky
and the sea at z 0, and renders every camera in the job to <out>/<name>.png."""
import json
import math
import sys

import bpy
from mathutils import Vector

job = json.load(open(sys.argv[sys.argv.index('--') + 1]))
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
for eng in ('BLENDER_EEVEE', 'BLENDER_EEVEE_NEXT'):
    try:
        sc.render.engine = eng
        break
    except TypeError:
        pass
try:
    sc.eevee.taa_render_samples = 48
except AttributeError:
    pass
for attr in ('use_shadows', 'use_raytracing'):
    try:
        setattr(sc.eevee, attr, True)
    except AttributeError:
        pass
sc.render.resolution_x, sc.render.resolution_y = job['res']
sc.render.image_settings.file_format = 'PNG'
try:
    sc.view_settings.view_transform = 'AgX'
    sc.view_settings.look = 'AgX - Medium High Contrast'
except TypeError:
    pass


def imp(path):
    before = set(bpy.data.objects)
    bpy.ops.wm.obj_import(filepath=path)
    return [o for o in bpy.data.objects if o not in before]


for p, origin in job['chunks']:
    for o in imp(p):           # chunk vertices are relative to the chunk origin (the ymap entity position)
        o.location = origin
        o['road'] = 1
for o in imp(job['terrain']):
    o['terrain'] = 1
if job.get('lights_obj'):
    imp(job['lights_obj'])

# every image repeats; normal maps are data; matte surfaces
for m in bpy.data.materials:
    if not m.use_nodes:
        continue
    b = next((n for n in m.node_tree.nodes if n.type == 'BSDF_PRINCIPLED'), None)
    if b is None:
        continue
    b.inputs['Roughness'].default_value = 0.85
    if 'Specular IOR Level' in b.inputs:
        b.inputs['Specular IOR Level'].default_value = 0.25
    for n in m.node_tree.nodes:
        if n.type == 'TEX_IMAGE' and n.image:
            n.extension = 'REPEAT'
        if n.type == 'NORMAL_MAP':
            n.inputs['Strength'].default_value = 0.6
            for l in n.inputs['Color'].links:
                if l.from_node.type == 'TEX_IMAGE' and l.from_node.image:
                    l.from_node.image.colorspace_settings.name = 'Non-Color'
    if m.name.startswith('paint'):
        b.inputs['Roughness'].default_value = 0.6

if job.get('sea'):
    bpy.ops.mesh.primitive_plane_add(size=3000, location=(job['cams']['top']['loc'][0], job['cams']['top']['loc'][1], 0.0))
    sea = bpy.context.active_object
    mat = bpy.data.materials.new('sea')
    mat.use_nodes = True
    b = next(n for n in mat.node_tree.nodes if n.type == 'BSDF_PRINCIPLED')
    b.inputs['Base Color'].default_value = (0.03, 0.16, 0.20, 1)
    b.inputs['Roughness'].default_value = 0.08
    sea.data.materials.append(mat)

# sky and sun
w = bpy.data.worlds.new('w')
sc.world = w
w.use_nodes = True
nt = w.node_tree
bg = next(n for n in nt.nodes if n.type == 'BACKGROUND')
sky = nt.nodes.new('ShaderNodeTexSky')
ok_sky = False
for t in [i.identifier for i in sky.bl_rna.properties['sky_type'].enum_items]:
    if t in ('NISHITA', 'MULTIPLE_SCATTERING', 'SINGLE_SCATTERING'):
        sky.sky_type = t
        ok_sky = True
        break
el, az = math.radians(job['sun']['elev']), math.radians(job['sun']['azim'])
if ok_sky:
    for attr, v in (('sun_elevation', el), ('sun_rotation', az)):
        if hasattr(sky, attr):
            setattr(sky, attr, v)
    nt.links.new(sky.outputs['Color'], bg.inputs['Color'])
    bg.inputs['Strength'].default_value = 0.25
else:
    bg.inputs['Color'].default_value = (0.55, 0.7, 0.9, 1)
sun_data = bpy.data.lights.new('sun', 'SUN')
sun_data.energy = 4.0
sun_data.angle = math.radians(1.0)
sun = bpy.data.objects.new('sun', sun_data)
sc.collection.objects.link(sun)
d = Vector((math.cos(el) * math.sin(az), math.cos(el) * math.cos(az), math.sin(el)))
sun.rotation_euler = (-d).to_track_quat('-Z', 'Y').to_euler()

cam_data = bpy.data.cameras.new('cam')
cam = bpy.data.objects.new('cam', cam_data)
sc.collection.objects.link(cam)
sc.camera = cam
cam_data.clip_end = 3000
for name, c in job['cams'].items():
    cam.location = c['loc']
    dv = Vector(c['dir'])
    cam.rotation_euler = dv.to_track_quat('-Z', 'Y').to_euler()
    if c.get('ortho'):
        cam_data.type = 'ORTHO'
        cam_data.ortho_scale = c['ortho']
    else:
        cam_data.type = 'PERSP'
        cam_data.lens = c.get('lens', 28)
    sc.render.filepath = job['out'] + '/' + name + '.png'
    bpy.ops.render.render(write_still=True)
    print('RENDERED', name)
