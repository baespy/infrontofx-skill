"""MLO (interior) route (ref): an interior = shell .ydr (prop-pipeline) + interior .ytyp (CMloArchetypeDef: entities,
rooms with limbo 0, portals, entity sets) + collision .ybn in interior space with room ids + .ymap with a CMloInstanceDef.
Every binary is made by CodeWalker from XML and read back through CodeWalker's typed classes (MapMlo.exe read).

    python -I map_mlo.py spec.json [--no-preview] [--mutations]   build + gate (+ the broken-spec tests)
    python -I map_mlo.py demo <out dir> [--mutations]              writes a two-room test interior (OBJ + spec), builds it
    python -I map_mlo.py vref <out dir>                            base-game reference: every MLO, instance and MLO ybn

spec.json (all coordinates in interior space = the shell OBJ's frame, Z up after the OBJ Y-up turn, metres):
  name        MLO archetype name (ez_ prefix). Files: <name>.ytyp, <name>.ybn (vanilla: physicsDictionary = MLO name,
              391 of 391), <name>_shell.ydr, <name>_map.ymap
  out         output folder
  shell       {"mesh": visual .obj, "collision": optional simpler .obj (default the mesh), "thin_band": make_ybn option}
  rooms       [{"name", "bbMin", "bbMax", "flags" (default 96), "timecycle" (default none), "floorId" (0)}]  limbo is added as 0
  portals     [{"from": room name, "to": room name or "limbo", "corners": [[x,y,z] x4], "flags" (default 64)}]
  entities    [{"archetype", "pos": [x,y,z], "heading": deg, "room": name, "on_floor": z}]   the shell is entity 0, attached
              to limbo; on_floor puts the archetype's bbMin.z on that height (prop origins are not always at the base)
  entity_sets [{"name", "entities": [same as entities]}]   (vanilla never switches a set on in the ymap: a script must)
  at          {"x", "y", "z", "heading"} world placement of the interior origin (z is used as given)
  lod_dist    MLO and instance lodDist (default 100)
  declared    {"archetype": [[minx,miny,minz],[maxx,maxy,maxz]]} sizes for archetypes nobody can read (avoid)
  wall_m      largest room overlap allowed where a portal joins two rooms (default 0.3)
Exit 0 only when the gate passes. Writes <out>/gate.json, report.json (seconds per step), preview.png, stream/.
"""
import copy
import json
import math
import os
import re
import subprocess
import sys
import time

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import mapkit  # noqa: E402
import mlo_gate  # noqa: E402  building checks (ref): textures, glass, windows, doors in collision, floors, timecycles, site
from mlo_gate import base_arch_xml, inject, site_data  # noqa: E402,F401


def gate_more(g, m, rb, shell, spec, base):
    return mlo_gate.gate_more(g, m, rb, shell, spec, base, sys.modules[__name__])

PROP = os.path.join(os.path.dirname(HERE), '..', '..', 'prop-forge', 'pipeline', 'scripts', 'build_prop.py')
MAKE_YBN = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', '..')).replace(os.sep, '/') + '/tools/mapcol/make_ybn.py'
EXE = os.path.dirname(mapkit.EXE) + '/MapMlo.exe'

# Values seen in the base game (map_mlo.py vref, Steam GTA V build: 391 MLO archetypes,
# 1293 rooms, 2817 portals, 763 MLO instances, 370 MLO ybns). Count in brackets.
VAN = {
    'mlo_flags': {0},                      # CMloArchetypeDef base flags [391/391]
    'room_flags': {96, 111, 99, 108, 0, 367, 107, 608, 104, 364},  # 10 most common [1208/1293]; 96 = limbo [391/391]
    'portal_flags': {64, 0, 9, 8, 74, 73, 66, 8192, 2, 1, 8256, 260},  # 12 most common [2564/2817]
    'inst_flags': {1572864, 1572872, 1572873, 1572865},  # CMloInstanceDef flags [763/763]
    'entity_flags': {1572864, 18350082, 18350080, 1572896, 1572866, 1835040, 18350114, 1572898},
    'content_flags': {73, 9},              # ymap holding an MLO instance [763/763]
}
TOL_V = 0.005   # read-back values (m)
TOL_EDGE = 0.05  # portal edges on the shell (m)
TOL_BOX = 0.05  # entity / room containment (m)


# ---------------------------------------------------------------- small helpers

def _f(v):
    return ('%.6f' % float(v)).rstrip('0').rstrip('.') or '0'


def mapmlo(*args):
    src = os.path.join(HERE, 'MapMlo.cs')
    if not (os.path.exists(EXE) and os.path.getmtime(EXE) >= os.path.getmtime(src)):
        fw = os.path.dirname(mapkit.CSC)
        refs = ['-r:' + mapkit.CW_DIR + '/' + d for d in ('CodeWalker.Core.dll', 'SharpDX.dll', 'SharpDX.Mathematics.dll')]
        r = subprocess.run([mapkit.CSC, '-nologo', '-optimize', '-nowarn:1701,1702'] + refs + ['-r:' + fw + '/netstandard.dll', '-r:System.Xml.dll', '-out:' + EXE, src],
                           capture_output=True, text=True)
        if r.returncode != 0:
            raise RuntimeError('MapMlo compile failed: ' + r.stdout[-2000:])
    r = subprocess.run([EXE, mapkit.CW_DIR] + [str(a) for a in args], capture_output=True, text=True)
    return r.returncode, r.stdout.strip() + r.stderr.strip()


def read_obj(path):
    """OBJ (Y-up) -> Z-up verts as Blender's importer and so the .ydr see them: (x, y, z) -> (x, -z, y)."""
    v, f = [], []
    for ln in open(path, encoding='utf-8', errors='replace'):
        p = ln.split()
        if not p:
            continue
        if p[0] == 'v':
            x_, y_, z_ = (float(x) for x in p[1:4])
            v.append([x_, -z_, y_])
        elif p[0] == 'f':
            idx = [int(x.split('/')[0]) for x in p[1:]]
            idx = [i - 1 if i > 0 else len(v) + i for i in idx]
            for k in range(1, len(idx) - 1):
                f.append([idx[0], idx[k], idx[k + 1]])
    return np.array(v, float), np.array(f, int)


def pt_tri_dist(P, T):
    """Distance from each point (m,3) to the nearest triangle (n,3,3) (Ericson's closest point, vectorised)."""
    P = np.asarray(P, float)[:, None, :]
    a, b, c = T[None, :, 0], T[None, :, 1], T[None, :, 2]
    ab, ac, ap = b - a, c - a, P - a
    d1, d2 = (ab * ap).sum(-1), (ac * ap).sum(-1)
    bp = P - b
    d3, d4 = (ab * bp).sum(-1), (ac * bp).sum(-1)
    cp = P - c
    d5, d6 = (ab * cp).sum(-1), (ac * cp).sum(-1)
    va, vb, vc = d3 * d6 - d5 * d4, d5 * d2 - d1 * d6, d1 * d4 - d3 * d2
    den = va + vb + vc
    den = np.where(np.abs(den) < 1e-12, 1e-12, den)
    v, w = vb / den, vc / den
    q = a + ab * v[..., None] + ac * w[..., None]
    with np.errstate(divide='ignore', invalid='ignore'):
        cases = [
            ((d1 <= 0) & (d2 <= 0), a),
            ((d3 >= 0) & (d4 <= d3), b),
            ((d6 >= 0) & (d5 <= d6), c),
            ((vc <= 0) & (d1 >= 0) & (d3 <= 0), a + ab * np.clip(d1 / (d1 - d3), 0, 1)[..., None]),
            ((vb <= 0) & (d2 >= 0) & (d6 <= 0), a + ac * np.clip(d2 / (d2 - d6), 0, 1)[..., None]),
            ((va <= 0) & ((d4 - d3) >= 0) & ((d5 - d6) >= 0), b + (c - b) * np.clip((d4 - d3) / ((d4 - d3) + (d5 - d6)), 0, 1)[..., None]),
        ]
    for cond, val in reversed(cases):
        q = np.where(cond[..., None], val, q)
    return np.linalg.norm(P - q, axis=-1).min(1)


def box_inside(lo, hi, blo, bhi, tol):
    return bool((np.asarray(lo) >= np.asarray(blo) - tol).all() and (np.asarray(hi) <= np.asarray(bhi) + tol).all())


def ent_box(bb, pos, heading):
    c = mapkit.box_corners(bb[0], bb[1], pos, mapkit.quat_heading(heading))
    return c.min(0), c.max(0)


def portal_normal(c):
    c = np.asarray(c, float)
    n = np.cross(c[1] - c[0], c[2] - c[0])
    if np.linalg.norm(n) < 1e-9:
        n = np.cross(c[2] - c[0], c[3] - c[0])
    return n / max(np.linalg.norm(n), 1e-12)


# ---------------------------------------------------------------- XML writers

