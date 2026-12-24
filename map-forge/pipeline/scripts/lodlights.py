"""Distant LODLights ymap pair builder, CodeWalker reader, comparator and gate (ref item 2).

GTA V splits distant night lights across two linked CMapData ymaps (measured on 525 vanilla pairs / 259,658 lights
and verified against CodeWalker.Core):
  - Parent: <name>_distantlights.ymap  flags=2, contentFlags=256, parent='', holds DistantLODLightsSOA
      (world positions, RGBI uint32 = (I<<24)|(R<<16)|(G<<8)|B with I = floor(min(intensity, 48)*255/48),
      numStreetLights prefix count, category: 0 small / 1 medium / 2 large).
  - Child:  <name>_lodlights.ymap      flags=0, contentFlags=128, parent=<name>_distantlights, holds LODLightsSOA
      (unit direction, falloff, falloffExponent, timeAndStateFlags = hours24 | (sf1<<24) | (type<<26) | (sf2<<29),
      hash, coneInnerAngle = floor(deg*255/180), coneOuterAngleOrCapExt, coronaIntensity = floor(min(c,32)*255/32)).
Street lights (sf1=1) occupy indices 0..numStreetLights-1; each partition is sorted ascending by uint32 hash.
Extents match CodeWalker YmapFile.CalcExtents() and vanilla medium ymaps: entitiesExtents = pos +- 20 m,
streamingExtents = pos +- 950 m (lodlights) / pos +- 3000 m (distantlights) for category 1.
"""
import json
import math
import os
import sys
import xml.etree.ElementTree as ET

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import mapkit  # noqa: E402

LOD_FLAGS = 0
LOD_CONTENT_FLAGS = 128
DIST_FLAGS = 2
DIST_CONTENT_FLAGS = 256
ENTITY_EXTENTS_PAD = 20.0
STREAM_PAD = {0: (450.0, 450.0), 1: (950.0, 3000.0), 2: (2700.0, 2700.0)}  # (lod_pad, dist_pad)
LIGHT_TYPE_BITS = {'Point': 1, 'Spot': 2, 'Capsule': 4}
INTENSITY_MAX = 48.0
CORONA_MAX = 32.0
ANGLE_MAX = 180.0
CAP_EXT_SCALE = 10.0

FLAG_INTERIOR_ONLY = 1 << 0
FLAG_BOTH_INT_EXT = 1 << 14
FLAG_CORONA_ONLY_LOD = 1 << 29


# ------------------------------------------------------------------------------------------------ encodings

def encode_intensity(val):
    v = float(val)
    if v <= 0.0:
        return 0
    return max(1, min(255, int(math.floor(min(v, INTENSITY_MAX) * 255.0 / INTENSITY_MAX))))


def decode_intensity(byte_val):
    return float(int(byte_val) & 0xFF) * INTENSITY_MAX / 255.0


def pack_rgbi(r, g, b, intensity):
    ib = encode_intensity(intensity)
    return ((ib & 0xFF) << 24) | ((int(r) & 0xFF) << 16) | ((int(g) & 0xFF) << 8) | (int(b) & 0xFF)


def unpack_rgbi(rgbi):
    u = int(rgbi) & 0xFFFFFFFF
    return ((u >> 16) & 0xFF, (u >> 8) & 0xFF, u & 0xFF, (u >> 24) & 0xFF)


def encode_angle(deg):
    d = min(max(float(deg), 0.0), 90.0)
    return min(127, max(0, int(math.floor(d * 255.0 / ANGLE_MAX))))


def encode_cap_ext(extent_m):
    return min(255, max(1, int(math.floor(max(float(extent_m), 0.0) * CAP_EXT_SCALE))))


def encode_corona(size, intensity):
    if float(size) <= 0.0 or float(intensity) <= 0.0:
        return 0
    return max(1, min(255, int(math.floor(min(float(intensity), CORONA_MAX) * 255.0 / CORONA_MAX))))


def pack_time_state(time_flags, light_type, sf1=0, sf2=0):
    lt = LIGHT_TYPE_BITS[light_type]
    return (int(time_flags) & 0x00FFFFFF) | ((int(sf1) & 0x3) << 24) | ((lt & 0x7) << 26) | ((int(sf2) & 0x7) << 29)


