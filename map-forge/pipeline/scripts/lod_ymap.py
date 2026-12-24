"""ymap files with LOD parent links: writer and CodeWalker read-back parser (ref).

mapkit.ymap_xml writes every entity as an orphan (parentIndex -1, numChildren 0). A chain needs the full set of fields,
and the ymap-level parent name, so this writes its own CMapData. Reading goes through MapKit's bin2xml (CodeWalker reads
the binary, the XML is what CodeWalker prints), never through the writer's own data.
"""
import os
import re
import sys
import xml.etree.ElementTree as ET

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import mapkit  # noqa: E402
import lod_rules as R  # noqa: E402


def _f(v):
    return ('%.6f' % v).rstrip('0').rstrip('.') if v != 0 else '0'


def ymap_xml(name, parent, flags, content_flags, entities, ext):
    """entities: dicts archetype, pos, rot (stored quaternion), sxy, sz, lod, child_lod, level (HD, LOD, SLOD1, ORPHANHD ...),
    parent (index into the parent ymap or own ymap, -1 none), num_children, flags. ext = (smin, smax, emin, emax)."""
    smin, smax, emin, emax = ext
    L = ['<?xml version="1.0" encoding="UTF-8"?>', '<CMapData>', ' <name>%s</name>' % name, (' <parent>%s</parent>' % parent) if parent else ' <parent />',
         ' <flags value="%d" />' % flags, ' <contentFlags value="%d" />' % content_flags]
    for tag, v in (('streamingExtentsMin', smin), ('streamingExtentsMax', smax), ('entitiesExtentsMin', emin), ('entitiesExtentsMax', emax)):
        L.append(' <%s x="%s" y="%s" z="%s" />' % (tag, _f(v[0]), _f(v[1]), _f(v[2])))
    L.append(' <entities>')
    for e in entities:
        L += ['  <Item type="CEntityDef">', '   <archetypeName>%s</archetypeName>' % e['archetype'], '   <flags value="%d" />' % e['flags'],
              '   <guid value="0" />', '   <position x="%s" y="%s" z="%s" />' % tuple(_f(c) for c in e['pos']),
              '   <rotation x="%s" y="%s" z="%s" w="%s" />' % tuple(_f(c) for c in e['rot']), '   <scaleXY value="%s" />' % _f(e.get('sxy', 1.0)),
              '   <scaleZ value="%s" />' % _f(e.get('sz', 1.0)), '   <parentIndex value="%d" />' % e['parent'], '   <lodDist value="%s" />' % _f(e['lod']),
              '   <childLodDist value="%s" />' % _f(e['child_lod']), '   <lodLevel>%s</lodLevel>' % R.LEVEL_NAME[e['level']],
              '   <numChildren value="%d" />' % e['num_children'], '   <priorityLevel>PRI_REQUIRED</priorityLevel>', '   <extensions />',
              '   <ambientOcclusionMultiplier value="255" />', '   <artificialAmbientOcclusion value="255" />', '   <tintValue value="0" />', '  </Item>']
    L += [' </entities>', ' <containerLods />', ' <boxOccluders />', ' <occludeModels />', ' <physicsDictionaries />',
          ' <instancedData>', '  <ImapLink />', '  <PropInstanceList />', '  <GrassInstanceList />', ' </instancedData>',
          ' <timeCycleModifiers />', ' <carGenerators />', ' <LODLightsSOA>', '  <direction />', '  <falloff />', '  <falloffExponent />',
          '  <timeAndStateFlags />', '  <hash />', '  <coneInnerAngle />', '  <coneOuterAngleOrCapExt />', '  <coronaIntensity />',
          ' </LODLightsSOA>', ' <DistantLODLightsSOA>', '  <position />', '  <RGBI />', '  <numStreetLights value="0" />',
          '  <category value="0" />', ' </DistantLODLightsSOA>', ' <block>', '  <version value="0" />', '  <flags value="0" />',
          '  <name>%s</name>' % name, '  <exportedBy>infrontofx map-forge lod</exportedBy>', '  <owner />', '  <time />', ' </block>', '</CMapData>']
    return '\n'.join(L) + '\n'


def _v(el, tag):
    c = el.find(tag)
    return c.get('value') if c is not None else None


def _xyz(el, tag):
    c = el.find(tag)
    return tuple(float(c.get(k)) for k in 'xyz')


def read_ymap(binfile, names, workdir):
    """CodeWalker reads the binary ymap -> dict(name, parent, flags, contentFlags, extents, entities[...]).
    names: archetype names to resolve CodeWalker's bare hash_XXXXXXXX."""
    xml = os.path.join(workdir, os.path.basename(binfile) + '.xml')
    mapkit.bin2xml(binfile, xml)
    return parse_ymap_xml(xml, names)


def parse_ymap_xml(xml, names):
    byhash = {'hash_%08X' % mapkit.joaat(n): n for n in names}
    root = ET.parse(xml).getroot()
    par = root.find('parent')
    pt = (par.text or '').strip() if par is not None else ''
    out = {'xml': xml, 'name': root.findtext('name'), 'parent': byhash.get(pt, pt),
           'flags': int(_v(root, 'flags')), 'contentFlags': int(_v(root, 'contentFlags')),
           'smin': _xyz(root, 'streamingExtentsMin'), 'smax': _xyz(root, 'streamingExtentsMax'),
           'emin': _xyz(root, 'entitiesExtentsMin'), 'emax': _xyz(root, 'entitiesExtentsMax'), 'entities': []}
    for it in root.find('entities'):
        a = it.findtext('archetypeName')
        q = it.find('rotation')
        out['entities'].append({
            'archetype': byhash.get(a, a), 'flags': int(_v(it, 'flags')), 'pos': _xyz(it, 'position'),
            'rot': tuple(float(q.get(k)) for k in 'xyzw'), 'sxy': float(_v(it, 'scaleXY')), 'sz': float(_v(it, 'scaleZ')),
            'parent': int(_v(it, 'parentIndex')), 'lod': float(_v(it, 'lodDist')), 'child_lod': float(_v(it, 'childLodDist')),
            'level': R.LEVEL_OF[it.findtext('lodLevel')], 'num_children': int(_v(it, 'numChildren'))})
    return out