def ent_xml(e, ind):
    q = mapkit.quat_heading(e.get('heading', 0.0))  # inside an MLO the rotation is stored as is (skill trap list)
    s = ' ' * ind
    return '\n'.join([s + '<Item type="CEntityDef">', s + ' <archetypeName>%s</archetypeName>' % e['archetype'],
                      s + ' <flags value="%d" />' % e.get('flags', 1572864), s + ' <guid value="%d" />' % e['guid'],
                      s + ' <position x="%s" y="%s" z="%s" />' % tuple(_f(v) for v in e['pos']),
                      s + ' <rotation x="%s" y="%s" z="%s" w="%s" />' % tuple(_f(v) for v in q),
                      s + ' <scaleXY value="1" />', s + ' <scaleZ value="1" />', s + ' <parentIndex value="-1" />',
                      s + ' <lodDist value="%s" />' % _f(e.get('lod', 50)), s + ' <childLodDist value="0" />',
                      s + ' <lodLevel>LODTYPES_DEPTH_ORPHANHD</lodLevel>', s + ' <numChildren value="0" />',
                      s + ' <priorityLevel>PRI_REQUIRED</priorityLevel>', s + ' <extensions />',
                      s + ' <ambientOcclusionMultiplier value="255" />', s + ' <artificialAmbientOcclusion value="255" />',
                      s + ' <tintValue value="0" />', s + '</Item>'])


def v3(tag, v, ind):
    return ' ' * ind + '<%s x="%s" y="%s" z="%s" />' % (tag, _f(v[0]), _f(v[1]), _f(v[2]))


def ytyp_xml(m, shell_item):
    """m: the resolved model (see build_model)."""
    L = ['<?xml version="1.0" encoding="UTF-8"?>', '<CMapTypes>', ' <extensions />', ' <archetypes>', shell_item,
         '  <Item type="CMloArchetypeDef">', '   <lodDist value="%s" />' % _f(m['lod']), '   <flags value="0" />',
         '   <specialAttribute value="0" />', v3('bbMin', (0, 0, 0), 3), v3('bbMax', (0, 0, 0), 3), v3('bsCentre', (0, 0, 0), 3),
         '   <bsRadius value="0" />', '   <hdTextureDist value="5" />', '   <name>%s</name>' % m['name'], '   <textureDictionary />',
         '   <clipDictionary />', '   <drawableDictionary />', '   <physicsDictionary>%s</physicsDictionary>' % m['name'],
         '   <assetType>ASSET_TYPE_ASSETLESS</assetType>', '   <assetName>%s</assetName>' % m['name'], '   <extensions />',
         '   <mloFlags value="0" />', '   <entities>']
    L += [ent_xml(e, 4) for e in m['entities']]
    L += ['   </entities>', '   <rooms itemType="CMloRoomDef">']
    for r in m['rooms']:
        L += ['    <Item>', '     <name>%s</name>' % r['name'], v3('bbMin', r['bbMin'], 5), v3('bbMax', r['bbMax'], 5), '     <blend value="1" />',
              ('     <timecycleName>%s</timecycleName>' % r['timecycle']) if r.get('timecycle') else '     <timecycleName />',
              '     <secondaryTimecycleName />', '     <flags value="%d" />' % r['flags'], '     <portalCount value="%d" />' % r['portalCount'],
              '     <floorId value="%d" />' % r.get('floorId', 0), '     <exteriorVisibiltyDepth value="-1" />',
              ('     <attachedObjects>%s</attachedObjects>' % ' '.join(map(str, r['attached']))) if r['attached'] else '     <attachedObjects />',
              '    </Item>']
    L += ['   </rooms>', '   <portals itemType="CMloPortalDef">']
    for p in m['portals']:
        L += ['    <Item>', '     <roomFrom value="%d" />' % p['from'], '     <roomTo value="%d" />' % p['to'], '     <flags value="%d" />' % p['flags'],
              '     <mirrorPriority value="0" />', '     <opacity value="0" />', '     <audioOcclusion value="0" />', '     <corners>']
        L += ['      <Item>%s, %s, %s, NaN</Item>' % tuple(_f(v) for v in c) for c in p['corners']]
        att = p.get('attached') or []
        L += ['     </corners>', ('     <attachedObjects>%s</attachedObjects>' % ' '.join(map(str, att))) if att else '     <attachedObjects />', '    </Item>']
    L += ['   </portals>']
    if m['sets']:
        L += ['   <entitySets itemType="CMloEntitySet">']
        for s in m['sets']:
            L += ['    <Item>', '     <name>%s</name>' % s['name'], '     <locations>%s</locations>' % ' '.join(str(e['room_i']) for e in s['entities']),
                  '     <entities>'] + [ent_xml(e, 6) for e in s['entities']] + ['     </entities>', '    </Item>']
        L += ['   </entitySets>']
    else:
        L += ['   <entitySets itemType="CMloEntitySet" />']
    L += ['   <timeCycleModifiers itemType="CMloTimeCycleModifier" />', '  </Item>', ' </archetypes>', ' <name>%s</name>' % m['name'],
          ' <dependencies />', ' <compositeEntityTypes itemType="CCompositeEntityType" />', '</CMapTypes>']
    return '\n'.join(L) + '\n'


def ymap_xml(m):
    i = m['inst']
    L = ['<?xml version="1.0" encoding="UTF-8"?>', '<CMapData>', ' <name>%s</name>' % m['ymap'], ' <parent />', ' <flags value="0" />',
         ' <contentFlags value="73" />', v3('streamingExtentsMin', i['smin'], 1), v3('streamingExtentsMax', i['smax'], 1),
         v3('entitiesExtentsMin', i['emin'], 1), v3('entitiesExtentsMax', i['emax'], 1), ' <entities>', '  <Item type="CMloInstanceDef">',
         '   <archetypeName>%s</archetypeName>' % m['name'], '   <flags value="1572864" />', '   <guid value="%d" />' % mapkit.joaat(m['name'] + '_instance'),
         v3('position', i['pos'], 3), '   <rotation x="%s" y="%s" z="%s" w="%s" />' % tuple(_f(v) for v in i['rot']), '   <scaleXY value="1" />',
         '   <scaleZ value="1" />', '   <parentIndex value="-1" />', '   <lodDist value="%s" />' % _f(m['lod']), '   <childLodDist value="0" />',
         '   <lodLevel>LODTYPES_DEPTH_ORPHANHD</lodLevel>', '   <numChildren value="0" />', '   <priorityLevel>PRI_REQUIRED</priorityLevel>',
         '   <extensions />', '   <ambientOcclusionMultiplier value="255" />', '   <artificialAmbientOcclusion value="255" />', '   <tintValue value="0" />',
         '   <groupId value="0" />', '   <floorId value="0" />', '   <defaultEntitySets />', '   <numExitPortals value="%d" />' % i['exits'],
         '   <MLOInstflags value="0" />', '  </Item>', ' </entities>', ' <containerLods itemType="rage__fwContainerLodDef" />',
         ' <boxOccluders itemType="BoxOccluder" />', ' <occludeModels itemType="OccludeModel" />', ' <physicsDictionaries />', ' <instancedData>',
         '  <ImapLink />', '  <PropInstanceList itemType="rage__fwPropInstanceListDef" />', '  <GrassInstanceList itemType="rage__fwGrassInstanceListDef" />',
         ' </instancedData>', ' <timeCycleModifiers itemType="CTimeCycleModifier" />', ' <carGenerators itemType="CCarGen" />', ' <LODLightsSOA>',
         '  <direction itemType="FloatXYZ" />', '  <falloff />', '  <falloffExponent />', '  <timeAndStateFlags />', '  <hash />', '  <coneInnerAngle />',
         '  <coneOuterAngleOrCapExt />', '  <coronaIntensity />', ' </LODLightsSOA>', ' <DistantLODLightsSOA>', '  <position itemType="FloatXYZ" />',
         '  <RGBI />', '  <numStreetLights value="0" />', '  <category value="0" />', ' </DistantLODLightsSOA>', ' <block>', '  <version value="0" />',
         '  <flags value="0" />', '  <name>%s</name>' % m['ymap'], '  <exportedBy>infrontofx map-forge map_mlo</exportedBy>', '  <owner />', '  <time />',
         ' </block>', '</CMapData>']
    return '\n'.join(L) + '\n'


def ymf_xml(m, ityps):
    """Pack manifest for one MLO (ref), the shape of a community MLO that works in game: imap -> MLO ytyp and ytyp ->
    the base-game ytyps its entities use, both INTERIOR_DATA; Interiors -> the MLO's bounds (the .ybn named like the MLO)."""
    deps = ''.join('    <Item>%s</Item>\n' % t for t in ityps)
    return ('<?xml version="1.0" encoding="UTF-8"?>\n<CPackFileMetaData>\n <MapDataGroups itemType="CMapDataGroup" />\n'
            ' <HDTxdBindingArray itemType="CHDTxdAssetBinding" />\n <imapDependencies itemType="CImapDependency" />\n'
            ' <imapDependencies_2 itemType="CImapDependencies">\n  <Item>\n   <imapName>%s</imapName>\n   <manifestFlags>INTERIOR_DATA</manifestFlags>\n'
            '   <itypDepArray>\n    <Item>%s</Item>\n   </itypDepArray>\n  </Item>\n </imapDependencies_2>\n'
            ' <itypDependencies_2 itemType="CItypDependencies">\n  <Item>\n   <itypName>%s</itypName>\n   <manifestFlags>INTERIOR_DATA</manifestFlags>\n'
            '%s  </Item>\n </itypDependencies_2>\n <Interiors itemType="CInteriorBoundsFiles">\n  <Item>\n   <Name>%s</Name>\n   <Bounds>\n'
            '    <Item>%s</Item>\n   </Bounds>\n  </Item>\n </Interiors>\n</CPackFileMetaData>\n') % (
        m['ymap'], m['name'], m['name'], ('   <itypDepArray>\n%s   </itypDepArray>\n' % deps) if deps else '   <itypDepArray />\n', m['name'], m['name'])