def far_camera_distance(site_radius):
    """Camera distance in [300, 600] m for the far-night LODLights view."""
    return float(min(600.0, max(350.0, 10.0 * float(site_radius) + 200.0)))


def _unit(v):
    n = math.sqrt(v[0] * v[0] + v[1] * v[1] + v[2] * v[2])
    return [v[0] / n, v[1] / n, v[2] / n] if n > 1e-9 else [0.0, 0.0, -1.0]


def _extents_for(positions, category):
    if not positions:
        z = [0.0, 0.0, 0.0]
        return z, z, z, z, z, z
    arr = np.asarray(positions, float)
    lo, hi = arr.min(0), arr.max(0)
    lod_pad, dist_pad = STREAM_PAD[int(category)]
    emin = [round(float(v - ENTITY_EXTENTS_PAD), 4) for v in lo]
    emax = [round(float(v + ENTITY_EXTENTS_PAD), 4) for v in hi]
    lsmin = [round(float(v - lod_pad), 4) for v in lo]
    lsmax = [round(float(v + lod_pad), 4) for v in hi]
    dsmin = [round(float(v - dist_pad), 4) for v in lo]
    dsmax = [round(float(v + dist_pad), 4) for v in hi]
    return emin, emax, lsmin, lsmax, dsmin, dsmax


# ------------------------------------------------------------------------------------------------ build

def build_lodlights(name, entities, model_lights, model_kinds=None, category=1):
    """Placed entities + per-model LightAttributes -> expected LODLights + DistantLODLights ymap pair dict.

    entities: list of placement dicts with id, archetype, pos [x,y,z], q [x,y,z,w] (optional sxy, sz).
    model_lights: {archetype: [LightAttributes dicts]} (from readback.jsonl or map_lights.game_light).
    model_kinds: {archetype: 'street'|'sign'|'interior'}.
    """
    model_kinds = model_kinds or {}
    used_hashes = set()
    street, other = [], []
    for e in entities:
        arch = e['archetype']
        lights = model_lights.get(arch) or []
        if not lights:
            continue
        R = mapkit.rot_matrix(e['q'])
        epos = np.asarray(e['pos'], float)
        sxy = float(e.get('sxy', 1.0))
        sz = float(e.get('sz', 1.0))
        kind = model_kinds.get(arch, 'street')
        for idx, g in enumerate(lights):
            flags = int(g.get('Flags', 0))
            if (flags & FLAG_INTERIOR_ONLY) and not (flags & FLAG_BOTH_INT_EXT):
                continue
            lp = np.asarray(g['Position'], float) * np.array([sxy, sxy, sz])
            wp = epos + R @ lp
            ld = np.asarray(g.get('Direction', [0.0, 0.0, -1.0]), float)
            wd = _unit((R @ ld).tolist())
            ltype = g.get('Type', 'Point')
            corona_only = bool(flags & FLAG_CORONA_ONLY_LOD)
            is_street = (kind == 'street') and not corona_only
            sf1 = 1 if is_street else (2 if corona_only else 0)
            tf = pack_time_state(g.get('TimeFlags', 0x00FFFFFF), ltype, sf1=sf1, sf2=0)
            salt = 0
            while True:
                key = '%s:%s:%d%s' % (name, e['id'], idx, '' if salt == 0 else ':%d' % salt)
                h = mapkit.joaat(key) & 0xFFFFFFFF
                if h != 0 and h not in used_hashes:
                    used_hashes.add(h)
                    break
                salt += 1
            ci = encode_angle(g.get('ConeInnerAngle', 0.0))
            if ltype == 'Capsule':
                ext = g.get('Extent', [1.0, 1.0, 1.0])
                co = encode_cap_ext(ext[0] if isinstance(ext, (list, tuple)) else ext)
            else:
                co = encode_angle(g.get('ConeOuterAngle', 90.0 if ltype != 'Spot' else 60.0))
            cor = encode_corona(g.get('CoronaSize', 0.0), g.get('CoronaIntensity', 0.0))
            rgbi = pack_rgbi(g['ColorR'], g['ColorG'], g['ColorB'], g['Intensity'])
            entry = {
                'entity_id': e['id'], 'archetype': arch, 'light_i': idx,
                'position': [round(float(c), 5) for c in wp],
                'RGBI': rgbi,
                'direction': [round(float(c), 6) for c in wd],
                'falloff': float(g['Falloff']),
                'falloffExponent': float(g['FalloffExponent']),
                'timeAndStateFlags': tf,
                'hash': h,
                'coneInnerAngle': ci,
                'coneOuterAngleOrCapExt': co,
                'coronaIntensity': cor,
            }
            (street if is_street else other).append(entry)
    street.sort(key=lambda x: x['hash'])
    other.sort(key=lambda x: x['hash'])
    entries = street + other
    lod_name = name + '_lodlights'
    dist_name = name + '_distantlights'
    emin, emax, lsmin, lsmax, dsmin, dsmax = _extents_for([x['position'] for x in entries], category)
    return {
        'name': name, 'lod_name': lod_name, 'dist_name': dist_name,
        'category': int(category), 'numStreetLights': len(street),
        'lod_count': len(entries), 'dist_count': len(entries),
        'lod_header': {'name': lod_name, 'parent': dist_name, 'flags': LOD_FLAGS, 'contentFlags': LOD_CONTENT_FLAGS,
                       'smin': lsmin, 'smax': lsmax, 'emin': emin, 'emax': emax},
        'dist_header': {'name': dist_name, 'parent': '', 'flags': DIST_FLAGS, 'contentFlags': DIST_CONTENT_FLAGS,
                        'smin': dsmin, 'smax': dsmax, 'emin': emin, 'emax': emax},
        'entries': entries,
    }


