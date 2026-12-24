"""Multi-material MLO shell parts -> .ydr through headless Blender + Sollumz (ref building route).

prop-pipeline makes one prop with default/normal_spec/emissive shaders; an MLO shell needs several drawables (exterior in
limbo, one per room), many tiled PBR materials and a glass shader with alpha. Python side (map_mlo calls build()):
PNG -> DDS (prop-pipeline textures.write_dds: DXT1/DXT5, power of two, full mip chain), then one `blender -b` run of this
file exports every part (Sollumz native .ydr + CodeWalker XML), textures embedded.

shell spec (map_mlo spec['shell']):
  parts      [{"name": archetype, "mesh": Y-up OBJ with usemtl groups and vt, "room": "limbo" | room name}]
  materials  {usemtl name: {"shader": "normal_spec.sps" | "default.sps" | "glass_pv.sps" | ..., "diffuse": png,
              "normal": png (DirectX), "spec": png, "normal_convention": "dx" | "gl", "bumpiness": 1.0}}
  glass      material names that are glass (window checks)
Origin of each part = centre of its OBJ box in x/y, its lowest z (the same shift map_mlo measures).
"""
import json
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
BLENDER = os.environ.get('BLENDER', 'C:/Program Files/Blender Foundation/Blender 5.1/blender.exe')
PROP_SCRIPTS = os.path.normpath(os.path.join(HERE, '..', '..', '..', 'prop-forge', 'pipeline', 'scripts'))


def build(shell, out, max_side=1024):
    """Returns {'parts': [{'name', 'room', 'ydr', 'mesh'}], 'textures': {name: dds info}, 'normals': {name: scores}, 'log'}."""
    sys.path.insert(0, PROP_SCRIPTS)
    import textures as ptex  # prop-pipeline's DDS writer and DirectX/OpenGL normal test
    from PIL import Image
    import numpy as np
    td = os.path.join(out, 'tex')
    os.makedirs(td, exist_ok=True)
    tex, normals, mats = {}, {}, {}
    used = set()
    for p in shell['parts']:
        for ln in open(p['mesh'], encoding='utf-8'):
            if ln.startswith('usemtl '):
                used.add(ln.split()[1])
    for name, m in shell['materials'].items():
        if name not in used:
            continue
        e = {'shader': m['shader'], 'bumpiness': float(m.get('bumpiness', 1.0))}
        for key in ('diffuse', 'normal', 'spec'):
            if not m.get(key):
                continue
            src = m[key]
            tname = '%s_%s' % (name, {'diffuse': 'd', 'normal': 'n', 'spec': 's'}[key])
            if key == 'normal' and m.get('normal_convention', 'dx') == 'gl':
                a = np.asarray(Image.open(src).convert('RGB')).copy()
                a[..., 1] = 255 - a[..., 1]
                src = os.path.join(td, tname + '.dx.png')
                Image.fromarray(a).save(src)
            dds = os.path.join(td, tname + '.dds')
            tex[tname] = ptex.write_dds(src, dds, int(m.get('max_side', max_side)))   # per-material cap, e.g. a hero part's 2048 (ref D)
            if key == 'normal':
                normals[tname] = ptex.convention_scores(src)
            e[key] = dds.replace('\\', '/')
            e[key + '_name'] = tname
        mats[name] = e
    job = {'out': out.replace('\\', '/'), 'materials': mats,
           'parts': [{'name': p['name'], 'mesh': p['mesh'], 'room': p.get('room', 'limbo')} for p in shell['parts']]}
    jp = os.path.join(out, 'shell_job.json')
    json.dump(job, open(jp, 'w'), indent=1)
    log = os.path.join(out, 'blender_shell.log')
    if os.path.exists(os.path.join(out, 'shell_result.json')):
        os.remove(os.path.join(out, 'shell_result.json'))
    with open(log, 'w', encoding='utf-8', errors='replace') as lf:
        r = subprocess.run([BLENDER, '-b', '--factory-startup', '--python-exit-code', '1', '--python', os.path.abspath(__file__), '--', jp], stdout=lf, stderr=subprocess.STDOUT)
    res = json.load(open(os.path.join(out, 'shell_result.json'))) if os.path.exists(os.path.join(out, 'shell_result.json')) else None
    if r.returncode != 0 or not res or not res.get('ok'):
        raise RuntimeError('Blender shell export failed (exit %s): see %s' % (r.returncode, log))
    return {'parts': res['parts'], 'textures': tex, 'normals': normals, 'materials': mats, 'log': log}


# ---------------------------------------------------------------- Blender side