def base_ityps(names):
    """Base-game .ytyp names that hold these archetypes, from map_catalog's index (source 'vanilla')."""
    # shortcut: an archetype the catalog lacks is left out of the dependency list; upgrade if an entity is missing in game
    import sqlite3
    import map_catalog
    if not os.path.exists(map_catalog.DB):
        return []
    con = sqlite3.connect(map_catalog.DB)
    out = set()
    for n in names:
        r = con.execute("SELECT ytyp FROM arch WHERE name = ? AND source = 'vanilla' AND ytyp <> ''", (n,)).fetchone()
        if r:
            out.add(re.sub(r'\.ytyp$', '', r[0]))
    con.close()
    return sorted(out)


def ymf_check(path, m):
    """(ok, detail): the manifest read back by CodeWalker marks the MLO imap INTERIOR_DATA with the MLO ytyp and binds the
    MLO's bounds. Without it the game registers no interior proxy and the client crashes when the instance streams in
    (null write at GTA5_b3889+93AFD7; ref runs)."""
    if not os.path.exists(path):
        return False, 'no %s' % os.path.basename(path)
    x = os.path.dirname(os.path.dirname(os.path.abspath(path))) + '/' + os.path.basename(path) + '.rb.xml'  # beside stream/, never in it
    mapkit.bin2xml(path, x)
    t = open(x, encoding='utf-8').read()

    def H(n):
        return '(?:hash_%08X|%s)' % (mapkit.joaat(n), re.escape(n))
    im = re.search(r'<imapName>%s</imapName>\s*<manifestFlags>([^<]*)</manifestFlags>\s*<itypDepArray>(.*?)</itypDepArray>' % H(m['ymap']), t, re.S)
    ok_imap = bool(im) and 'INTERIOR_DATA' in im.group(1) and re.search(r'<Item>%s</Item>' % H(m['name']), im.group(2)) is not None
    ok_int = re.search(r'<Name>%s</Name>\s*<Bounds>\s*<Item>%s</Item>' % (H(m['name']), H(m['name'])), t) is not None
    return ok_imap and ok_int, 'CodeWalker read-back: imap %s INTERIOR_DATA -> ytyp %s: %s; Interiors %s -> its bounds: %s' % (
        m['ymap'], m['name'], ok_imap, m['name'], ok_int)


# ---------------------------------------------------------------- model: spec + measured shell -> what goes in the files

def build_model(spec, shell):
    """shell: {'archetype', 'shift' (ydr origin in interior space), 'box' (interior space), 'bb' (model space)}."""
    name = spec['name']
    rooms = [{'name': 'limbo', 'bbMin': shell['box'][0], 'bbMax': shell['box'][1], 'flags': 96, 'attached': []}]
    for r in spec['rooms']:
        rooms.append({'name': r['name'], 'bbMin': list(r['bbMin']), 'bbMax': list(r['bbMax']), 'flags': r.get('flags', 96),
                      'timecycle': r.get('timecycle'), 'floorId': r.get('floorId', 0), 'attached': []})
    idx = {r['name']: i for i, r in enumerate(rooms)}
    parts = shell.get('parts') or [{'archetype': shell['archetype'], 'shift': shell['shift'], 'room': 'limbo'}]
    ents = [{'archetype': p['archetype'], 'pos': list(p['shift']), 'heading': 0.0, 'room': p.get('room', 'limbo'), 'lod': spec.get('lod_dist', 100)} for p in parts]
    ents += [dict(e) for e in spec.get('entities', [])]
    portals = []
    pidx = {}
    for k, p in enumerate(spec.get('portals', [])):
        pidx[p.get('name', k)] = pidx[k] = k
        portals.append({'from': idx.get(p['from'], -1), 'to': idx.get(p['to'], -1), 'flags': p.get('flags', 64), 'corners': [list(c) for c in p['corners']],
                        'kind': p.get('kind', 'door'), 'name': p.get('name', str(k)), 'attached': []})
    for k, e in enumerate(ents):
        e['guid'] = mapkit.joaat('%s_e%d' % (name, k))
        if 'portal' in e:  # doors and the like: attached to the portal they sit in (base game: 759 portals carry objects)
            e['portal_i'] = pidx.get(e['portal'], -1)
            e['room_i'] = 0 if e['portal_i'] >= 0 else -1
            if e['portal_i'] >= 0:
                portals[e['portal_i']]['attached'].append(k)
            continue
        e['room_i'] = idx.get(e.get('room'), -1)
        if e['room_i'] >= 0:
            rooms[e['room_i']]['attached'].append(k)
    for i, r in enumerate(rooms):
        r['portalCount'] = sum(1 for p in portals if i in (p['from'], p['to']))
    sets = []
    for s in spec.get('entity_sets', []):
        se = [dict(e) for e in s['entities']]
        for k, e in enumerate(se):
            e['guid'] = mapkit.joaat('%s_%s_%d' % (name, s['name'], k))
            e['room_i'] = idx.get(e.get('room'), -1)
        sets.append({'name': s['name'], 'entities': se})
    at = spec['at']
    lod = spec.get('lod_dist', 100)
    q = mapkit.quat_heading(at.get('heading', 0.0))
    corners = mapkit.box_corners(shell['box'][0], shell['box'][1], (at['x'], at['y'], at['z']), q)
    smin, smax, emin, emax = mapkit.extents([{'corners': corners, 'lod': lod}])
    # CMloInstanceDef rotation is stored as is: the game and CodeWalker apply it unconjugated (ref rays: the conjugate
    # stood the citadel at +15 instead of -15; ref hall 116 deg off). Only CEntityDef rows outside an MLO store the conjugate.
    rot = mapkit.ymap_rot(q) if spec.get('_inst_conj') else q  # '_inst_conj': mutation test, the old conjugated write
    inst = {'pos': [at['x'], at['y'], at['z']], 'rot': list(rot), 'heading': at.get('heading', 0.0), 'smin': smin.tolist(), 'smax': smax.tolist(), 'emin': emin.tolist(),
            'emax': emax.tolist(), 'exits': sum(1 for p in portals if p['to'] == 0)}
    return {'name': name, 'ymap': name + '_map', 'lod': lod, 'rooms': rooms, 'portals': portals, 'entities': ents, 'sets': sets, 'inst': inst}


# ---------------------------------------------------------------- gate

class Gate:
    def __init__(self):
        self.checks = []

    def add(self, name, ok, detail, level='hard'):
        self.checks.append({'check': name, 'ok': bool(ok), 'level': level, 'detail': detail})
        return ok

    @property
    def passed(self):
        return all(c['ok'] for c in self.checks if c['level'] == 'hard')