# ------------------------------------------------------------------------------------------------ XML writer / CodeWalker reader

def _f(v):
    s = ('%.6f' % float(v)).rstrip('0').rstrip('.')
    return '0' if s in ('', '-0') else s


def _chunk(vals, per_line=10):
    lines = []
    for i in range(0, len(vals), per_line):
        lines.append('   ' + ' '.join(vals[i:i + per_line]))
    return '\n'.join(lines)


def _xyz_block(tag, vecs):
    if not vecs:
        return ['  <%s itemType="FloatXYZ" />' % tag]
    out = ['  <%s itemType="FloatXYZ">' % tag]
    for v in vecs:
        out += ['   <Item>', '    <x value="%s" />' % _f(v[0]), '    <y value="%s" />' % _f(v[1]), '    <z value="%s" />' % _f(v[2]), '   </Item>']
    out.append('  </%s>' % tag)
    return out


def _scalar_block(tag, vals):
    if not vals:
        return ['  <%s />' % tag]
    return ['  <%s>' % tag, _chunk(vals), '  </%s>' % tag]


def _ymap_shell(hdr, lod_body, dist_body):
    L = ['<?xml version="1.0" encoding="UTF-8"?>', '<CMapData>', ' <name>%s</name>' % hdr['name'],
         (' <parent>%s</parent>' % hdr['parent']) if hdr['parent'] else ' <parent />',
         ' <flags value="%d" />' % hdr['flags'], ' <contentFlags value="%d" />' % hdr['contentFlags']]
    for tag, key in (('streamingExtentsMin', 'smin'), ('streamingExtentsMax', 'smax'),
                     ('entitiesExtentsMin', 'emin'), ('entitiesExtentsMax', 'emax')):
        v = hdr[key]
        L.append(' <%s x="%s" y="%s" z="%s" />' % (tag, _f(v[0]), _f(v[1]), _f(v[2])))
    L += [' <entities />', ' <containerLods />', ' <boxOccluders />', ' <occludeModels />', ' <physicsDictionaries />',
          ' <instancedData>', '  <ImapLink />', '  <PropInstanceList />', '  <GrassInstanceList />', ' </instancedData>',
          ' <timeCycleModifiers />', ' <carGenerators />', ' <LODLightsSOA>']
    L += lod_body
    L += [' </LODLightsSOA>', ' <DistantLODLightsSOA>']
    L += dist_body
    L += [' </DistantLODLightsSOA>', ' <block>', '  <version value="0" />', '  <flags value="0" />',
          '  <name>%s</name>' % hdr['name'], '  <exportedBy>infrontofx map-forge lodlights</exportedBy>',
          '  <owner />', '  <time />', ' </block>', '</CMapData>']
    return '\n'.join(L) + '\n'