def _blender_main(jp):
    import addon_utils
    import bpy
    from mathutils import Matrix
    job = json.load(open(jp))
    out = job['out']
    bpy.ops.wm.read_factory_settings(use_empty=True)
    addon_utils.enable('Sollumz', default_set=True, persistent=True)
    from Sollumz.ydr.shader_materials import create_shader
    from Sollumz.tools.drawablehelper import convert_obj_to_drawable
    imgs = {}

    def img(path, name, data):
        if name not in imgs:
            im = bpy.data.images.load(path, check_existing=True)
            im.name = name
            if data:
                im.colorspace_settings.name = 'Non-Color'
            imgs[name] = im
        return imgs[name]
    mats = {}
    for name, m in job['materials'].items():
        mat = create_shader(m['shader'])
        mat.name = 'mlo_' + name
        for node, key in (('DiffuseSampler', 'diffuse'), ('BumpSampler', 'normal'), ('SpecSampler', 'spec')):
            t = mat.node_tree.nodes.get(node)
            if t is not None and m.get(key):
                t.image = img(m[key], m[key + '_name'], key != 'diffuse')
                t.texture_properties.embedded = True
        bp = mat.node_tree.nodes.get('bumpiness')
        if bp is not None:
            bp.set(0, float(m.get('bumpiness', 1.0)))
        mats[name] = mat
    stream, cw = os.path.join(out, 'stream'), os.path.join(out, 'cwxml')
    for d in (stream, cw):
        os.makedirs(d, exist_ok=True)
    result = {'ok': False, 'parts': []}
    for p in job['parts']:
        before = set(bpy.data.objects)
        bpy.ops.wm.obj_import(filepath=p['mesh'])
        new = [o for o in bpy.data.objects if o not in before and o.type == 'MESH']
        bpy.ops.object.select_all(action='DESELECT')
        for o in new:
            o.select_set(True)
        bpy.context.view_layer.objects.active = new[0]
        if len(new) > 1:
            bpy.ops.object.join()
        o = bpy.context.view_layer.objects.active
        bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
        me = o.data
        xs = [v.co.x for v in me.vertices]
        ys = [v.co.y for v in me.vertices]
        zs = [v.co.z for v in me.vertices]
        shift = ((min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2, min(zs))
        me.transform(Matrix.Translation((-shift[0], -shift[1], -shift[2])))
        me.update()
        o.name = me.name = p['name']
        uv = me.uv_layers.active
        uv.name = 'UVMap 0'
        for lay in [l for l in me.uv_layers if l.name != 'UVMap 0']:
            me.uv_layers.remove(lay)
        for ca in list(me.color_attributes):
            me.color_attributes.remove(ca)
        col = me.color_attributes.new('Color 1', 'BYTE_COLOR', 'CORNER')
        for d in col.data:
            d.color = (1, 1, 1, 1)
        missing = []
        for i, slot in enumerate(me.materials):
            base = slot.name.split('.')[0] if slot else None
            if base not in mats:
                missing.append(base)
                continue
            me.materials[i] = mats[base]   # slot replace keeps every face's material index
        if missing:
            raise SystemExit('materials without a definition in %s: %s' % (p['name'], missing))
        per_mat = {}
        for poly in me.polygons:
            k = me.materials[poly.material_index].name
            per_mat[k] = per_mat.get(k, 0) + len(poly.vertices) - 2
        drawable = convert_obj_to_drawable(o)
        drawable.name = p['name']
        bpy.ops.object.select_all(action='DESELECT')
        drawable.select_set(True)
        for ch in drawable.children_recursive:
            ch.select_set(True)
        bpy.context.view_layer.objects.active = drawable
        for fmt, d in (('NATIVE', stream), ('CWXML', cw)):
            r = bpy.ops.sollumz.export_assets(directory=d + os.sep, direct_export=True, use_custom_settings=True,
                                              target_formats={fmt}, target_versions={'GEN8'}, limit_to_selected=True)
            print('EXPORT', p['name'], fmt, r)
        ydr = os.path.join(stream, p['name'] + '.ydr')
        if not os.path.exists(ydr):
            raise SystemExit('export did not write ' + ydr)
        result['parts'].append({'name': p['name'], 'room': p['room'], 'ydr': ydr.replace('\\', '/'), 'mesh': p['mesh'], 'shift': list(shift),
                                'tris_by_material': per_mat, 'tris': sum(per_mat.values())})
        drawable.hide_set(True)
    result['ok'] = True
    json.dump(result, open(os.path.join(out, 'shell_result.json'), 'w'), indent=1)
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(out, 'shell_export.blend'))


if __name__ == '__main__' and '--' in sys.argv:
    try:
        import bpy  # noqa: F401
        _blender_main(sys.argv[sys.argv.index('--') + 1])
    except ImportError:
        raise SystemExit('run build() from Python; this file is also the Blender-side script')