def gate(m, rb, shell, arch_bb, vis_tris, col_mesh_tris):
    """m: model written; rb: MapMlo read-back JSON; shell: measured shell; arch_bb: {hash: (min, max)} model-space boxes;
    vis_tris: shell .ydr triangles in interior space (CodeWalker read); col_mesh_tris: triangle count given to make_ybn."""
    g = Gate()
    files = {f['kind']: f for f in rb['files']}
    ok = all(k in files for k in ('ytyp', 'ymap', 'ybn'))
    g.add('readback', ok, 'CodeWalker typed read of ytyp, ymap, ybn: %s' % sorted(files))
    if not ok:
        return g
    yt, ym, yb = files['ytyp'], files['ymap'], files['ybn']
    mh = mapkit.joaat(m['name'])
    mlos = [x for x in yt['mlos'] if x['hash'] == mh]
    if not g.add('mlo archetype', len(mlos) == 1, '%d CMloArchetypeDef named %s (hash %d) in the ytyp' % (len(mlos), m['name'], mh)):
        return g
    x = mlos[0]
    g.add('mlo fields as base game', x['flags'] in VAN['mlo_flags'] and x['assetType'] == 'ASSET_TYPE_ASSETLESS' and x['physicsDictionary'] == mh and
          x['bbMin'] == [0, 0, 0] and x['bbMax'] == [0, 0, 0],
          'flags %d, %s, physicsDictionary = name: %s, bb zero (base game: flags 0, assetless, physicsDictionary = name, bb 0 in 391/391)' % (
              x['flags'], x['assetType'], x['physicsDictionary'] == mh))
    # rooms
    R = x['rooms']
    okr = len(R) == len(m['rooms'])
    dev = 0.0
    for a, b in zip(R, m['rooms']):
        okr &= a['name'] == b['name'] and a['flags'] == b['flags'] and a['portalCount'] == b['portalCount'] and a['attached'] == b['attached']
        dev = max(dev, float(np.abs(np.array(a['bbMin']) - b['bbMin']).max()), float(np.abs(np.array(a['bbMax']) - b['bbMax']).max()))
    g.add('rooms read back', okr and dev <= TOL_V, '%d rooms (incl. limbo), names/flags/portalCount/attachedObjects equal, boxes within %.4f m' % (len(R), dev))
    g.add('limbo room 0', R and R[0]['name'] == 'limbo' and R[0]['flags'] == 96, 'room 0 "%s" flags %s (base game: "limbo", 96 in 391/391)' % (
        R[0]['name'] if R else '-', R[0]['flags'] if R else '-'))
    badf = [r['name'] for r in R if r['flags'] not in VAN['room_flags']]
    g.add('room flags seen in game', not badf, 'room flags %s; not among the 10 common base-game values: %s' % ([r['flags'] for r in R], badf))
    P = x['portals']
    touch = [sum(1 for p in P if i in (p['from'], p['to'])) for i in range(len(R))]
    g.add('portalCount = portals touching', touch == [r['portalCount'] for r in R], 'per room %s, counted %s (base game 1684/1684)' % (
        [r['portalCount'] for r in R], touch))
    # portals
    okp = len(P) == len(m['portals'])
    dev = 0.0
    for a, b in zip(P, m['portals']):
        okp &= a['from'] == b['from'] and a['to'] == b['to'] and a['flags'] == b['flags'] and len(a['corners']) == 4 and a['attached'] == b.get('attached', [])
        if len(a['corners']) == 4:
            dev = max(dev, float(np.abs(np.array(a['corners']) - np.array(b['corners'])).max()))
    g.add('portals read back', okp and dev <= TOL_V, '%d portals, from/to/flags equal, 4 corners each within %.4f m' % (len(P), dev))
    badpf = [p['flags'] for p in P if p['flags'] not in VAN['portal_flags']]
    g.add('portal flags seen in game', not badpf, 'portal flags %s' % [p['flags'] for p in P])
    nR = len(R)
    shell_lo, shell_hi = np.array(shell['box'][0]), np.array(shell['box'][1])
    for k, p in enumerate(P):
        c = np.array(p['corners'], float)
        tag = 'portal %d (%s -> %s)' % (k, R[p['from']]['name'] if p['from'] < nR else p['from'], R[p['to']]['name'] if p['to'] < nR else p['to'])
        valid = p['from'] < nR and p['to'] < nR and p['from'] != p['to']
        g.add(tag + ' rooms', valid and p['from'] != 0,
              'roomFrom %d roomTo %d: from must be a real room (base game: no portal starts in limbo, 0 of 2817; exterior portals are from room -> 0, 1654/1654)' % (
                  p['from'], p['to']))
        if len(c) != 4:
            continue
        n = portal_normal(c)
        ce = c.mean(0)
        planar = float(np.abs((c - ce) @ n).max())
        area = 0.5 * np.linalg.norm(np.cross(c[2] - c[0], c[3] - c[1]))
        g.add(tag + ' planar', planar <= 0.001 and area > 0.05, 'corners off their plane by %.4f m (limit 0.001; base game max 0.0001), area %.2f m2' % (planar, area))
        edge_pts = np.array([c[i] + (c[(i + 1) % 4] - c[i]) * t for i in range(4) for t in (0.0, 0.25, 0.5, 0.75)])
        de = pt_tri_dist(edge_pts, vis_tris)
        g.add(tag + ' on the door opening', float(de.max()) <= TOL_EDGE,
              'portal outline (corners + 3 points per edge) to the shell mesh: max %.3f m (limit %.2f): the outline follows the opening edges' % (float(de.max()), TOL_EDGE))
        uv = [(u, v) for u in (0.2, 0.4, 0.6, 0.8) for v in (0.2, 0.4, 0.6, 0.8)]
        inner = np.array([(1 - u) * (1 - v) * c[0] + u * (1 - v) * c[1] + u * v * c[2] + (1 - u) * v * c[3] for u, v in uv])
        ray = np.array([ce + n * t for t in np.linspace(-0.3, 0.3, 13)])
        if k >= len(m['portals']) or m['portals'][k].get('kind', 'door') == 'door':   # windows: glass checks in gate_more
            di = pt_tri_dist(np.vstack([inner, ray]), vis_tris)
            g.add(tag + ' opening is open', float(di.min()) > TOL_EDGE,
                  'nearest shell surface to the portal inside (16 points) and 0.3 m through it: %.3f m (must be > %.2f): no wall fills the portal' % (float(di.min()), TOL_EDGE))
        if valid:
            okin = True
            for ri in (p['from'], p['to']):
                if ri == 0:
                    continue
                r = R[ri]
                okin &= box_inside(c.min(0), c.max(0), r['bbMin'], r['bbMax'], TOL_BOX)
            g.add(tag + ' inside its rooms', okin, 'all corners within %.2f m of the room box(es) it joins (house rule; base game boxes are looser)' % TOL_BOX)
            if p['to'] == 0 and p['from'] != 0:
                rc = (np.array(R[p['from']]['bbMin']) + R[p['from']]['bbMax']) / 2
                out = float(n @ (ce - rc)) > 0
                g.add(tag + ' faces outward', out, 'corner order turns the normal %s the room (base game: outward in 1495 of 1652 exterior portals)' % (
                    'out of' if out else 'into'), level='soft')
    # rooms inside the shell, no overlap except a wall at a portal
    wall = m.get('wall_m', 0.3)
    bad_in, bad_ov = [], []
    for i in range(1, nR):
        if not box_inside(R[i]['bbMin'], R[i]['bbMax'], shell_lo, shell_hi, TOL_BOX) or not (np.array(R[i]['bbMin']) < R[i]['bbMax']).all():
            bad_in.append(R[i]['name'])
        for j in range(i + 1, nR):
            o = np.minimum(R[i]['bbMax'], R[j]['bbMax']) - np.maximum(R[i]['bbMin'], R[j]['bbMin'])
            if (o > TOL_V).all():
                joined = any({p['from'], p['to']} == {i, j} for p in P)
                if not (joined and o.min() <= wall):
                    bad_ov.append('%s/%s %.2f m' % (R[i]['name'], R[j]['name'], o.min()))
    g.add('rooms inside the shell', not bad_in, 'room boxes within %.2f m of the shell box %s..%s; outside: %s' % (
        TOL_BOX, np.round(shell_lo, 2).tolist(), np.round(shell_hi, 2).tolist(), bad_in))
    g.add('rooms do not overlap', not bad_ov, 'overlaps beyond a %.2f m wall at a joining portal: %s (house rule; base game boxes overlap often)' % (wall, bad_ov))
    # entities
    E = x['entities']
    oke = len(E) == len(m['entities'])
    dev = 0.0
    for a, b in zip(E, m['entities']):
        oke &= a['hash'] == mapkit.joaat(b['archetype'])
        dev = max(dev, float(np.abs(np.array(a['pos']) - b['pos']).max()), float(np.abs(np.array(a['rot']) - mapkit.quat_heading(b.get('heading', 0))).max()))
    g.add('entities read back', oke and dev <= TOL_V, '%d entities, archetype hashes equal, position/rotation within %.4f' % (len(E), dev))
    att = [0] * len(E)
    for r in R:
        for k in r['attached']:
            if k < len(att):
                att[k] += 1
    for p in P:
        for k in p['attached']:
            if k < len(att):
                att[k] += 1
    g.add('each entity attached once', all(a == 1 for a in att), 'attachments per entity %s (base game: 56085 once, 991 never, 0 twice)' % att)
    badf = [e['flags'] for e in E if e['flags'] not in VAN['entity_flags']]
    g.add('entity flags seen in game', not badf, 'entity flags %s' % sorted({e['flags'] for e in E}))
    limbo_h = {mapkit.joaat(a) for a in (shell.get('limbo') or [shell['archetype']])}
    known = {mapkit.joaat(e['archetype']): e['archetype'] for e in m['entities'] + [x for s in m['sets'] for x in s['entities']]}
    portal_of = {k: pi for pi, p in enumerate(P) for k in p['attached']}

    def place_check(label, ents, rooms_of, portals_too=False):
        bad, miss = [], []
        for k, e in enumerate(ents):
            bb = arch_bb.get(e['hash'])
            e = dict(e, name=known.get(e['hash'], e['name']))
            if bb is None:
                miss.append(e['name'])
                continue
            q = e['rot']
            c = mapkit.box_corners(bb[0], bb[1], e['pos'], q)
            lo, hi = c.min(0), c.max(0)
            if portals_too and k in portal_of:  # an object on a portal (a door) sits in that opening
                pc = np.array(P[portal_of[k]]['corners'], float)
                pn, pce = portal_normal(pc), pc.mean(0)
                ce = (lo + hi) / 2
                off = abs(float((ce - pce) @ pn))
                inside = box_inside(lo, hi, pc.min(0) - np.abs(pn) * 0.3, pc.max(0) + np.abs(pn) * 0.3, 0.15)
                if off > 0.3 or not inside:
                    bad.append('%s box %s..%s not in the opening of portal %d (%.2f m off its plane)' % (e['name'], np.round(lo, 2).tolist(), np.round(hi, 2).tolist(), portal_of[k], off))
                continue
            ri = rooms_of(k)
            if ri == 0:
                if e['hash'] not in limbo_h:
                    bad.append('%s attached to limbo' % e['name'])
                continue
            if ri is None or ri >= nR:
                bad.append('%s in no room' % e['name'])
                continue
            r = R[ri]
            if not box_inside(lo, hi, r['bbMin'], r['bbMax'], TOL_BOX):
                where = [R[j]['name'] for j in range(1, nR) if box_inside(lo, hi, R[j]['bbMin'], R[j]['bbMax'], TOL_BOX)]
                bad.append('%s box %s..%s not inside room %s (inside: %s)' % (e['name'], np.round(lo, 2).tolist(), np.round(hi, 2).tolist(), r['name'], where or 'none'))
        g.add(label, not bad and not miss, ('every entity box inside the room it is attached to (%.2f m); ' % TOL_BOX) + '; '.join(bad + ['no size for ' + n for n in miss])[:600])

    room_of = {k: i for i, r in enumerate(R) for k in r['attached']}
    place_check('entities inside their room', E, room_of.get, portals_too=True)
    for s, ms in zip(x['entitySets'], m['sets']):
        g.add('entity set %s' % ms['name'], s['name'] in (ms['name'], str(mapkit.joaat(ms['name']))) and len(s['locations']) == s['entityCount'] == len(ms['entities']) and
              s['locations'] == [e['room_i'] for e in ms['entities']],
              'name, %d entities, locations %s (base game: locations = entities in 2216/2216 sets)' % (s['entityCount'], s['locations']))
        place_check('entity set %s inside rooms' % ms['name'], s['entities'], lambda k, s=s: s['locations'][k] if k < len(s['locations']) else None)
    g.add('entity sets read back', len(x['entitySets']) == len(m['sets']), '%d sets' % len(x['entitySets']))
    # collision
    rt = {int(k): v for k, v in yb['roomTris'].items()}
    floors = [i for i in range(1, nR) if rt.get(i, [0, 0])[1] > 0]
    g.add('collision read back', yb['triangles'] > 0 and box_inside(yb['boxMin'], yb['boxMax'], shell_lo, shell_hi, TOL_BOX),
          '%d triangles (mesh had %d), box %s..%s in interior space inside the shell box (base game: MLO ybn local in 369/370)' % (
              yb['triangles'], col_mesh_tris, np.round(yb['boxMin'], 2).tolist(), np.round(yb['boxMax'], 2).tolist()))
    g.add('collision room ids', max(rt) < nR and len(floors) == nR - 1,
          'triangles per room id %s ([all, facing up]); every real room needs floor triangles with its id' % yb['roomTris'])
    # ymap
    I = ym['mlo']
    if g.add('ymap MLO instance', len(I) == 1 and I[0]['hash'] == mh == x['hash'], '%d CMloInstanceDef, archetype hash %s = ytyp MLO hash %d' % (
            len(I), I[0]['hash'] if I else '-', x['hash'])):
        i = I[0]
        dv = max(float(np.abs(np.array(i['pos']) - m['inst']['pos']).max()), float(np.abs(np.array(i['rot']) - m['inst']['rot']).max()))
        g.add('instance placement', dv <= TOL_V, 'position and stored rotation equal the spec within %.4f' % dv)
        # independent of the writer: CodeWalker's world orientation of the instance must be the spec heading (q = -q)
        qh = np.array(mapkit.quat_heading(m['inst']['heading']))
        o = np.array(i.get('orient') or [9, 9, 9, 9], float)
        do = min(float(np.abs(o - qh).max()), float(np.abs(o + qh).max()))
        g.add('instance orientation', do <= TOL_V, 'CodeWalker world orientation %s vs heading %s -> %s: off by %.4f (stored conjugated = mirrored heading in game)' % (
            np.round(o, 4).tolist(), _f(m['inst']['heading']), np.round(qh, 4).tolist(), do))
        g.add('instance flags as base game', i['flags'] in VAN['inst_flags'] and i['MLOInstflags'] == 0 and i['lodLevel'] == 'LODTYPES_DEPTH_ORPHANHD' and
              i['parentIndex'] == -1 and abs(i['lodDist'] - x['lodDist']) < 0.01 and ym['contentFlags'] in VAN['content_flags'],
              'flags %d, MLOInstflags %d, %s, parent %d, lodDist %s = MLO lodDist %s, ymap contentFlags %d (base game: flags 1572864/1572872, '
              'MLOInstflags 0 in 714/763, contentFlags 73/9, lodDist equal in 628/763)' % (
                  i['flags'], i['MLOInstflags'], i['lodLevel'], i['parentIndex'], _f(i['lodDist']), _f(x['lodDist']), ym['contentFlags']))
        de = max(float(np.abs(np.array(ym[k]) - m['inst'][k]).max()) for k in ('smin', 'smax', 'emin', 'emax'))
        g.add('ymap extents', de <= 0.01, 'entities/streaming extents = shell box placed (+ lodDist) within %.4f m' % de)
        g.add('numExitPortals', i['numExitPortals'] == m['inst']['exits'], '%d = exterior portals (base game agrees in 381/763; often 0)' % i['numExitPortals'], level='soft')
    return g