def distantlights_xml(built):
    ent = built['entries']
    lod_empty = ['  <direction itemType="FloatXYZ" />', '  <falloff />', '  <falloffExponent />', '  <timeAndStateFlags />',
                 '  <hash />', '  <coneInnerAngle />', '  <coneOuterAngleOrCapExt />', '  <coronaIntensity />']
    dist_body = _xyz_block('position', [e['position'] for e in ent])
    dist_body += _scalar_block('RGBI', [str(int(e['RGBI'])) for e in ent])
    dist_body += ['  <numStreetLights value="%d" />' % int(built['numStreetLights']),
                  '  <category value="%d" />' % int(built['category'])]
    return _ymap_shell(built['dist_header'], lod_empty, dist_body)


def lodlights_xml(built):
    ent = built['entries']
    lod_body = _xyz_block('direction', [e['direction'] for e in ent])
    lod_body += _scalar_block('falloff', [_f(e['falloff']) for e in ent])
    lod_body += _scalar_block('falloffExponent', [_f(e['falloffExponent']) for e in ent])
    lod_body += _scalar_block('timeAndStateFlags', [str(int(e['timeAndStateFlags'])) for e in ent])
    lod_body += _scalar_block('hash', [str(int(e['hash'])) for e in ent])
    lod_body += _scalar_block('coneInnerAngle', [str(int(e['coneInnerAngle'])) for e in ent])
    lod_body += _scalar_block('coneOuterAngleOrCapExt', [str(int(e['coneOuterAngleOrCapExt'])) for e in ent])
    lod_body += _scalar_block('coronaIntensity', [str(int(e['coronaIntensity'])) for e in ent])
    dist_empty = ['  <position itemType="FloatXYZ" />', '  <RGBI />', '  <numStreetLights value="0" />', '  <category value="0" />']
    return _ymap_shell(built['lod_header'], lod_body, dist_empty)


def write_lodlights_pair(built, stream_dir, xml_dir):
    """Write <name>_distantlights.ymap and <name>_lodlights.ymap via CodeWalker xml2bin."""
    os.makedirs(stream_dir, exist_ok=True)
    os.makedirs(xml_dir, exist_ok=True)
    dist_xml = os.path.join(xml_dir, built['dist_name'] + '.ymap.xml')
    lod_xml = os.path.join(xml_dir, built['lod_name'] + '.ymap.xml')
    dist_bin = os.path.join(stream_dir, built['dist_name'] + '.ymap')
    lod_bin = os.path.join(stream_dir, built['lod_name'] + '.ymap')
    with open(dist_xml, 'w', encoding='utf-8') as fh:
        fh.write(distantlights_xml(built))
    with open(lod_xml, 'w', encoding='utf-8') as fh:
        fh.write(lodlights_xml(built))
    mapkit.xml2bin(dist_xml, dist_bin)
    mapkit.xml2bin(lod_xml, lod_bin)
    return {'lod_ymap': lod_bin.replace('\\', '/'), 'dist_ymap': dist_bin.replace('\\', '/'),
            'lod_xml': lod_xml.replace('\\', '/'), 'dist_xml': dist_xml.replace('\\', '/')}


def _v(el, tag, default=None):
    c = el.find(tag)
    return c.get('value') if c is not None and c.get('value') is not None else default


def _xyz(el, tag):
    c = el.find(tag)
    return [float(c.get(k)) for k in 'xyz']


def _parse_floatxyz(parent, tag):
    node = parent.find(tag)
    if node is None:
        return []
    out = []
    for it in node.findall('Item'):
        out.append([float(it.find('x').get('value')), float(it.find('y').get('value')), float(it.find('z').get('value'))])
    return out


def _parse_scalars(parent, tag, cast):
    node = parent.find(tag)
    if node is None or not (node.text or '').strip():
        return []
    return [cast(tok) for tok in node.text.split()]


