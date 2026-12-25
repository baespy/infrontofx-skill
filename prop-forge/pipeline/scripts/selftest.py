"""prop-pipeline self-test for lab/smoke.sh (ref): a textured cube .obj -> .ydr/.ytyp -> both read-backs -> gate.

    python -I selftest.py [work dir]

Also checks, without starting Blender, that the "MCP for Blender" add-on still has the server methods the headless
bridge calls (an add-on update that renames them breaks bridge.sh). Exit 0 and one "ok" line when everything passed.
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ADDON = os.path.join(os.environ.get('APPDATA', ''), 'Blender Foundation', 'Blender', '5.1', 'scripts', 'addons', 'blender_mcp.py')

OBJ = """o cube
v -0.25 -0.25 0
v 0.25 -0.25 0
v 0.25 0.25 0
v -0.25 0.25 0
v -0.25 -0.25 0.5
v 0.25 -0.25 0.5
v 0.25 0.25 0.5
v -0.25 0.25 0.5
vt 0 0
vt 1 0
vt 1 1
vt 0 1
f 1/1 4/4 3/3 2/2
f 5/1 6/2 7/3 8/4
f 1/1 2/2 6/3 5/4
f 2/1 3/2 7/3 6/4
f 3/1 4/2 8/3 7/4
f 4/1 1/2 5/3 8/4
"""


def draw_sheet(path):
    """Front, right, back of a 0.6 x 0.3 x 1.2 m box on white: a red panel (raised) and a dark slot (pocket) in front."""
    from PIL import Image, ImageDraw
    im = Image.new('RGB', (1000, 700), (245, 245, 247))
    d = ImageDraw.Draw(im)
    for x0, w in ((60, 300), (430, 150), (650, 300)):
        d.rectangle([x0, 50, x0 + w, 650], fill=(40, 90, 200))
    d.rectangle([110, 120, 310, 330], fill=(200, 40, 40))     # front panel -> raised
    d.rectangle([140, 450, 280, 520], fill=(30, 30, 35))      # front slot -> pocket
    im.save(path)


def relief_case(work, bad):
    """ref: drawn three-view sheet -> turnaround with a raised panel and a pocket, Medium LOD, stacked collision
    boxes and normal_spec.sps; the gate must pass and report each of those."""
    sheet = os.path.join(work, 'sheet.png')
    draw_sheet(sheet)
    fw = lambda p: p.replace(os.sep, '/')
    out = fw(os.path.join(work, 'build_relief'))
    spec = {'name': 'ez_selftest_relief', 'out': out,   # picks are view pixels: centres of the panel and the slot
            'source': {'type': 'turnaround', 'dir': fw(os.path.join(work, 'ta')), 'relief': [
                {'name': 'panel', 'view': 'front', 'pick': [150, 175], 'tol': 30, 'depth_m': 0.03},
                {'name': 'slot', 'view': 'front', 'pick': [150, 435], 'tol': 30, 'depth_m': -0.02}]},
            'turnaround_args': ['--glow', ''], 'height_m': 1.2, 'max_tris': 2000, 'lods': [0.5],
            'collision': 'boxes', 'pbr': {'normal': 'auto'}}
    sp = os.path.join(work, 'spec_relief.json')
    json.dump(spec, open(sp, 'w'))
    p = subprocess.run([sys.executable, '-I', os.path.join(HERE, 'build_prop.py'), sp, '--sheet', sheet],
                       capture_output=True, text=True, timeout=240)
    gate = json.load(open(os.path.join(out, 'gate.json'))) if os.path.exists(os.path.join(out, 'gate.json')) else {}
    names = {c['check'] for c in gate.get('checks', []) if c['ok']}
    need = ['every relief layer built as geometry', 'LOD levels present and lighter each step',
            'collision: stacked boxes inside the model bounds', 'normal_spec.sps material with embedded normal + spec maps']
    miss = [n for n in need if n not in names]
    if p.returncode != 0 or not gate.get('passed') or miss:
        bad.append('relief case failed (exit %d, missing %s); see %s/build.log' % (p.returncode, miss, out))


KIT_BUILDER = """import kitlib as K
D = %r
PNG = %r


def build(piece, args, kit):
    K.material('m', D + '_Diffuse.png', D + '_nor_gl.png', D + '_Rough.png', tile_m=2.0)
    K.material('g', D + '_Diffuse.png', D + '_nor_gl.png', D + '_Rough.png', tile_m=2.0, tint=(0.8, 0.6, 0.2))
    kit.box((-1, -0.25, 0), (1, 0.2, 2), 'm')   # logo adds 5 cm in front: base stays centred
    kit.logo(PNG, 1.6, 0.05, 'g', at=(0, 0.2, 1.0))
    kit.collide((-1, -0.25, 0), (1, 0.2, 2))
    return kit