# ---------------------------------------------------------------- build

def run(spec_path, preview=True, mutations=False):
    spec = json.load(open(spec_path, encoding='utf-8'))
    out, name = spec['out'], spec['name']
    os.makedirs(out + '/stream', exist_ok=True)
    T, t0 = {}, time.time()

    # 1 shell .ydr(s): one prop-pipeline drawable (spec.shell.mesh), or several multi-material parts through
    #   mlo_shell (spec.shell.parts: exterior in limbo + one per room, tiled PBR materials, glass shader)
    t = time.time()
    parts_spec = spec['shell'].get('parts')
    shell_build = None
    if parts_spec:
        import mlo_shell
        shell_build = mlo_shell.build(spec['shell'], out + '/shell')
        parts = [{'archetype': p['name'], 'room': p['room'], 'ydr': p['ydr'], 'mesh': p['mesh'], 'tris_by_material': p['tris_by_material']} for p in shell_build['parts']]
        sytyp = None
    else:
        shell_name = name + '_shell'
        pspec = {'name': shell_name, 'out': out + '/shell', 'source': {'type': 'file', 'path': spec['shell']['mesh']},
                 'max_tris': spec.get('max_tris', 20000), 'texture_max': 256, 'collision': 'none', 'lod_dist': spec.get('lod_dist', 100), 'flags': 32}
        sp = out + '/shell_spec.json'
        json.dump(pspec, open(sp, 'w'), indent=1)
        ydr, sytyp = out + '/shell/stream/%s.ydr' % shell_name, out + '/shell/stream/%s.ytyp' % shell_name
        if not (spec.get('reuse_shell') and os.path.exists(ydr)):
            r = subprocess.run([sys.executable, '-I', os.path.abspath(PROP), sp], capture_output=True, text=True)
            if r.returncode != 0:
                print(r.stdout[-1500:] + r.stderr[-500:])
                raise SystemExit('prop-pipeline gate failed for the shell (see %s/shell/build.log)' % out)
        parts = [{'archetype': shell_name, 'room': 'limbo', 'ydr': ydr, 'mesh': spec['shell']['mesh']}]
    T['shell_ydr'] = time.time() - t

    # 2 shell geometry as CodeWalker reads it + archetype sizes (base game through MapVanilla)
    t = time.time()
    vis_l, gaps, arch_bb = [], [], {}
    for k, p in enumerate(parts):
        vv, vf = read_obj(p['mesh'])
        shift = np.array([(vv[:, 0].min() + vv[:, 0].max()) / 2, (vv[:, 1].min() + vv[:, 1].max()) / 2, vv[:, 2].min()])
        dcsv = out + '/shell_dump%d.csv' % k
        mapkit.dump([p['ydr']], dcsv)
        rows = mapkit.read_rows([dcsv])
        d = rows['D'][0]
        bb = (np.array(list(map(float, d[2:5]))), np.array(list(map(float, d[5:8]))))
        vis_l.append(np.array([list(map(float, q[2:11])) for q in rows['T']], float).reshape(-1, 3, 3) + shift)
        gaps.append(float(max(np.abs(bb[0] + shift - vv.min(0)).max(), np.abs(bb[1] + shift - vv.max(0)).max())))
        p.update(shift=shift.tolist(), bb=[bb[0].tolist(), bb[1].tolist()], box=[(bb[0] + shift).tolist(), (bb[1] + shift).tolist()])
        arch_bb[mapkit.joaat(p['archetype'])] = bb
    vis = np.vstack(vis_l)
    lo = np.min([p['box'][0] for p in parts], 0)
    hi = np.max([p['box'][1] for p in parts], 0)
    p0 = parts[0]
    shell = {'archetype': p0['archetype'], 'shift': p0['shift'], 'bb': p0['bb'], 'box': [lo.tolist(), hi.tolist()], 'parts': parts,
             'limbo': [p['archetype'] for p in parts if p['room'] == 'limbo']}
    obj_gap = max(gaps)
    names = sorted({e['archetype'] for e in spec.get('entities', [])} | {e['archetype'] for s in spec.get('entity_sets', []) for e in s['entities']})
    found = {}
    for n, b in (spec.get('declared') or {}).items():
        arch_bb[mapkit.joaat(n)] = (np.array(b[0], float), np.array(b[1], float))
        found[n] = 'declared'
    need = [n for n in names if n not in found]
    if need:
        vcsv = out + '/vanilla_arch.csv'
        at = spec['at']
        mapkit.vanilla([(at['x'] - 1, at['y'] - 1, at['x'] + 1, at['y'] + 1)], vcsv, names=need, entities=False)
        vr = mapkit.read_rows([vcsv])
        for p in vr.get('N', []):
            found[p[1]] = p[3]
        for p in vr.get('A', []):
            arch_bb[int(p[2])] = (np.array(list(map(float, p[4:7]))), np.array(list(map(float, p[7:10]))))
    T['archetypes'] = time.time() - t
    base = {'spec': spec, 'shell': shell, 'arch_bb': arch_bb, 'vis': vis, 'obj_gap': obj_gap, 'found': found, 'names': names, 'ytyp_shell': sytyp,
            'shell_build': shell_build}
    if spec.get('site'):
        t = time.time()
        base['site'] = site_data(spec, shell, out)
        T['site'] = time.time() - t
    res = build_and_gate(spec, base, out, T)
    if preview:
        t = time.time()
        res['preview'] = draw_preview(res, out + '/preview.png')
        T['preview'] = time.time() - t
    report = {'pass': res['pass'], 'seconds': {}, 'files': res['files'], 'gate': out + '/gate.json'}
    if mutations:
        t = time.time()
        report['mutations'] = run_mutations(spec, base, out)
        T['mutations'] = time.time() - t
    T['total'] = time.time() - t0
    report['seconds'] = {k: round(v, 2) for k, v in T.items()}
    json.dump(report, open(out + '/report.json', 'w'), indent=1)
    for c in res['gate']:
        print('%-5s %-4s %-40s %s' % ('PASS' if c['ok'] else 'FAIL', c['level'][:4], c['check'], c['detail'][:150]))
    if mutations:
        for mu in report['mutations']:
            print('MUTATION %-28s %s  failed checks: %s' % (mu['name'], 'caught' if mu['caught'] else 'MISSED', ', '.join(mu['failed'])[:150]))
    print('MLO %s  %.1f s  %s' % ('PASS' if res['pass'] else 'FAIL', T['total'], json.dumps(report['seconds'])))
    ok = res['pass'] and (not mutations or all(mu['caught'] for mu in report['mutations']))
    return 0 if ok else 1