def parse_ymap_lod_xml(xml_path, names=()):
    byhash = {}
    for n in names:
        h = mapkit.joaat(n)
        byhash['hash_%08X' % h] = n
        byhash['hash_%08x' % h] = n
    root = ET.parse(xml_path).getroot()
    nm_raw = (root.findtext('name') or '').strip()
    par_raw = (root.findtext('parent') or '').strip()
    header = {
        'name': byhash.get(nm_raw, nm_raw),
        'parent': byhash.get(par_raw, par_raw),
        'flags': int(_v(root, 'flags', 0)),
        'contentFlags': int(_v(root, 'contentFlags', 0)),
        'smin': _xyz(root, 'streamingExtentsMin'), 'smax': _xyz(root, 'streamingExtentsMax'),
        'emin': _xyz(root, 'entitiesExtentsMin'), 'emax': _xyz(root, 'entitiesExtentsMax'),
    }
    lod_el = root.find('LODLightsSOA')
    lod = {
        'direction': _parse_floatxyz(lod_el, 'direction') if lod_el is not None else [],
        'falloff': _parse_scalars(lod_el, 'falloff', float) if lod_el is not None else [],
        'falloffExponent': _parse_scalars(lod_el, 'falloffExponent', float) if lod_el is not None else [],
        'timeAndStateFlags': _parse_scalars(lod_el, 'timeAndStateFlags', int) if lod_el is not None else [],
        'hash': _parse_scalars(lod_el, 'hash', int) if lod_el is not None else [],
        'coneInnerAngle': _parse_scalars(lod_el, 'coneInnerAngle', int) if lod_el is not None else [],
        'coneOuterAngleOrCapExt': _parse_scalars(lod_el, 'coneOuterAngleOrCapExt', int) if lod_el is not None else [],
        'coronaIntensity': _parse_scalars(lod_el, 'coronaIntensity', int) if lod_el is not None else [],
    }
    dist_el = root.find('DistantLODLightsSOA')
    dist = {
        'position': _parse_floatxyz(dist_el, 'position') if dist_el is not None else [],
        'RGBI': _parse_scalars(dist_el, 'RGBI', int) if dist_el is not None else [],
        'numStreetLights': int(_v(dist_el, 'numStreetLights', 0)) if dist_el is not None else 0,
        'category': int(_v(dist_el, 'category', 0)) if dist_el is not None else 0,
    }
    return {'header': header, 'lod': lod, 'dist': dist}


def read_lodlights_pair(lod_ymap, dist_ymap, workdir, names=()):
    """Read both binary ymaps back through CodeWalker (MapKit bin2xml) and join parallel SOA arrays."""
    os.makedirs(workdir, exist_ok=True)
    lod_xml = os.path.join(workdir, os.path.basename(lod_ymap) + '.xml')
    dist_xml = os.path.join(workdir, os.path.basename(dist_ymap) + '.xml')
    mapkit.bin2xml(lod_ymap, lod_xml)
    mapkit.bin2xml(dist_ymap, dist_xml)
    all_names = list(names) + [os.path.splitext(os.path.basename(p))[0] for p in (lod_ymap, dist_ymap)]
    p_lod = parse_ymap_lod_xml(lod_xml, all_names)
    p_dist = parse_ymap_lod_xml(dist_xml, all_names)
    ll, dl = p_lod['lod'], p_dist['dist']
    lod_lens = [len(ll[k]) for k in ('direction', 'falloff', 'falloffExponent', 'timeAndStateFlags',
                                     'hash', 'coneInnerAngle', 'coneOuterAngleOrCapExt', 'coronaIntensity')]
    dist_lens = [len(dl['position']), len(dl['RGBI'])]
    n_lod = min(lod_lens) if lod_lens else 0
    n_dist = min(dist_lens) if dist_lens else 0
    lod_uniform = len(set(lod_lens)) == 1
    dist_uniform = len(set(dist_lens)) == 1
    entries = []
    for i in range(min(n_lod, n_dist)):
        entries.append({
            'position': dl['position'][i],
            'RGBI': dl['RGBI'][i],
            'direction': ll['direction'][i],
            'falloff': ll['falloff'][i],
            'falloffExponent': ll['falloffExponent'][i],
            'timeAndStateFlags': ll['timeAndStateFlags'][i],
            'hash': ll['hash'][i],
            'coneInnerAngle': ll['coneInnerAngle'][i],
            'coneOuterAngleOrCapExt': ll['coneOuterAngleOrCapExt'][i],
            'coronaIntensity': ll['coronaIntensity'][i],
        })
    return {
        'lod_header': p_lod['header'], 'dist_header': p_dist['header'],
        'lod_count': n_lod if lod_uniform else -1, 'dist_count': n_dist if dist_uniform else -1,
        'lod_has_dist': len(p_lod['dist']['position']) > 0, 'dist_has_lod': len(p_dist['lod']['direction']) > 0,
        'numStreetLights': dl['numStreetLights'], 'category': dl['category'],
        'entries': entries,
    }