"""


def kit_case(work, bad):
    """ref procedural route: texgen tiles, two touching kit pieces pass build_kit + kit_gate, and an asymmetric logo
    (mass on the image's left) lands on the viewer's left in the front view (round 3 found every logo mirrored)."""
    from PIL import Image
    kd = os.path.join(work, 'kit').replace('\\', '/')
    os.makedirs(kd, exist_ok=True)
    tex = kd + '/st_marble'
    r = subprocess.run([sys.executable, '-I', os.path.join(HERE, 'texgen.py'), 'marble', tex, '--size', '256'],
                       capture_output=True, text=True, timeout=120)
    if r.returncode != 0 or '(ok)' not in r.stdout:
        bad.append('kit: texgen seam or run failed: ' + (r.stdout + r.stderr)[-200:])
        return
    png = kd + '/st_mark.png'
    a = Image.new('RGBA', (200, 100), (0, 0, 0, 0))
    for x in range(0, 70):
        for y in range(5, 95):
            a.putpixel((x, y), (255, 255, 255, 255))
    for x in range(70, 195):
        for y in range(80, 95):
            a.putpixel((x, y), (255, 255, 255, 255))
    a.save(png)
    open(kd + '/st_builder.py', 'w').write(KIT_BUILDER % (tex, png))
    piece = {'category': 'wall', 'kit': {'size': [2, 0.5], 'connect': ['+x', '-x'], 'profile': 'w'}}
    kit = {'prefix': 'ez_selftest_', 'out': kd + '/out', 'script': kd + '/st_builder.py',
           'defaults': {'texture_max': 256, 'collision': 'kit', 'pbr': {'normal': 'file'}, 'lod_dist': 100, 'flags': 32,
                        'max_tris': 4000},
           'pieces': {'wa': piece, 'wb': dict(piece)}}
    kj = kd + '/kit.json'
    json.dump(kit, open(kj, 'w'))
    r = subprocess.run([sys.executable, '-I', os.path.join(HERE, 'build_kit.py'), kj, '--jobs', '2'],
                       capture_output=True, text=True, timeout=400)
    if r.returncode != 0 or 'KIT GATE PASS' not in r.stdout:
        bad.append('kit: build_kit/kit_gate failed (exit %d): %s' % (r.returncode, r.stdout[-300:]))
        return
    front = kd + '/out/wa/verify/ortho_front.png'
    im = Image.open(front).convert('RGB')
    w, h = im.size
    xs = [x for y in range(0, h, 2) for x in range(0, w, 2)
          if (lambda c: c[0] > c[2] + 60 and c[1] > c[2] + 20)(im.getpixel((x, y)))]   # gold-ish pixels
    if len(xs) < 20:
        bad.append('kit: logo not found in %s' % front)
    elif sum(xs) / len(xs) > w / 2:
        bad.append('kit: logo mirrored in the front view (gold centre x %.0f of %d)' % (sum(xs) / len(xs), w))


def main():
    bad = []
    src = open(ADDON, encoding='utf-8', errors='replace').read() if os.path.exists(ADDON) else ''
    for name in ('class BlenderMCPServer', 'def _server_loop', 'def _drain_command_queue', 'def execute_command', 'command_queue'):
        if src and name not in src:
            bad.append('bridge: add-on lacks ' + name)
    work = sys.argv[1] if len(sys.argv) > 1 else tempfile.mkdtemp(prefix='propkit-selftest-')
    os.makedirs(work, exist_ok=True)
    obj = os.path.join(work, 'cube.obj')
    open(obj, 'w').write(OBJ)
    out = os.path.join(work, 'build').replace('\\', '/')
    spec = {'name': 'ez_selftest_cube', 'out': out, 'source': {'type': 'file', 'path': obj.replace('\\', '/')},
            'height_m': 0.5, 'max_tris': 100, 'collision': 'box'}
    sp = os.path.join(work, 'spec.json')
    json.dump(spec, open(sp, 'w'))
    t0 = time.time()
    p = subprocess.run([sys.executable, '-I', os.path.join(HERE, 'build_prop.py'), sp], capture_output=True, text=True, timeout=240)
    dt = time.time() - t0
    gate = json.load(open(os.path.join(out, 'gate.json'))) if os.path.exists(os.path.join(out, 'gate.json')) else {}
    if p.returncode != 0 or not gate.get('passed'):
        bad.append('build/gate failed (exit %d); see %s/build.log' % (p.returncode, out))
    if dt > 90:
        bad.append('took %.0fs (> 90s)' % dt)
    t1 = time.time()
    relief_case(work, bad)
    dt2 = time.time() - t1
    t2 = time.time()
    kit_case(work, bad)
    dt3 = time.time() - t2
    if bad:
        print('prop-forge selftest FAILED: ' + '; '.join(bad))
        sys.exit(1)
    if len(sys.argv) <= 1:
        shutil.rmtree(work, ignore_errors=True)
    print('prop-forge selftest ok: cube -> ydr/ytyp, Sollumz + CodeWalker read-back, gate PASS in %.0fs; relief+LOD+boxes+normal_spec PASS in %.0fs; procedural kit (texgen, 2 pieces, kit gate, logo not mirrored) PASS in %.0fs; bridge hooks present' % (dt, dt2, dt3))


if __name__ == '__main__':
    main()