def build_and_gate(spec, base, out, T):
    shell, name = base['shell'], spec['name']
    st = out + '/stream'
    os.makedirs(st, exist_ok=True)
    pre = Gate()
    pre.add('shell .ydr = shell mesh', base['obj_gap'] <= 0.01, 'CodeWalker ydr box + origin shift %s vs OBJ box: largest gap %.4f m' % (
        np.round(shell['shift'], 3).tolist(), base['obj_gap']))
    miss = [n for n in base['names'] if base['found'].get(n) not in ('found', 'declared')]
    pre.add('archetypes exist', not miss, '%d archetypes, base game or declared; missing: %s' % (len(base['names']), miss))
    spec = copy.deepcopy(spec)
    for e in spec.get('entities', []) + [x for st_ in spec.get('entity_sets', []) for x in st_['entities']]:
        bb = base['arch_bb'].get(mapkit.joaat(e['archetype']))
        if 'on_floor' in e and bb is not None:  # base-game prop origins are not always at the base (prop_table_03: 0.4 m above it)
            e['pos'] = [e['pos'][0], e['pos'][1], float(e['on_floor']) - float(bb[0][2])]
    m = build_model(spec, shell)
    m['wall_m'] = spec.get('wall_m', 0.3)
    bad = [p for p in m['portals'] if p['from'] < 0 or p['to'] < 0] + [e for e in m['entities'] if e['room_i'] < 0]
    pre.add('spec names resolve', not bad, 'portal rooms and entity rooms name existing rooms: %d unresolved' % len(bad))

    # 3 ytyp: the shell's CBaseArchetypeDef (from prop-pipeline's ytyp, read by CodeWalker) + the CMloArchetypeDef
    t = time.time()
    if base.get('ytyp_shell'):
        sx = out + '/shell_ytyp.xml'
        mapkit.bin2xml(base['ytyp_shell'], sx)
        item = re.search(r'(\s*<Item type="CBaseArchetypeDef">.*?</Item>)', open(sx, encoding='utf-8').read(), re.S).group(1).strip('\n')
    else:
        item = '\n'.join(base_arch_xml(p, spec.get('lod_dist', 100)) for p in shell['parts'])
    xml = out + '/%s.ytyp.xml' % name
    open(xml, 'w', encoding='utf-8').write(ytyp_xml(m, item))
    ytyp = st + '/%s.ytyp' % name
    mapkit.xml2bin(xml, ytyp)
    T['ytyp'] = T.get('ytyp', 0) + time.time() - t

    # 4 collision .ybn named like the MLO, interior space, room id per triangle (centre in a room box, else 0 = outside)
    t = time.time()
    cpath = spec['shell'].get('collision') or spec['shell']['mesh']
    if spec.get('_col_edit'):  # mutation tests: a broken collision mesh
        cpath = mlo_gate.col_edit(cpath, spec['_col_edit'], spec, out)
    cv, cf = read_obj(cpath)
    cen = cv[cf].mean(1)
    tri_room = []
    for p in cen:
        best, vol = 0, 1e18
        for i, r in enumerate(m['rooms'][1:], 1):
            lo, hi = np.array(r['bbMin']) - 0.01, np.array(r['bbMax']) + 0.01
            if (p >= lo).all() and (p <= hi).all():
                v = float(np.prod(hi - lo))
                if v < vol:
                    best, vol = i, v
        tri_room.append(best)
    mesh = {'verts': cv.tolist(), 'tris': cf.tolist(), 'tri_room': tri_room}
    if 'thin_band' in spec['shell']:
        mesh['thin_band'] = spec['shell']['thin_band']
    mj = out + '/%s.mesh.json' % name
    json.dump(mesh, open(mj, 'w'))
    bx = out + '/%s.ybn.xml' % name
    r = subprocess.run([sys.executable, '-I', MAKE_YBN, mj, bx], capture_output=True, text=True)
    if r.returncode != 0:
        raise RuntimeError('make_ybn failed: ' + (r.stdout + r.stderr)[-800:])
    ybn = st + '/%s.ybn' % name
    mapkit.xml2bin(bx, ybn)
    T['collision'] = T.get('collision', 0) + time.time() - t

    # 5 ymap with the CMloInstanceDef
    t = time.time()
    mx = out + '/%s.ymap.xml' % m['ymap']
    open(mx, 'w', encoding='utf-8').write(ymap_xml(m))
    ymap = st + '/%s.ymap' % m['ymap']
    mapkit.xml2bin(mx, ymap)
    T['ymap'] = T.get('ymap', 0) + time.time() - t

    # 5b pack manifest: the game makes an interior proxy only for an imap its manifest marks INTERIOR_DATA (ref).
    #    Ship the MLO ytyp through this manifest, not DLC_ITYP_REQUEST (the pair that survived in game).
    ymf = st + '/_manifest_%s.ymf' % name
    if os.path.exists(ymf):
        os.remove(ymf)
    if not spec.get('_no_ymf'):  # mutation test: the manifest left out
        fx = out + '/_manifest_%s.ymf.xml' % name
        open(fx, 'w', encoding='utf-8').write(ymf_xml(m, base_ityps([n for n in base['names'] if base['found'].get(n) == 'found'])))
        mapkit.xml2bin(fx, ymf)

    # 6 typed read-back + 7 gate
    t = time.time()
    rbj = out + '/readback.json'
    import shutil
    ydrs = []
    for p in shell['parts']:
        dst = st + '/%s.ydr' % (p['archetype'] if base.get('shell_build') else name + '_shell')
        shutil.copy(p['ydr'], dst)
        ydrs.append(dst)
    if os.path.exists(rbj):
        os.remove(rbj)
    code, txt = mapmlo('read', rbj, ytyp, ymap, ybn, *ydrs)
    rb = json.load(open(rbj, encoding='utf-8')) if os.path.exists(rbj) else {'files': []}
    if spec.get('_inject'):
        inject(rb, spec['_inject'], m, shell)
    T['readback'] = T.get('readback', 0) + time.time() - t
    t = time.time()
    g = gate(m, rb, shell, base['arch_bb'], base['vis'], len(cf))
    if base.get('shell_build') or spec.get('site') or any('kind' in p for p in spec.get('portals', [])):
        gate_more(g, m, rb, shell, spec, base)
    if code != 0:
        g.add('readback errors', False, txt[-400:])
    g.add('pack manifest marks the interior', *ymf_check(ymf, m))
    g.checks = pre.checks + g.checks
    T['gate'] = T.get('gate', 0) + time.time() - t
    res = {'pass': g.passed, 'gate': g.checks, 'model': m, 'readback': rb, 'shell': shell, 'arch_bb': {k: [v[0].tolist(), v[1].tolist()] for k, v in base['arch_bb'].items()},
           'vis': base['vis'], 'col': (cv, cf, tri_room), 'files': [ytyp, ybn, ymap] + ([ymf] if os.path.exists(ymf) else []) + ydrs}
    json.dump({'pass': res['pass'], 'checks': g.checks}, open(out + '/gate.json', 'w'), indent=1)
    return res


# ---------------------------------------------------------------- broken specs that must fail