# ------------------------------------------------------------------------------------------------ compare & gate

def compare_lodlights(expected, got, pos_tol=1e-3, dir_tol=1e-3, float_rel=1e-4, ext_tol=0.05):
    """Compare expected built dict against CodeWalker readback dict. Returns list of diff dicts."""
    diffs = []
    for hkey in ('lod_header', 'dist_header'):
        eh, gh = expected[hkey], got.get(hkey) or {}
        for f in ('flags', 'contentFlags', 'parent'):
            if gh.get(f) != eh.get(f):
                diffs.append({'i': hkey, 'field': f, 'expected': eh.get(f), 'file': gh.get(f)})
        for f in ('smin', 'smax', 'emin', 'emax'):
            ev, gv = eh.get(f), gh.get(f)
            if gv is None or len(gv) != 3 or any(abs(float(a) - float(b)) > ext_tol for a, b in zip(ev, gv)):
                diffs.append({'i': hkey, 'field': f, 'expected': ev, 'file': gv})
    for f in ('numStreetLights', 'category'):
        if got.get(f) != expected.get(f):
            diffs.append({'i': 'soa', 'field': f, 'expected': expected.get(f), 'file': got.get(f)})
    ee, ge = expected['entries'], got.get('entries') or []
    if len(ee) != len(ge) or got.get('lod_count', len(ge)) != len(ee) or got.get('dist_count', len(ge)) != len(ee):
        diffs.append({'i': 'count', 'field': 'count', 'expected': len(ee),
                      'file': {'entries': len(ge), 'lod': got.get('lod_count'), 'dist': got.get('dist_count')}})
    for i, (e, g) in enumerate(zip(ee, ge)):
        ep, gp = e['position'], g.get('position')
        if gp is None or len(gp) != 3 or math.dist(ep, gp) > pos_tol:
            diffs.append({'i': i, 'field': 'position', 'expected': ep, 'file': gp})
        ed, gd = e['direction'], g.get('direction')
        if gd is None or len(gd) != 3 or math.dist(ed, gd) > dir_tol:
            diffs.append({'i': i, 'field': 'direction', 'expected': ed, 'file': gd})
        for f in ('falloff', 'falloffExponent'):
            ev, gv = float(e[f]), g.get(f)
            if gv is None or abs(ev - float(gv)) > float_rel * max(1.0, abs(ev)):
                diffs.append({'i': i, 'field': f, 'expected': ev, 'file': gv})
        for f in ('RGBI', 'timeAndStateFlags', 'hash', 'coneInnerAngle', 'coneOuterAngleOrCapExt', 'coronaIntensity'):
            if g.get(f) != e[f]:
                diffs.append({'i': i, 'field': f, 'expected': e[f], 'file': g.get(f)})
    return diffs


