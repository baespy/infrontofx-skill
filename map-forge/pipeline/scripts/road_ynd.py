"""Vehicle path nodes for a new road (ref road track): add nodes along the spur to the base-game area file that
holds the join node, link them to it, write the binary through CodeWalker (RoadKit xml2ynd) and read it back.

FiveM streams a nodes<area>.ynd as a replacement of the whole base-game area file, so the output carries every base
node of that area plus the new ones. Vehicle nodes come first in a ynd and ped nodes after them: the new vehicle nodes
are appended after the last vehicle node, so every ped node id moves up by the number of new nodes. Links to those ped
nodes (in this file and in neighbouring area files) are renumbered; a neighbour file that needed it is written too.
"""
import copy
import os
import xml.etree.ElementTree as ET

import numpy as np

import mapkit
import road_lib as rl

JUNCTION = 4      # node Flags2 bit (3-link nodes carry it; 3 base nodes in area 911 have it without a heightmap)
OFFROAD = 8       # node Flags0 bit


def _set(it, tag, v):
    it.find(tag).set('value', str(int(v)))


def _link(to_area, to_node, flags, length):
    e = ET.Element('Item')
    for tag, v in (('ToAreaID', to_area), ('ToNodeID', to_node), ('Flags0', flags[0]), ('Flags1', flags[1]), ('Flags2', flags[2]),
                   ('LinkLength', max(1, min(255, int(round(length)))))):
        ET.SubElement(e, tag).set('value', str(int(v)))
    return e


def node_stations(L, cfg):
    first = cfg['kerb_radius'] - 1.0
    step = cfg.get('node_step_m', 12.0)
    s = list(np.arange(first, L - 3.0, step))
    if L - 2.0 - s[-1] > step * 0.4:
        s.append(L - 2.0)
    return [float(x) for x in s]


