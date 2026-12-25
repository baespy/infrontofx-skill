"""Mock-up of the exported prop standing in a real in-game screenshot (ref), until it can be captured in game.

    blender -b --factory-startup -P preview_ingame.py -- <spec.json>       (run by build_prop.py when spec has "ingame")

spec "ingame": {"shot": "<path>/street.jpg", "at": [u, v], "horizon": 470, "cam_h": 1.72, "fov_v": 60, "yaw": 25,
                "sun": [0.6, -0.4, -0.7], "sun_energy": 3.0}
  shot     a daytime screenshot taken with a level camera (ez_pilot/shots on the game box: scripted camera, 60 deg
           vertical FOV). Copy it locally first (read-only).
  at       pixel where the prop's base centre stands on the ground
  horizon  pixel row of the horizon (sea line, or where parallel ground lines meet)
  cam_h    camera height in metres: from a known object, cam_h = H * (base_row - horizon) / pixel_height
           (a game bollard is about 1.0 m)
  yaw      prop heading in degrees (0 = front faces the camera)
  sun      direction the light travels (match the shadows in the shot)
Writes <out>/verify/ingame_mockup.png: the prop read back from the exported .ydr, rendered with Cycles and a shadow
catcher on a camera matched to the shot, composited on it. Label it a mock-up: it is not an in-game capture.
"""
import json
import math
import os
import sys

import bpy
from mathutils import Vector

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', '..', 'tools'))
from sollumz_bridge import SollumzBridge  # noqa: E402

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from prop_verify import enable, world  # noqa: E402


def main():
    a = sys.argv[sys.argv.index('--') + 1:]
    spec = json.load(open(a[0], encoding='utf-8'))
    g = spec['ingame']
    name, out = spec['name'], spec['out']
    stream, vdir = os.path.join(out, 'stream'), os.path.join(out, 'verify')
    os.makedirs(vdir, exist_ok=True)
    shot = bpy.data.images.load(g['shot'])
    W, H = shot.size
    bpy.ops.wm.read_factory_settings(use_empty=True)
    enable()
    sc = bpy.context.scene
    SollumzBridge.load(stream, name + '.ydr')
    for o in sc.objects:
        if o.sollum_type and o.sollum_type.startswith('sollumz_bound'):
            o.hide_render = True
    drawable = next(o for o in sc.objects if o.sollum_type == 'sollumz_drawable')

    fov = math.radians(float(g.get('fov_v', 60)))
    f = (H / 2.0) / math.tan(fov / 2.0)
    hz = float(g['horizon'])
    cam_h = float(g.get('cam_h', 1.7))
    u, v = map(float, g['at'])
    assert v > hz + 2, 'the base must be below the horizon'
    depth = f * cam_h / (v - hz)                      # level camera at the origin looking +Y
    x = (u - W / 2.0) * depth / f
    drawable.location = (x, depth, 0.0)
    drawable.rotation_euler = (0, 0, math.radians(180 + float(g.get('yaw', 0))))   # prop front (+Y) faces the camera

    cam = bpy.data.objects.new('cam', bpy.data.cameras.new('cam'))
    sc.collection.objects.link(cam)
    sc.camera = cam
    cam.location = (0, 0, cam_h)
    cam.rotation_euler = (math.radians(90), 0, 0)    # level, looking +Y
    cam.data.sensor_fit = 'VERTICAL'
    cam.data.angle_y = fov
    cam.data.shift_y = (hz - H / 2.0) / max(W, H)     # horizon below centre -> shift the view up, keep verticals
    cam.data.clip_end = 500

    me = bpy.data.meshes.new('catcher')
    import bmesh
    bm = bmesh.new()
    bmesh.ops.create_grid(bm, x_segments=1, y_segments=1, size=12)
    bm.to_mesh(me)
    bm.free()
    gnd = bpy.data.objects.new('catcher', me)
    sc.collection.objects.link(gnd)
    gnd.location = (x, depth, 0)
    gnd.is_shadow_catcher = True

    sun = bpy.data.objects.new('sun', bpy.data.lights.new('sun', 'SUN'))
    sc.collection.objects.link(sun)
    d = Vector(g.get('sun', [0.6, -0.4, -0.7])).normalized()
    sun.rotation_euler = d.to_track_quat('-Z', 'Y').to_euler()
    sun.data.energy = float(g.get('sun_energy', 3.0))
    sun.data.angle = math.radians(2.0)
    world(sc, (0.62, 0.72, 0.85), 0.9)

    sc.render.engine = 'CYCLES'
    sc.cycles.device = 'CPU'
    sc.cycles.samples = int(g.get('samples', 48))
    sc.render.film_transparent = True
    sc.view_settings.view_transform = 'Standard'
    sc.render.resolution_x, sc.render.resolution_y = W, H
    layer = os.path.join(vdir, 'ingame_layer.png')
    sc.render.filepath = layer
    sc.render.image_settings.file_format = 'PNG'
    sc.render.image_settings.color_mode = 'RGBA'
    bpy.ops.render.render(write_still=True)
    meta = {'depth_m': round(depth, 2), 'x_m': round(x, 2), 'f_px': round(f, 1), 'shot': g['shot']}
    json.dump(meta, open(os.path.join(vdir, 'ingame_mockup.json'), 'w'))
    print('INGAME layer', json.dumps(meta))


if __name__ == '__main__':
    main()