def gate_lodlights(expected, got):
    """Hard gate checks for a LODLights ymap pair. Returns list of check dicts matching map_lights.gate format."""
    checks = []

    def ck(name, ok, detail=''):
        checks.append({'model': 'lodlights', 'check': name, 'ok': bool(ok), 'detail': detail})

    n_exp = len(expected['entries'])
    ge = got.get('entries') or []
    n_lod = got.get('lod_count', len(ge))
    n_dist = got.get('dist_count', len(ge))
    ck('lodlights count matches placed lights',
       n_exp > 0 and len(ge) == n_exp and n_lod == n_exp and n_dist == n_exp
       and not got.get('lod_has_dist') and not got.get('dist_has_lod'),
       'entries=%d lod=%s dist=%s expected=%d' % (len(ge), n_lod, n_dist, n_exp))

    lh, dh = got.get('lod_header') or {}, got.get('dist_header') or {}
    hdr_bad = []
    if lh.get('flags') != LOD_FLAGS or lh.get('contentFlags') != LOD_CONTENT_FLAGS:
        hdr_bad.append('lod flags=%s cf=%s' % (lh.get('flags'), lh.get('contentFlags')))
    if lh.get('parent') != expected['dist_name']:
        hdr_bad.append('lod parent=%r want %r' % (lh.get('parent'), expected['dist_name']))
    if dh.get('flags') != DIST_FLAGS or dh.get('contentFlags') != DIST_CONTENT_FLAGS:
        hdr_bad.append('dist flags=%s cf=%s' % (dh.get('flags'), dh.get('contentFlags')))
    if dh.get('parent'):
        hdr_bad.append('dist parent=%r want empty' % dh.get('parent'))
    if got.get('category') not in STREAM_PAD:
        hdr_bad.append('category=%s' % got.get('category'))
    ck('lodlights header flags, contentFlags and parent link', not hdr_bad,
       'ok' if not hdr_bad else '; '.join(hdr_bad))

    ext_bad = []
    if ge:
        cat = got.get('category', expected['category'])
        if cat in STREAM_PAD:
            emin, emax, lsmin, lsmax, dsmin, dsmax = _extents_for([e['position'] for e in ge], cat)
            for tag, h, want in (('lod', lh, {'emin': emin, 'emax': emax, 'smin': lsmin, 'smax': lsmax}),
                                 ('dist', dh, {'emin': emin, 'emax': emax, 'smin': dsmin, 'smax': dsmax})):
                for k, wv in want.items():
                    gv = h.get(k)
                    if gv is None or len(gv) != 3 or any(abs(float(a) - float(b)) > 0.05 for a, b in zip(wv, gv)):
                        ext_bad.append('%s.%s %s != %s' % (tag, k, gv, wv))
    ck('lodlights extents match positions', not ext_bad, 'ok' if not ext_bad else '; '.join(ext_bad[:3]))

    sl_bad = []
    nsl = got.get('numStreetLights')
    if nsl != expected['numStreetLights']:
        sl_bad.append('numStreetLights=%s expected=%d' % (nsl, expected['numStreetLights']))
    for i, e in enumerate(ge):
        tf = int(e['timeAndStateFlags'])
        sf1 = (tf >> 24) & 3
        lt = (tf >> 26) & 7
        if isinstance(nsl, int):
            if i < nsl and sf1 != 1:
                sl_bad.append('#%d in street prefix has sf1=%d' % (i, sf1))
            if i >= nsl and sf1 == 1:
                sl_bad.append('#%d outside street prefix has sf1=1' % i)
        if lt not in (1, 2, 4):
            sl_bad.append('#%d bad light type=%d' % (i, lt))
        dn = math.sqrt(sum(c * c for c in e['direction']))
        if abs(dn - 1.0) > 1e-2:
            sl_bad.append('#%d direction norm=%.3f' % (i, dn))
    ck('lodlights street-light prefix and flags', not sl_bad,
       'numStreetLights=%s/%d' % (nsl, len(ge)) if not sl_bad else '; '.join(sl_bad[:3]))

    diffs = compare_lodlights(expected, got)
    ck('lodlights readback: every entry, every field', len(diffs) == 0,
       '%d lights verified, 0 diffs' % n_exp if not diffs else '%d diffs: %s' % (len(diffs), diffs[:3]))
    return checks


def load_for_render(out, name):
    """Load CodeWalker read-back LODLights for light_render.py (prefers lodlights_readback.json, else reads stream ymaps)."""
    rbp = os.path.join(out, 'lodlights_readback.json')
    if os.path.isfile(rbp):
        data = json.load(open(rbp, encoding='utf-8'))
        rb = data.get('readback') or {}
        if rb.get('entries'):
            return rb
    stream = os.path.join(out, 'place', 'stream')
    lod_f = os.path.join(stream, name + '_lodlights.ymap')
    dist_f = os.path.join(stream, name + '_distantlights.ymap')
    if os.path.isfile(lod_f) and os.path.isfile(dist_f):
        return read_lodlights_pair(lod_f, dist_f, os.path.join(out, 'render', 'lodlights_rb'),
                                   names=[name + '_lodlights', name + '_distantlights'])
    return None