def build(ctx, rm, plan):
    cfg = ctx.cfg
    j = ctx.join
    area, jid = j['node']
    ydir = os.path.join(ctx.out, 'survey', 'ynd')
    src = os.path.join(ydir, 'nodes%d.ynd.xml' % area)
    tree = ET.parse(src)
    root = tree.getroot()
    vc = int(root.find('VehicleNodeCount').get('value'))
    nodes_el = root.find('Nodes')
    items = list(nodes_el)
    jn = next(it for it in items if int(it.find('NodeID').get('value')) == jid)
    ss = node_stations(plan['length'], cfg)
    pts = []
    for s in ss:
        p = rm.xy(s, 0.0)
        # the file keeps x, y in 1/4 m and z in 1/32 m: snap here so the read-back equals what was planned
        pts.append([round(float(p[0]) * 4) / 4, round(float(p[1]) * 4) / 4, round(float(rm.z_road(s, 0.0)) * 32) / 32])
    areas = {rl.area_id(p[0], p[1]) for p in pts}
    checks = []
    if areas != {area}:
        checks.append({'check': 'ynd one area', 'ok': False, 'detail': 'spur nodes fall in areas %s, join node in %d: multi-file write not built yet' % (sorted(areas), area)})
        return {'checks': checks}
    k = len(pts)
    # renumber links to ped nodes of this area (ids >= vc move up by k), here and in the neighbours
    def remap_links(it_list, file_area):
        n = 0
        for it in it_list:
            for l in it.find('Links'):
                if int(l.find('ToAreaID').get('value')) == area and int(l.find('ToNodeID').get('value')) >= vc:
                    l.find('ToNodeID').set('value', str(int(l.find('ToNodeID').get('value')) + k))
                    n += 1
        return n
    for it in items[vc:]:
        it.find('NodeID').set('value', str(int(it.find('NodeID').get('value')) + k))
    own_remap = remap_links(items, area)
    for jr in root.find('JunctionRefs') if root.find('JunctionRefs') is not None else []:
        if int(jr.find('AreaID').get('value')) == area and int(jr.find('NodeID').get('value')) >= vc:
            raise RuntimeError('junction ref to a ped node: not handled')
    neighbour_files = {}
    for f in sorted(os.listdir(ydir)):
        if not f.endswith('.ynd.xml') or f == os.path.basename(src):
            continue
        t2 = ET.parse(os.path.join(ydir, f))
        n2 = remap_links(list(t2.getroot().find('Nodes')), None)
        if n2:
            neighbour_files[f] = (t2, n2)
    # new nodes: copies of the join node's flags (no junction, no off-road), street name kept, linked in a chain
    jl = list(jn.find('Links'))
    fwd_flags = [int(jl[0].find('Flags%d' % i).get('value')) for i in range(3)]
    back_flags = [int(jl[-1].find('Flags%d' % i).get('value')) for i in range(3)]
    jpos = np.array([float(jn.find('Position').get(c)) for c in 'xyz'])
    new = []
    for i, p in enumerate(pts):
        it = copy.deepcopy(jn)
        _set(it, 'NodeID', vc + i)
        pe = it.find('Position')
        pe.set('x', '%.4f' % p[0])
        pe.set('y', '%.4f' % p[1])
        pe.set('z', '%.5f' % p[2])   # z is a multiple of 1/32: 4 decimals cut 9.03125 to 9.0312, which xml2ynd stored as 9.0 (ref)
        _set(it, 'Flags2', int(it.find('Flags2').get('value')) & ~JUNCTION)
        _set(it, 'Flags0', int(it.find('Flags0').get('value')) & ~OFFROAD)
        _set(it, 'Flags5', int(it.find('Flags5').get('value')) & ~1)   # no junction heightmap
        L = it.find('Links')
        for l in list(L):
            L.remove(l)
        prev = (area, jid, jpos) if i == 0 else (area, vc + i - 1, np.array(pts[i - 1]))
        L.append(_link(prev[0], prev[1], back_flags, np.linalg.norm(np.array(p) - prev[2])))
        if i + 1 < k:
            L.append(_link(area, vc + i + 1, fwd_flags, np.linalg.norm(np.array(pts[i + 1]) - np.array(p))))
        new.append(it)
    jn.find('Links').append(_link(area, vc, fwd_flags, np.linalg.norm(np.array(pts[0]) - jpos)))
    _set(jn, 'Flags2', int(jn.find('Flags2').get('value')) | JUNCTION)
    for el in list(nodes_el):
        nodes_el.remove(el)
    for el in items[:vc] + new + items[vc:]:
        nodes_el.append(el)
    root.find('VehicleNodeCount').set('value', str(vc + k))
    out_dir = os.path.join(ctx.out, 'ynd')
    os.makedirs(out_dir, exist_ok=True)
    xml = os.path.join(out_dir, 'nodes%d.ynd.xml' % area)
    tree.write(xml, encoding='UTF-8', xml_declaration=True)
    ynd = os.path.join(ctx.out, 'stream', 'nodes%d.ynd' % area)
    rl.roadkit('xml2ynd', xml, ynd)
    written = [ynd]
    for f, (t2, n2) in neighbour_files.items():
        x2 = os.path.join(out_dir, f)
        t2.write(x2, encoding='UTF-8', xml_declaration=True)
        b2 = os.path.join(ctx.out, 'stream', f[:-4])
        rl.roadkit('xml2ynd', x2, b2)
        written.append(b2)
    # read back and compare with the base file
    rb = os.path.join(out_dir, 'readback_%d.ynd.xml' % area)
    rl.roadkit('ynd2xml', ynd, rb)
    got = rl.Ynd(rb)
    base = rl.Ynd(src)
    checks.append({'check': 'ynd readback', 'ok': len(got.nodes) == len(base.nodes) + k and got.vc == base.vc + k,
                   'detail': 'CodeWalker read nodes%d.ynd: %d nodes (%d base + %d new), %d vehicle' % (area, len(got.nodes), len(base.nodes), k, got.vc)})
    # base nodes unchanged (positions, flags; links equal after the ped renumbering, plus the join node's new link)
    shift = lambda l: (l['area'], l['node'] + (k if (l['area'] == area and l['node'] >= vc) else 0))  # noqa: E731
    diffs = 0
    for b in base.nodes:
        nid = b['id'] + (k if b['id'] >= vc else 0)
        g = got.nodes[nid]
        want_links = [shift(l) for l in b['links']] + ([(area, vc)] if b['id'] == jid else [])
        want_f = list(b['f'])
        if b['id'] == jid:
            want_f[2] |= JUNCTION
        if np.abs(g['pos'] - b['pos']).max() > 1e-3 or g['f'] != want_f or [(l['area'], l['node']) for l in g['links']] != want_links:
            diffs += 1
    checks.append({'check': 'ynd base nodes kept', 'ok': diffs == 0, 'detail': '%d of %d base nodes differ (ped ids +%d: %d links in this file, %d in %d neighbour files renumbered)' % (
        diffs, len(base.nodes), k, own_remap, sum(v[1] for v in neighbour_files.values()), len(neighbour_files))})
    # new nodes on the road surface and in the middle of the carriageway, chained to the join node
    worst_z, worst_xy = 0.0, 0.0
    for i, p in enumerate(pts):
        g = got.nodes[vc + i]
        s = ss[i]
        worst_z = max(worst_z, abs(g['pos'][2] - rm.z_road(s, 0.0)))
        c = rm.xy(s, 0.0)
        worst_xy = max(worst_xy, float(np.hypot(*(g['pos'][:2] - c))))
    chain = all((area, vc + i - 1 if i else jid) in [(l['area'], l['node']) for l in got.nodes[vc + i]['links']] for i in range(k))
    back = (area, vc) in [(l['area'], l['node']) for l in got.nodes[jid]['links']]
    checks.append({'check': 'ynd nodes on road', 'ok': worst_z <= 0.03 and worst_xy <= 0.18 and chain and back,
                   'detail': '%d new nodes every %.0f m: within %.3f m of the surface and %.2f m of the centre line (file precision 1/32 m z, 1/4 m xy); linked both ways to base node %d (%s)' % (
                       k, cfg.get('node_step_m', 12.0), worst_z, worst_xy, jid, j['street'] or 'no name')})
    # reference: how far base nodes sit from the base surface (the game's own convention)
    bz = []
    for b in base.nodes[:base.vc]:
        if np.hypot(*(b['pos'][:2] - np.array(j['node_pos'][:2]))) < 60:
            h = ctx.surf.sample(b['pos'][0], b['pos'][1], b['pos'][2], 1.0, 1.0)
            if h:
                bz.append(b['pos'][2] - h[0])
    checks.append({'check': 'ynd base convention', 'ok': True, 'hard': False,
                   'detail': 'base nodes within 60 m sit %.2f..%.2f m from their surface (median %.2f)' % (min(bz), max(bz), float(np.median(bz))) if bz else 'no base nodes measured'})
    return {'checks': checks, 'files': [w.replace('\\', '/') for w in written], 'new_nodes': [{'id': vc + i, 'pos': p, 's': s} for i, (p, s) in enumerate(zip(pts, ss))],
            'join_node': [area, jid], 'ped_shift': k, 'neighbour_files_patched': sorted(neighbour_files)}