def mutations_of(spec):
    """(label, broken spec, check name part that must fail or None). Building specs (portal kinds, shell parts) add
    window, glass, collision, timecycle and texture cases; '_inject' and '_col_edit' break the read-back or collision."""
    S = []

    def mk(label, fn, expect=None):
        s = copy.deepcopy(spec)
        fn(s)
        S.append((label, s, expect))
    e0 = next(i for i, e in enumerate(spec['entities']) if 'room' in e)
    mk('entity outside every room', lambda s: s['entities'][e0].update(pos=[spec['shell_box'][0][0] - 2.0, spec['entities'][e0]['pos'][1], spec['entities'][e0]['pos'][2]]))
    mk('entity in the other room', lambda s: s['entities'][e0].update(room=[r['name'] for r in spec['rooms'] if r['name'] != spec['entities'][e0]['room']][0]))
    ext = next(i for i, p in enumerate(spec['portals']) if p['to'] == 'limbo')
    mk('portal off the opening (1.5 m along the wall)', lambda s: s['portals'][ext].update(corners=[[c[0] + 1.5, c[1], c[2]] for c in spec['portals'][ext]['corners']]))
    mk('portal shrunk inside the opening', lambda s: s['portals'][ext].update(corners=(lambda c, ce: [(ce + (np.array(p) - ce) * 0.7).tolist() for p in c])(
        spec['portals'][ext]['corners'], np.mean(spec['portals'][ext]['corners'], 0))))
    mk('portal not planar', lambda s: s['portals'][ext]['corners'][2].__setitem__(1, s['portals'][ext]['corners'][2][1] + 0.08))
    mk('exterior portal from/to swapped', lambda s: s['portals'][ext].update({'from': 'limbo', 'to': spec['portals'][ext]['from']}))
    mk('room out of the shell', lambda s: s['rooms'][-1].update(bbMax=[spec['shell_box'][1][0] + 2.0] + list(spec['rooms'][-1]['bbMax'][1:])))
    r0, r1 = spec['rooms'][0], spec['rooms'][1]
    ax = int(np.argmin([min(abs(r0['bbMax'][i] - r1['bbMin'][i]), abs(r1['bbMax'][i] - r0['bbMin'][i])) for i in range(3)]))  # the axis they meet on

    def overlap(s):
        if abs(r0['bbMax'][ax] - r1['bbMin'][ax]) <= abs(r1['bbMax'][ax] - r0['bbMin'][ax]):
            s['rooms'][0]['bbMax'][ax] = r1['bbMin'][ax] + 1.2
        else:
            s['rooms'][0]['bbMin'][ax] = r1['bbMax'][ax] - 1.2
    mk('rooms overlap', overlap, 'rooms do not overlap')
    mk('pack manifest left out', lambda s: s.update(_no_ymf=True), 'pack manifest marks the interior')
    if abs(math.sin(math.radians(spec['at'].get('heading', 0.0)))) > 0.05:  # heading 0/180: the conjugate is the same rotation
        mk('instance rotation stored conjugated', lambda s: s.update(_inst_conj=True), 'instance orientation')
    kinds = [p.get('kind') for p in spec['portals']]
    if 'window' in kinds:
        w = next(i for i, p in enumerate(spec['portals']) if p.get('kind') == 'window' and p['to'] == 'limbo')
        c = np.array(spec['portals'][w]['corners'], float)
        along = (c[3] - c[0]) / max(np.linalg.norm(c[3] - c[0]), 1e-9)
        mk('window portal 1 m off its opening', lambda s: s['portals'][w].update(corners=(c + along * 1.0).tolist()), 'window portal %d' % w)
        mk('glass across the door', lambda s: s.update(_inject='glass_door'), 'glass only in window portals')
        mk('wall across the door in collision', lambda s: s.update(_col_edit='wall_in_door'), 'open in collision')
        mk('last room floor missing in collision', lambda s: s.update(_col_edit='no_floor'), 'floor walkable %s' % spec['rooms'][-1]['name'])
    if any(r.get('timecycle') for r in spec['rooms']):
        mk('timecycle the game does not have', lambda s: s['rooms'][0].update(timecycle=spec['rooms'][0].get('timecycle', 'x') + '_nosuch'), 'timecycle names exist')
    if spec['shell'].get('parts'):
        mk('texture without mips', lambda s: s.update(_inject='no_mips'), 'textures power of two with mips')
    pe = next((i for i, e in enumerate(spec['entities']) if 'portal' in e), None)
    if pe is not None:
        mk('door moved out of its portal', lambda s: s['entities'][pe].update(pos=[spec['entities'][pe]['pos'][0], spec['entities'][pe]['pos'][1] + 2.0, spec['entities'][pe]['pos'][2]]),
           'entities inside their room')
    return S


def run_mutations(spec, base, out):
    spec = dict(spec, shell_box=base['shell']['box'])
    res = []
    for label, s, expect in mutations_of(spec):
        d = out + '/mutations/' + re.sub(r'[^a-z0-9]+', '_', label.lower()).strip('_')
        os.makedirs(d, exist_ok=True)
        T = {}
        t = time.time()
        try:
            r = build_and_gate(s, base, d, T)
            failed = [c['check'] for c in r['gate'] if not c['ok'] and c['level'] == 'hard']
            caught = not r['pass'] and (expect is None or any(expect in f for f in failed))
        except Exception as ex:  # a crash is not a caught mutation: the gate must say what is wrong
            failed, caught = ['build error: %s' % str(ex)[:200]], False
        res.append({'name': label, 'caught': caught, 'expect': expect, 'failed': failed, 'seconds': round(time.time() - t, 2)})
    return res


# ---------------------------------------------------------------- preview (PIL): top cut-away + front section + gate

def draw_preview(res, path):
    from PIL import Image, ImageDraw, ImageFont
    m, shell, vis = res['model'], res['shell'], res['vis']
    W, H = 1700, 1000
    im = Image.new('RGB', (W, H), (250, 250, 247))
    dr = ImageDraw.Draw(im)
    try:
        fnt, fb, fs = ImageFont.truetype('arial.ttf', 15), ImageFont.truetype('arialbd.ttf', 18), ImageFont.truetype('consola.ttf', 13)
    except OSError:
        fnt = fb = fs = ImageFont.load_default()
    lo, hi = np.array(shell['box'][0]), np.array(shell['box'][1])
    pad = 1.0
    # top view panel
    px0, py0, pw, ph = 30, 60, 900, 560
    sc = min(pw / (hi[0] - lo[0] + 2 * pad), ph / (hi[1] - lo[1] + 2 * pad))

    def T(x, y):
        return px0 + (x - lo[0] + pad) * sc, py0 + ph - (y - lo[1] + pad) * sc
    dr.text((px0, 25), '%s  top view, cut at z = %.1f m (interior space)' % (m['name'], lo[2] + 1.2), font=fb, fill=(20, 20, 20))
    cols = [(120, 120, 120), (52, 120, 210), (220, 120, 40), (60, 160, 90), (170, 70, 170)]
    for i, r in enumerate(m['rooms'][1:], 1):
        a, b = T(r['bbMin'][0], r['bbMax'][1]), T(r['bbMax'][0], r['bbMin'][1])
        c = cols[i % len(cols)]
        ov = Image.new('RGBA', im.size, (0, 0, 0, 0))
        ImageDraw.Draw(ov).rectangle([a, b], fill=c + (45,), outline=c + (255,), width=3)
        im.paste(Image.alpha_composite(im.convert('RGBA'), ov).convert('RGB'))
        dr = ImageDraw.Draw(im)
        dr.text((a[0] + 6, a[1] + 4), 'room %d %s' % (i, r['name']), font=fb, fill=c)
    # shell section: triangles crossing the cut plane
    zc = lo[2] + 1.2
    for tri in vis:
        z = tri[:, 2]
        if z.min() > zc or z.max() < zc:
            continue
        pts = []
        for k in range(3):
            p, q = tri[k], tri[(k + 1) % 3]
            if (p[2] - zc) * (q[2] - zc) < 0:
                t = (zc - p[2]) / (q[2] - p[2])
                pts.append(p + (q - p) * t)
        if len(pts) == 2:
            dr.line([T(*pts[0][:2]), T(*pts[1][:2])], fill=(30, 30, 30), width=3)
    # entities: archetype boxes
    bbs = {int(k): v for k, v in res['arch_bb'].items()}
    for k, e in enumerate(m['entities'] + [dict(x, set=s['name']) for s in m['sets'] for x in s['entities']]):
        if e['archetype'] == shell['archetype'] or e['archetype'] in {p['archetype'] for p in shell.get('parts', [])}:
            continue
        bb = bbs.get(mapkit.joaat(e['archetype']))
        if not bb:
            continue
        c = mapkit.box_corners(bb[0], bb[1], e['pos'], mapkit.quat_heading(e.get('heading', 0)))
        top = [c[i] for i in (0, 2, 6, 4)]
        col = (200, 40, 40) if 'set' not in e else (150, 60, 200)
        dr.polygon([T(p[0], p[1]) for p in top], outline=col, width=2)
        dr.text(T(e['pos'][0] + 0.1, e['pos'][1] + 0.1), e['archetype'] + (' [set]' if 'set' in e else ''), font=fnt, fill=col)
    for k, p in enumerate(m['portals']):
        c = np.array(p['corners'])
        a, b = c[:, :2].min(0), c[:, :2].max(0)
        dr.line([T(*a), T(*b)], fill=(0, 170, 60), width=7)
        n = portal_normal(c)
        ce = c.mean(0)
        dr.line([T(*ce[:2]), T(*(ce[:2] + n[:2] * 0.8))], fill=(0, 120, 40), width=3)
        dr.text(T(ce[0] + 0.15, ce[1] - 0.35), 'portal %d: %s->%s' % (k, m['rooms'][p['from']]['name'] if 0 <= p['from'] < len(m['rooms']) else '?',
                                                                     m['rooms'][p['to']]['name'] if 0 <= p['to'] < len(m['rooms']) else '?'), font=fnt, fill=(0, 120, 40))
    # 1 m grid ticks
    for x in range(int(math.floor(lo[0])), int(math.ceil(hi[0])) + 1):
        dr.line([T(x, hi[1] + pad * 0.75), T(x, hi[1] + pad * 0.9)], fill=(90, 90, 90))
    dr.text(T(lo[0], lo[1] - pad * 0.7), 'ticks 1 m   black = shell walls cut   boxes = room bbMin/bbMax   green = portal (+ normal)   red = props', font=fnt, fill=(60, 60, 60))
    # front section of each exterior portal's wall: shell triangles near the portal plane, projected on it
    ext = [p for p in m['portals'] if p['to'] == 0] or m['portals']
    if ext:
        p = ext[0]
        c = np.array(p['corners'])
        n = portal_normal(c)
        u = np.cross([0, 0, 1], n)
        u = u / max(np.linalg.norm(u), 1e-9)
        fx0, fy0, fw, fh = 30, 660, 900, 320
        ce = c.mean(0)
        sel = [t for t in vis if np.abs((t - ce) @ n).max() < 0.35]
        allp = np.array([t for t in sel]).reshape(-1, 3) if sel else c
        us, zs = (allp - ce) @ u, allp[:, 2]
        s2 = min(fw / (us.max() - us.min() + 1), fh / (zs.max() - zs.min() + 0.6))

        def F(pt):
            return fx0 + fw / 2 + float((pt - ce) @ u) * s2, fy0 + fh - 10 - (pt[2] - zs.min()) * s2
        dr.text((fx0, fy0 - 28), 'front section: wall with portal 0, seen from the side its normal points to (shell triangles within 0.35 m)', font=fb, fill=(20, 20, 20))
        for t in sel:
            dr.polygon([F(q) for q in t], fill=(215, 215, 210), outline=(110, 110, 110))
        dr.polygon([F(q) for q in c], outline=(0, 170, 60), width=4)
        for k, q in enumerate(c):
            dr.ellipse([F(q)[0] - 5, F(q)[1] - 5, F(q)[0] + 5, F(q)[1] + 5], fill=(0, 170, 60))
            dr.text((F(q)[0] + 6, F(q)[1] - 18), 'c%d' % k, font=fnt, fill=(0, 120, 40))
    # gate panel
    gx = 960
    ok = res['pass']
    dr.text((gx, 25), 'GATE %s  (CodeWalker read-back of ytyp, ybn, ymap)' % ('PASS' if ok else 'FAIL'), font=fb, fill=(0, 130, 0) if ok else (200, 0, 0))
    y = 60
    for c in res['gate']:
        col = (0, 120, 0) if c['ok'] else ((200, 0, 0) if c['level'] == 'hard' else (200, 130, 0))
        line = '%s %s' % ('ok  ' if c['ok'] else ('FAIL' if c['level'] == 'hard' else 'warn'), c['check'])
        dr.text((gx, y), line[:80], font=fs, fill=col)
        y += 17
        if y > H - 120:
            break
    dr.text((gx, H - 95), 'Render of the map files, not an in-game capture.', font=fnt, fill=(80, 80, 80))
    dr.text((gx, H - 75), 'Not checked here (game only): occlusion, portal visibility,', font=fnt, fill=(80, 80, 80))
    dr.text((gx, H - 55), 'timecycle/lighting, entity-set script, collision room id in play.', font=fnt, fill=(80, 80, 80))
    im.save(path)
    return path


# ---------------------------------------------------------------- demo interior and base-game reference

def box(lo, hi):
    (x0, y0, z0), (x1, y1, z1) = lo, hi
    v = [(x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0), (x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1)]
    f = [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]  # outward
    return v, f


def write_obj(path, parts, mtl=None):
    L, n = (['mtllib %s' % os.path.basename(mtl)] if mtl else []), 0
    for mat, (v, f) in parts:
        if mtl:
            L.append('usemtl %s' % mat)
        L += ['v %s %s %s' % (_f(x), _f(z), _f(-y)) for x, y, z in v]  # Z-up design -> Y-up OBJ
        L += ['f ' + ' '.join(str(n + 1 + i) for i in q) for q in f]
        n += len(v)
    open(path, 'w').write('\n'.join(L) + '\n')


def quad(a, b, c, d):
    return [a, b, c, d], [(0, 1, 2, 3)]


def demo(outdir, mutations=False):
    """Two-room test interior: 8 x 6 x 3.5 m clear, 0.2 m walls, front door 1.2 x 2.2 m, inner door 1.0 x 2.1 m."""
    os.makedirs(outdir, exist_ok=True)
    t, f, h = 0.2, 0.2, 3.5   # wall, floor slab, clear height
    X, Y = 4.0, 3.0           # half clear size
    zt, zc = f, f + h         # floor top, ceiling bottom
    px = 1.5                  # partition centre x
    parts = [('floor', box((-X - t, -Y - t, 0), (X + t, Y + t, f))), ('ceiling', box((-X - t, -Y - t, zc), (X + t, Y + t, zc + t))),
             ('wall', box((-X - t, Y, zt), (X + t, Y + t, zc))), ('wall', box((-X - t, -Y, zt), (-X, Y, zc))), ('wall', box((X, -Y, zt), (X + t, Y, zc))),
             # front wall with the door opening x -0.6..0.6, z floor..2.4
             ('wall', box((-X - t, -Y - t, zt), (-0.6, -Y, zc))), ('wall', box((0.6, -Y - t, zt), (X + t, -Y, zc))), ('wall', box((-0.6, -Y - t, zt + 2.2), (0.6, -Y, zc))),
             # partition with the inner door y -0.5..0.5, z floor..2.3
             ('wall', box((px - t / 2, -Y, zt), (px + t / 2, -0.5, zc))), ('wall', box((px - t / 2, 0.5, zt), (px + t / 2, Y, zc))),
             ('wall', box((px - t / 2, -0.5, zt + 2.1), (px + t / 2, 0.5, zc)))]
    mtl = outdir + '/shell.mtl'
    open(mtl, 'w').write('newmtl floor\nKd 0.45 0.33 0.22\nnewmtl wall\nKd 0.82 0.80 0.74\nnewmtl ceiling\nKd 0.9 0.9 0.9\n')
    write_obj(outdir + '/shell.obj', parts, mtl)
    # collision: floors as up sheets per room (+ door thresholds), ceiling as a down sheet, walls as boxes
    cparts = [('c', quad((-X, -Y, zt), (px, -Y, zt), (px, Y, zt), (-X, Y, zt))), ('c', quad((px, -Y, zt), (X, -Y, zt), (X, Y, zt), (px, Y, zt))),
              ('c', quad((-0.6, -Y - t, zt), (0.6, -Y - t, zt), (0.6, -Y, zt), (-0.6, -Y, zt))),
              ('c', quad((-X - t, -Y - t, zc), (-X - t, Y + t, zc), (X + t, Y + t, zc), (X + t, -Y - t, zc)))] + [('c', p[1]) for p in parts[2:]]
    write_obj(outdir + '/shell_col.obj', cparts)
    bm = -Y - t / 2
    door = [[0.6, bm, zt], [0.6, bm, zt + 2.2], [-0.6, bm, zt + 2.2], [-0.6, bm, zt]]   # normal -Y: out of the main room
    inner = [[px, 0.5, zt], [px, 0.5, zt + 2.1], [px, -0.5, zt + 2.1], [px, -0.5, zt]]  # normal +X: main -> store
    spec = {'name': 'ez_mlo_test', 'out': outdir + '/build', 'shell': {'mesh': outdir + '/shell.obj', 'collision': outdir + '/shell_col.obj', 'thin_band': 0},
            'rooms': [{'name': 'main', 'bbMin': [-X - t / 2, -Y - t / 2, f / 2], 'bbMax': [px, Y + t / 2, zc + t / 2]},
                      {'name': 'store', 'bbMin': [px, -Y - t / 2, f / 2], 'bbMax': [X + t / 2, Y + t / 2, zc + t / 2]}],
            'portals': [{'from': 'main', 'to': 'limbo', 'corners': door}, {'from': 'main', 'to': 'store', 'corners': inner}],
            'entities': [{'archetype': 'prop_table_03', 'pos': [-1.5, 0.8, zt], 'on_floor': zt, 'heading': 0, 'room': 'main'},
                         {'archetype': 'prop_chair_01a', 'pos': [-1.5, -0.3, zt], 'on_floor': zt, 'heading': 0, 'room': 'main'},
                         {'archetype': 'prop_chair_01a', 'pos': [2.8, 1.8, zt], 'on_floor': zt, 'heading': 90, 'room': 'store'}],
            'entity_sets': [{'name': 'ez_mlo_test_boxes', 'entities': [{'archetype': 'prop_box_wood02a', 'pos': [2.9, -2.2, zt], 'on_floor': zt, 'heading': 0, 'room': 'store'}]}],
            'at': {'x': 1200.0, 'y': -3100.0, 'z': -40.0, 'heading': 30.0}, 'lod_dist': 100}
    sp = outdir + '/spec.json'
    json.dump(spec, open(sp, 'w'), indent=1)
    return run(sp, mutations=mutations)


def vref(outdir):
    os.makedirs(outdir + '/xml', exist_ok=True)
    t = time.time()
    code, txt = mapmlo('vref', mapkit.GTA_DIR, outdir + '/vanilla_mlo.json', outdir + '/xml', 3, 'v_michael_garage')
    print(txt.splitlines()[-1] if txt else '', '%.1f s' % (time.time() - t))
    return code


if __name__ == '__main__':
    a = sys.argv[1:]
    if a and a[0] == 'demo':
        sys.exit(demo(a[1], mutations='--mutations' in a))
    if a and a[0] == 'vref':
        sys.exit(vref(a[1]))
    sys.exit(run(a[0], preview='--no-preview' not in a, mutations='--mutations' in a))
