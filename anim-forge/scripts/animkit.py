"""Shared animation helpers for the anim pipeline. Pure Python + numpy; no Blender, no Sollumz.

- write_ycd_xml(): CodeWalker ClipDictionary XML from per-bone per-frame arrays (any bones, tracks, fps,
  several clips).
- read_ycd_xml(): decode a CodeWalker ClipDictionary XML (the read-back of a binary .ycd) into arrays, every channel
  type CodeWalker writes (StaticFloat/Vector3/Quaternion, RawFloat, QuantizeFloat, IndirectQuantizeFloat, LinearFloat,
  CachedQuaternion1/2), several sequences (SequenceFrameLimit). Written independently of Sollumz's szio decoder.
- read_skeleton_xml(): bones (name, tag, parent, rest translation/rotation/scale) from a .ydr/.yft/.ydd XML or a
  skeleton-only XML.
- gate_clip(): the hard checks (see GATE below). fk(): world joint positions per frame for previews.

Track ids (Sollumz Track enum): 0 bone position, 1 bone rotation (quaternion x y z w), 2 bone scale, 5 mover position,
6 mover rotation, 17/18 UV0/UV1 rows (globalAnimUV0/1), 7/8/27.. camera.
"""
import math
import xml.etree.ElementTree as ET

import numpy as np

QUAT_TRACKS = {1, 6, 8}
VEC3_TRACKS = {0, 2, 5, 7, 17, 18}
QUANTUM = {0: 0.0005, 1: 0.00002, 2: 0.0002, 5: 0.0005, 6: 0.00002, 17: 0.00005, 18: 0.00005}


def joaat(s):
    h = 0
    for c in s.lower().encode():
        h = (h + c) & 0xFFFFFFFF
        h = (h + (h << 10)) & 0xFFFFFFFF
        h ^= h >> 6
    h = (h + (h << 3)) & 0xFFFFFFFF
    h ^= h >> 11
    return (h + (h << 15)) & 0xFFFFFFFF


def ped_tag(name):
    """Bone tag the RAGE skeleton derives from a bone name (Sollumz BoneProperties.calc_tag_hash). Ped SKEL_* bones
    use fixed historical ids instead (SKEL_Pelvis 11816); take those from a real skeleton, never from this."""
    h = 0
    for ch in name.upper():
        h = (h << 4) + ord(ch)
        x = h & 0xF0000000
        if x:
            h ^= x >> 24
        h &= ~x
    return h % 0xFE8F + 0x170


def same_name(text, name):
    """CodeWalker writes a hash either as the name it knows or as hash_XXXXXXXX."""
    t = (text or '').strip()
    if t.lower() == name.lower():
        return True
    return t.lower() == ('hash_%08x' % joaat(name))


# ---------------------------------------------------------------- write

def _chan(v, quantum):
    v = np.asarray(v, float)
    if np.ptp(v) < quantum:
        return '        <Item>\n         <Type value="StaticFloat" />\n         <Value value="%.9g" />\n        </Item>\n' % v[0]
    lo = float(v.min())
    vals = "\n".join("          " + " ".join("%.9g" % x for x in v[i:i + 10]) for i in range(0, len(v), 10))
    return ('        <Item>\n         <Type value="QuantizeFloat" />\n         <Quantum value="%.9g" />\n         <Offset value="%.9g" />\n'
            '         <Values>\n%s\n         </Values>\n        </Item>\n') % (quantum, lo, vals)


def continuous_quats(Q):
    Q = np.array(Q, float)
    Q /= np.linalg.norm(Q, axis=1, keepdims=True)
    for i in range(1, len(Q)):
        if Q[i] @ Q[i - 1] < 0:
            Q[i] = -Q[i]
    return Q


def write_ycd_xml(path, anims, clips):
    """anims: [{name, frames, duration, tracks: [(bone_id, track, array (frames, 3|4))], flags?}]
    clips: [{name, anim, start?, end?, rate?}] (one animation per clip; start/end in seconds of that animation)."""
    out_a = []
    for a in anims:
        F = int(a['frames'])
        ent = sorted(a['tracks'], key=lambda e: (e[1], e[0]))
        ids, body = [], []
        for bone, track, arr in ent:
            arr = np.asarray(arr, float)
            assert arr.shape[0] == F, 'bone %s track %s has %d frames, want %d' % (bone, track, arr.shape[0], F)
            if track in QUAT_TRACKS:
                arr = continuous_quats(arr)
            fmt = 1 if track in QUAT_TRACKS else 0
            q = QUANTUM.get(track, 0.0005)
            ids.append('    <Item>\n     <BoneId value="%d" />\n     <Track value="%d" />\n     <Unk0 value="%d" />\n    </Item>\n' % (bone, track, fmt))
            body.append("      <Item>\n       <Channels>\n" + "".join(_chan(arr[:, k], q) for k in range(arr.shape[1])) + "       </Channels>\n      </Item>\n")
        nm = a['name']
        out_a.append(('  <Item>\n   <Hash>%s</Hash>\n   <Unknown10 value="%d" />\n   <FrameCount value="%d" />\n   <SequenceFrameLimit value="%d" />\n'
                      '   <Duration value="%.7g" />\n   <Unknown1C>hash_%08X</Unknown1C>\n   <BoneIds>\n%s   </BoneIds>\n   <Sequences>\n'
                      '    <Item>\n     <Hash />\n     <FrameCount value="%d" />\n     <SequenceData>\n%s     </SequenceData>\n    </Item>\n'
                      '   </Sequences>\n  </Item>\n') % (nm, int(a.get('flags', 0)), F, F + 30, float(a['duration']),
                                                       (joaat(nm) + 1) & 0xFFFFFFFF, "".join(ids), F, "".join(body)))
    by = {a['name']: a for a in anims}
    out_c = []
    for c in clips:
        a = by[c['anim']]
        end = c.get('end', float(a['duration']))
        out_c.append(('  <Item>\n   <Hash>%s</Hash>\n   <Name>pack:/%s.clip</Name>\n   <Type value="Animation" />\n   <Unknown30 value="0" />\n'
                      '   <Tags />\n   <Properties />\n   <AnimationHash>%s</AnimationHash>\n   <StartTime value="%.7g" />\n   <EndTime value="%.7g" />\n'
                      '   <Rate value="%.7g" />\n  </Item>\n') % (c['name'], c['name'], c['anim'], c.get('start', 0.0), end, c.get('rate', 1.0)))
    text = '<?xml version="1.0" encoding="UTF-8"?>\n<ClipDictionary>\n <Clips>\n%s </Clips>\n <Animations>\n%s </Animations>\n</ClipDictionary>\n' % ("".join(out_c), "".join(out_a))
    with open(path, 'w', encoding='utf-8', newline='\n') as f:
        f.write(text)
    return path


# ---------------------------------------------------------------- read

def _v(el, tag, default=None, cast=float):
    x = el.find(tag)
    if x is None:
        return default
    if x.get('value') is not None:
        return cast(x.get('value'))
    return x.text


def _floats(el, tag):
    x = el.find(tag)
    if x is None or not (x.text or '').strip():
        return np.zeros(0)
    return np.array(x.text.split(), float)


def _channel_values(ch, n):
    """-> (kind, values over n frames or None for cached quaternion, extra)"""
    t = ch.find('Type').get('value')
    if t == 'StaticFloat':
        return t, np.full(n, _v(ch, 'Value')), None
    if t in ('StaticVector3', 'StaticQuaternion'):
        e = ch.find('Value')
        keys = ('x', 'y', 'z') if t == 'StaticVector3' else ('x', 'y', 'z', 'w')
        return t, np.tile([float(e.get(k)) for k in keys], (n, 1)), None
    if t in ('RawFloat', 'QuantizeFloat', 'LinearFloat'):
        vals = _floats(ch, 'Values')
        if len(vals) == 0:
            raise ValueError('%s channel without values' % t)
        idx = np.arange(n) % len(vals)
        return t, vals[idx], None
    if t == 'IndirectQuantizeFloat':
        vals, frames = _floats(ch, 'Values'), _floats(ch, 'Frames').astype(int)
        idx = frames[np.arange(n) % len(frames)] % len(vals)
        return t, vals[idx], None
    if t in ('CachedQuaternion1', 'CachedQuaternion2'):
        qi = int(_v(ch, 'QuatIndex', 0, int))
        return t, None, qi
    raise ValueError('unknown channel type %s' % t)


def _decode_seq_item(item, track, n):
    chans = item.findall('Channels/Item')
    vals, cached = [], None
    for ch in chans:
        kind, v, qi = _channel_values(ch, n)
        if v is None:
            cached = (kind, qi)
            continue
        vals.append(v)
    if len(vals) == 1 and vals[0].ndim == 2:
        out = vals[0]
    else:
        cols = [v if v.ndim == 1 else v[:, 0] for v in vals]
        if cached is not None and len(cols) == 3:
            # the left-out component is rebuilt from the other three and put back at QuatIndex. CachedQuaternion1 keeps
            # x y z w order, CachedQuaternion2 w x y z (same reading as Sollumz/CodeWalker); with four explicit
            # channels the cached entry is ignored and the order is x y z w.
            xyz = np.stack(cols, 1)
            w = np.sqrt(np.clip(1 - (xyz ** 2).sum(1), 0, None))
            cols.insert(cached[1], w)
            if cached[0] == 'CachedQuaternion2':
                cols = cols[1:] + cols[:1]
        out = np.stack(cols, 1)
    return out


def read_ycd_xml(path):
    """-> {'clips': [...], 'anims': {hash_text: {'frames', 'duration', 'limit', 'flags', 'tracks': {(bone, track): (F,k)}}}}"""
    r = ET.parse(path).getroot()
    clips = []
    for c in r.findall('Clips/Item'):
        typ = c.find('Type').get('value')
        if typ == 'AnimationList':
            parts = [((x.findtext('AnimationHash') or '').strip(), _v(x, 'StartTime', 0.0), _v(x, 'EndTime', 0.0), _v(x, 'Rate', 1.0))
                     for x in c.findall('Animations/Item')]
        else:
            parts = [((c.findtext('AnimationHash') or '').strip(), _v(c, 'StartTime', 0.0), _v(c, 'EndTime', 0.0), _v(c, 'Rate', 1.0))]
        clips.append({'hash': (c.findtext('Hash') or '').strip(), 'name': (c.findtext('Name') or '').strip(), 'type': typ,
                      'anim': parts[0][0] if parts else '', 'start': parts[0][1] if parts else 0.0,
                      'end': parts[0][2] if parts else 0.0, 'rate': parts[0][3] if parts else 1.0, 'parts': parts,
                      'duration': _v(c, 'Duration', None)})
    anims = {}
    for a in r.findall('Animations/Item'):
        F = int(_v(a, 'FrameCount', 0, int))
        limit = int(_v(a, 'SequenceFrameLimit', F, int))
        seqs = a.findall('Sequences/Item')
        ids = [(int(_v(b, 'BoneId', 0, int)), int(_v(b, 'Track', 0, int))) for b in a.findall('BoneIds/Item')]
        if len(seqs) <= 1:
            limit = F + 30
        parts = {k: [] for k in ids}
        for si, s in enumerate(seqs):
            sf = int(_v(s, 'FrameCount', 0, int))
            take = min(sf, limit, max(0, F - si * limit)) if len(seqs) > 1 else F
            items = s.findall('SequenceData/Item')
            if len(items) != len(ids):
                raise ValueError('sequence %d has %d data items for %d bone ids' % (si, len(items), len(ids)))
            for k, item in zip(ids, items):
                parts[k].append(_decode_seq_item(item, k[1], take))
        tracks = {k: np.concatenate(v, 0)[:F] for k, v in parts.items()}
        anims[(a.findtext('Hash') or '').strip()] = {'frames': F, 'duration': _v(a, 'Duration', 0.0), 'limit': limit,
                                                     'flags': int(_v(a, 'Unknown10', 0, int)), 'sequences': len(seqs),
                                                     'tracks': tracks}
    return {'clips': clips, 'anims': anims}


def find_anim(ycd, name):
    for k, a in ycd['anims'].items():
        if same_name(k, name):
            return a
    return None


def find_clip(ycd, name):
    for c in ycd['clips']:
        if same_name(c['hash'], name):
            return c
    return None


def clip_view(ycd, clip, skeleton_tags=None):
    """The body animation a clip plays, cut to the clip's time window: {'frames', 'duration', 'tracks', 'anim', 'f0', 'f1',
    'fps'}. For an AnimationList clip the part animating the most skeleton bones is taken (the others are face or
    props). Frame index = time * (frames - 1) / duration."""
    best = None
    for h, t0, t1, rate in clip['parts']:
        a = find_anim(ycd, h)
        if a is None:
            continue
        n = sum(1 for (b, t) in a['tracks'] if t in (0, 1) and (skeleton_tags is None or b in skeleton_tags))
        if best is None or n > best[0]:
            best = (n, h, a, t0, t1, rate)
    if best is None:
        return None
    _, h, a, t0, t1, rate = best
    F, D = a['frames'], a['duration'] or 1e-9
    fps = (F - 1) / D
    f0 = int(round(t0 * fps))
    f1 = int(round(t1 * fps)) if t1 > t0 else F - 1
    f1 = min(max(f1, f0), F - 1)
    tracks = {k: v[f0:f1 + 1] for k, v in a['tracks'].items()}
    return {'frames': f1 - f0 + 1, 'duration': (f1 - f0) / fps, 'tracks': tracks, 'anim': h, 'f0': f0, 'f1': f1,
            'fps': fps, 'rate': rate, 'anim_frames': F, 'anim_duration': a['duration']}


# ---------------------------------------------------------------- skeleton

def read_skeleton_xml(path):
    """Bones from a CodeWalker .ydr/.yft/.ydd XML (first Skeleton found) or a file whose root is <Skeleton>."""
    r = ET.parse(path).getroot()
    sk = r if r.tag == 'Skeleton' else r.find('.//Skeleton')
    if sk is None:
        return []
    bones = []
    for i, b in enumerate(sk.findall('Bones/Item')):
        def vec(tag, keys):
            e = b.find(tag)
            return [float(e.get(k)) for k in keys] if e is not None else None
        bones.append({'i': i, 'name': (b.findtext('Name') or '').strip(), 'tag': int(_v(b, 'Tag', 0, int)),
                      'parent': int(_v(b, 'ParentIndex', -1, int)),
                      't': vec('Translation', 'xyz') or [0, 0, 0], 'r': vec('Rotation', 'xyzw') or [0, 0, 0, 1],
                      's': vec('Scale', 'xyz') or [1, 1, 1]})
    return bones


def qmat(q):
    x, y, z, w = q
    return np.array([[1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)],
                     [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
                     [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]])


def fk(bones, anim, frames=None):
    """World joint positions (F, nbones, 3): each bone = parent * (T * R) with the clip's local values where animated,
    the skeleton's rest values elsewhere. Mover tracks are ignored (in-place)."""
    F = anim['frames']
    frames = range(F) if frames is None else frames
    by_tag = {b['tag']: b for b in bones}
    out = []
    for f in frames:
        W = [None] * len(bones)
        P = np.zeros((len(bones), 3))
        for b in bones:
            t = np.array(b['t'], float)
            q = np.array(b['r'], float)
            if (b['tag'], 0) in anim['tracks']:
                t = anim['tracks'][(b['tag'], 0)][f]
            if (b['tag'], 1) in anim['tracks']:
                q = anim['tracks'][(b['tag'], 1)][f]
            M = np.eye(4)
            M[:3, :3] = qmat(q / (np.linalg.norm(q) or 1))
            M[:3, 3] = t
            W[b['i']] = M if b['parent'] < 0 else W[b['parent']] @ M
            P[b['i']] = W[b['i']][:3, 3]
        out.append(P)
    del by_tag
    return np.array(out)


# ---------------------------------------------------------------- authoring helpers (keys route)

def qmul(a, b):
    """Hamilton product, x y z w order."""
    ax, ay, az, aw = a
    bx, by, bz, bw = b
    return np.array([aw * bx + ax * bw + ay * bz - az * by, aw * by - ax * bz + ay * bw + az * bx,
                     aw * bz + ax * by - ay * bx + az * bw, aw * bw - ax * bx - ay * by - az * bz])


def qaxis(axis, deg):
    ax = np.asarray(axis, float)
    ax = ax / (np.linalg.norm(ax) or 1)
    h = math.radians(deg) / 2
    return np.r_[ax * math.sin(h), math.cos(h)]


def _rotvec(q):
    q = q / np.linalg.norm(q)
    if q[3] < 0:
        q = -q
    s = np.linalg.norm(q[:3])
    if s < 1e-12:
        return np.zeros(3)
    return q[:3] / s * 2 * math.atan2(s, q[3])


def _from_rotvec(v):
    a = np.linalg.norm(v)
    if a < 1e-12:
        return np.array([0.0, 0, 0, 1])
    return np.r_[v / a * math.sin(a / 2), math.cos(a / 2)]


def _sample(times, values, ts, loop, duration):
    """Catmull-Rom through (times, values) evaluated at ts; with loop the curve wraps at duration (first key repeated)."""
    times = list(times)
    values = [np.asarray(v, float) for v in values]
    if loop:
        if times[-1] < duration - 1e-9:
            times = times + [duration]
            values = values + [values[0]]
        ext_t = [times[-2] - duration] + times + [duration + times[1]]
        ext_v = [values[-2]] + values + [values[1]]
    else:
        ext_t = [times[0] - 1.0] + times + [times[-1] + 1.0]
        ext_v = [values[0]] + values + [values[-1]]
    out = []
    for t in ts:
        t = min(max(t, times[0]), times[-1])
        i = max(1, min(len(ext_t) - 3, next(j for j in range(1, len(ext_t) - 1) if ext_t[j + 1] >= t - 1e-12)))
        t0, t1 = ext_t[i], ext_t[i + 1]
        u = 0.0 if t1 <= t0 else (t - t0) / (t1 - t0)
        p0, p1, p2, p3 = ext_v[i - 1], ext_v[i], ext_v[i + 1], ext_v[i + 2]
        out.append(0.5 * ((2 * p1) + (-p0 + p2) * u + (2 * p0 - 5 * p1 + 4 * p2 - p3) * u * u + (-p0 + 3 * p1 - 3 * p2 + p3) * u ** 3))
    return np.array(out)


def keyed_rotation(rest_q, keys, frames, fps, loop=True):
    """rest quaternion x a smooth local delta. keys: [(time_s, [(axis xyz, deg), ...]), ...] (deltas compose in order,
    in the bone's own frame). Interpolated as rotation vectors through Catmull-Rom; loop repeats the first key at the end."""
    duration = (frames - 1) / fps
    vecs = []
    for _, parts in keys:
        q = np.array([0.0, 0, 0, 1])
        for axis, deg in parts:
            q = qmul(q, qaxis(axis, deg))
        vecs.append(_rotvec(q))
    ts = np.arange(frames) / fps
    rv = _sample([kt for kt, _ in keys], vecs, ts, loop, duration)
    rest = np.asarray(rest_q, float)
    return np.array([qmul(rest, _from_rotvec(v)) for v in rv])


def _qconj(q):
    return np.array([-q[0], -q[1], -q[2], q[3]])


def _mat_to_quat(m):
    t = m[0, 0] + m[1, 1] + m[2, 2]
    if t > 0:
        s = math.sqrt(t + 1.0) * 2
        q = [(m[2, 1] - m[1, 2]) / s, (m[0, 2] - m[2, 0]) / s, (m[1, 0] - m[0, 1]) / s, 0.25 * s]
    elif m[0, 0] > m[1, 1] and m[0, 0] > m[2, 2]:
        s = math.sqrt(1.0 + m[0, 0] - m[1, 1] - m[2, 2]) * 2
        q = [0.25 * s, (m[0, 1] + m[1, 0]) / s, (m[0, 2] + m[2, 0]) / s, (m[2, 1] - m[1, 2]) / s]
    elif m[1, 1] > m[2, 2]:
        s = math.sqrt(1.0 + m[1, 1] - m[0, 0] - m[2, 2]) * 2
        q = [(m[0, 1] + m[1, 0]) / s, 0.25 * s, (m[1, 2] + m[2, 1]) / s, (m[0, 2] - m[2, 0]) / s]
    else:
        s = math.sqrt(1.0 + m[2, 2] - m[0, 0] - m[1, 1]) * 2
        q = [(m[0, 2] + m[2, 0]) / s, (m[1, 2] + m[2, 1]) / s, 0.25 * s, (m[1, 0] - m[0, 1]) / s]
    q = np.array(q)
    return q / np.linalg.norm(q)


def _rot_between(a, b):
    a = np.asarray(a, float) / np.linalg.norm(a)
    b = np.asarray(b, float) / np.linalg.norm(b)
    c = np.cross(a, b)
    d = float(a @ b)
    if d < -0.999999:
        ax = np.cross(a, [1, 0, 0]) if abs(a[0]) < 0.9 else np.cross(a, [0, 1, 0])
        return qaxis(ax, 180)
    q = np.r_[c, 1 + d]
    return q / np.linalg.norm(q)


def world_rots(bones, local):
    """World rotation matrices and positions with local quaternion overrides {tag: q} (rest elsewhere)."""
    R = [None] * len(bones)
    P = [None] * len(bones)
    for b in bones:
        q = np.asarray(local.get(b['tag'], b['r']), float)
        lr = qmat(q / np.linalg.norm(q))
        t = np.asarray(b['t'], float)
        if b['parent'] < 0:
            R[b['i']], P[b['i']] = lr, t
        else:
            R[b['i']] = R[b['parent']] @ lr
            P[b['i']] = P[b['parent']] + R[b['parent']] @ t
    return R, P


def pose_from_aims(bones, steps, root_q=(0, 0, 0, 1)):
    """A pose as local quaternions {tag: q}, built in order from world-space instructions (ped facing +Y, Z up, its
    right hand on +X). steps: [("aim", bone, child, (x, y, z)) | ("turn", bone, (axis x y z), deg)]. "aim" swings the
    bone so its child lies along the direction; "turn" rotates the bone about a world axis. SKEL_ROOT gets root_q
    (identity = facing +Y, which every game ped clip uses)."""
    by = {b['name']: b for b in bones}
    local = {0: np.asarray(root_q, float)} if any(b['tag'] == 0 for b in bones) else {}
    for st in steps:
        R, P = world_rots(bones, local)
        b = by[st[1]]
        parent_R = R[b['parent']] if b['parent'] >= 0 else np.eye(3)
        if st[0] == 'aim':
            c = by[st[2]]
            d = P[c['i']] - P[b['i']]
            r = qmat(_rot_between(d, st[3]))
        else:
            r = qmat(qaxis(st[2], st[3]))
        new_world = r @ R[b['i']]
        local[b['tag']] = _mat_to_quat(parent_R.T @ new_world)
    return local


def keyed_quats(rest_q, keys, frames, fps, loop=True):
    """Smooth path through key local quaternions [(time_s, q)], as deltas from rest (Catmull-Rom on rotation vectors)."""
    duration = (frames - 1) / fps
    rest = np.asarray(rest_q, float)
    vecs = [_rotvec(qmul(_qconj(rest), np.asarray(q, float))) for _, q in keys]
    rv = _sample([kt for kt, _ in keys], vecs, np.arange(frames) / fps, loop, duration)
    return np.array([qmul(rest, _from_rotvec(v)) for v in rv])


def keyed_vector(base, keys, frames, fps, loop=True):
    """base + smooth offsets. keys: [(time_s, (dx, dy, dz)), ...]"""
    duration = (frames - 1) / fps
    ts = np.arange(frames) / fps
    off = _sample([kt for kt, _ in keys], [v for _, v in keys], ts, loop, duration)
    return np.asarray(base, float)[None, :] + off


# ---------------------------------------------------------------- gate

def quat_step_deg(Q):
    d = np.abs((Q[1:] * Q[:-1]).sum(1)).clip(0, 1)
    return np.degrees(2 * np.arccos(d))


def lowpass2(x, rate, cutoff):
    """Zero-phase 2nd-order Butterworth low-pass along axis 0 (forward + backward, odd-reflected edges, steady-state
    start). numpy only (importing scipy.signal is slow). Unchanged when cutoff >= rate / 2."""
    x = np.asarray(x, float)
    n = len(x)
    if cutoff <= 0 or cutoff >= rate / 2 or n < 4:
        return x.copy()
    K = math.tan(math.pi * cutoff / rate)
    nm = 1.0 / (1 + math.sqrt(2) * K + K * K)
    b0 = K * K * nm
    b1, b2 = 2 * b0, b0
    a1, a2 = 2 * (K * K - 1) * nm, (1 - math.sqrt(2) * K + K * K) * nm
    pad = min(n - 1, 12)

    def run(v):
        z1 = (1 - b0) * v[0]
        z2 = (b2 - a2) * v[0]
        out = np.empty_like(v)
        for i in range(len(v)):
            xi = v[i]
            yi = b0 * xi + z1
            z1 = b1 * xi - a1 * yi + z2
            z2 = b2 * xi - a2 * yi
            out[i] = yi
        return out
    ext = np.concatenate([2 * x[:1] - x[pad:0:-1], x, 2 * x[-1:] - x[-2:-pad - 2:-1]])
    y = run(ext)
    y = run(y[::-1])[::-1]
    return y[pad:pad + n]


def track_jitter_deg(Q, fps, cutoff=6.0):
    """RMS angle (deg) between a rotation track and its zero-phase low-pass at cutoff Hz (2nd order Butterworth)."""
    U = continuous_quats(np.asarray(Q, float) / np.linalg.norm(Q, axis=1, keepdims=True))
    if len(U) < 16 or cutoff >= fps / 2:
        return 0.0
    L = lowpass2(U, fps, cutoff)
    L /= np.linalg.norm(L, axis=1, keepdims=True)
    d = np.degrees(2 * np.arccos(np.abs((U * L).sum(1)).clip(0, 1)))
    return float(np.sqrt((d ** 2).mean()))


def gate_clip(ycd, spec, skeleton_tags=None):
    """Hard checks on a decoded read-back. spec keys: dict, clips [{name, anim}], frames, fps (or duration), loop (bool),
    max_rot_step_deg (default 720 deg/s / fps), max_pos_step_m (default 3 m/s / fps), spike_ratio (default 6),
    allow_tracks (default [0,1,2,5,6,17,18]), motion ("dance": 3000 deg/s step limit), check_jitter (bool), jitter_deg
    (default 3.0). Returns [(ok, label)]."""
    res = []

    def check(ok, label):
        res.append((bool(ok), label))

    fps = float(spec.get('fps', 30))
    for c in spec['clips']:
        found = [x for x in ycd['clips'] if same_name(x['hash'], c['name'])]
        check(found, 'clip %s present' % c['name'])
        if not found:
            continue
        cl = found[0]
        if c.get('anim'):
            check(any(same_name(p[0], c['anim']) for p in cl['parts']), 'clip %s plays animation %s (%s)' % (c['name'], c['anim'], cl['anim']))
        missing = [p[0] for p in cl['parts'] if find_anim(ycd, p[0]) is None]
        check(not missing, 'every animation the clip names exists (%s)' % (missing or 'ok'))
        a = clip_view(ycd, cl, skeleton_tags)
        if a is None:
            continue
        want_frames = c.get('frames', spec.get('frames'))
        if want_frames:
            check(a['frames'] == int(want_frames), 'clip %s frames %d (want %d)' % (c['name'], a['frames'], int(want_frames)))
        want_dur = c.get('duration', spec.get('duration') or ((int(want_frames) - 1) / fps if want_frames else None))
        if want_dur:
            check(abs(a['duration'] - want_dur) <= 0.5 / fps, 'clip %s duration %.3f s (want %.3f)' % (c['name'], a['duration'], want_dur))
        check(abs(a['fps'] - fps) < 0.05 * fps, 'clip %s keys per second %.2f (want %.2f)' % (c['name'], a['fps'], fps))
        allow = set(spec.get('allow_tracks', [0, 1, 2, 5, 6, 17, 18]))
        bad_tr = sorted({t for (_, t) in a['tracks'] if t not in allow})
        check(not bad_tr, 'tracks allowed (%s)' % (bad_tr or 'ok'))
        if skeleton_tags is not None:
            unknown = sorted({b for (b, t) in a['tracks'] if t in (0, 1, 2) and b not in skeleton_tags})
            label = 'every animated bone exists in the skeleton (%d unknown%s)' % (len(unknown), (': ' + ', '.join(map(str, unknown[:8]))) if unknown else '')
            if spec.get('unknown_bones') == 'warn':   # game clips carry bones of other ped skeletons; the game ignores them
                res.append((True, label + (' [warn only]' if unknown else '')))
            else:
                check(not unknown, label)
        # Limits calibrated on the game's own clips: shipped ped idles peak at 30 deg per 30 fps key on the
        # hands and 0.015 m on the root, so 1350 deg/s and 7.5 m/s only catch broken data. A "pop" is a key that leaves
        # and comes straight back (step i and i+1 both > pop_deg while keys i-1 and i+1 nearly agree): a decode or
        # authoring glitch even when it stays under the hard limit.
        # "motion": "dance" (video route): the game's own dance and celebration clips (2226 arm, hand and thigh
        # tracks) peak at p99 1318 deg/s and up to 2898 deg/s (freakout, oh_snap hands; two outliers above 5000), so
        # 1350 deg/s would refuse real dance accents; dance clips get 3000 deg/s. The pop and jitter checks still apply.
        rot_lim = float(spec.get('max_rot_step_deg', (3000.0 if spec.get('motion') == 'dance' else 1350.0) / fps))
        pos_lim = float(spec.get('max_pos_step_m', 7.5 / fps))
        pop_deg = float(spec.get('pop_deg', 12.0))
        pop_m = float(spec.get('pop_m', 0.05))
        worst_rot, worst_pos, spikes, nonunit = (0.0, None), (0.0, None), [], 0.0
        for (b, t), arr in a['tracks'].items():
            if len(arr) < 2:
                continue
            if t in QUAT_TRACKS:
                n = np.linalg.norm(arr, axis=1)
                nonunit = max(nonunit, float(np.abs(n - 1).max()))
                U = arr / n[:, None]
                st = quat_step_deg(U)
                lim, pop = rot_lim, pop_deg
                two = np.degrees(2 * np.arccos(np.abs((U[2:] * U[:-2]).sum(1)).clip(0, 1))) if len(U) > 2 else np.zeros(0)
                if st.max() > worst_rot[0]:
                    worst_rot = (float(st.max()), b)
            elif t in (0, 5):
                st = np.linalg.norm(np.diff(arr, axis=0), axis=1)
                lim, pop = (pos_lim, pop_m) if t == 0 else (pos_lim * 4, pop_m * 4)
                two = np.linalg.norm(arr[2:] - arr[:-2], axis=1) if len(arr) > 2 else np.zeros(0)
                if st.max() > worst_pos[0]:
                    worst_pos = (float(st.max()), b)
            else:
                continue
            if st.max() > lim:
                spikes.append(('step', b, t, int(st.argmax()), round(float(st.max()), 4)))
            if len(two):
                popped = np.where((st[:-1] > pop) & (st[1:] > pop) & (two < 0.3 * np.minimum(st[:-1], st[1:])))[0]
                if len(popped):
                    spikes.append(('pop', b, t, int(popped[0]) + 1, round(float(st[popped[0]]), 4)))
        check(nonunit < 2e-3, 'rotations are unit quaternions (%.5f)' % nonunit)
        if spec.get('check_jitter'):
            # Jitter = what is left above 6 Hz: RMS angle between each rotation track and its zero-phase 6 Hz low-pass.
            # The game's own dance clips (5174 nightclub tracks) measure p50 0.15, p99 2.13, max 6.2 deg (sharp
            # hits); 3.0 deg passes real dance accents and stops shaking keys. Hz-based, so 30 and 60 fps compare.
            jit_lim = float(spec.get('jitter_deg', 3.0))
            worst_j = (0.0, None)
            for (b, t), arr in a['tracks'].items():
                if t in QUAT_TRACKS and len(arr) >= 16:
                    j = track_jitter_deg(arr, a['fps'])
                    if j > worst_j[0]:
                        worst_j = (j, b)
            check(worst_j[0] <= jit_lim, 'smooth: no jitter above 6 Hz (worst %.2f deg RMS on %s, limit %.1f) at %.0f keys/s' % (
                worst_j[0], worst_j[1], jit_lim, a['fps']))
        check(not spikes, 'no bone jumps between keys (worst rot %.2f deg on %s, pos %.4f m on %s; limits %.1f deg, %.3f m%s)' % (
            worst_rot[0], worst_rot[1], worst_pos[0], worst_pos[1], rot_lim, pos_lim,
            '; spikes ' + str(spikes[:4]) if spikes else ''))
        if c.get('loop', spec.get('loop')):
            gap_r, gap_p = 0.0, 0.0
            for (b, t), arr in a['tracks'].items():
                if t in QUAT_TRACKS:
                    q0, q1 = arr[0] / np.linalg.norm(arr[0]), arr[-1] / np.linalg.norm(arr[-1])
                    gap_r = max(gap_r, math.degrees(2 * math.acos(min(1.0, abs(float(q0 @ q1))))))
                elif t in (17, 18):
                    # UV rows: the offset (z) wraps at 1; a flipbook or a scroll closes when last -> first is either
                    # nothing or one ordinary step, measured modulo 1
                    d = np.abs(arr[0] - arr[-1])
                    dz = (arr[0, 2] - arr[-1, 2]) % 1.0
                    steps = np.diff(arr[:, 2]) % 1.0
                    steps = steps[steps > 1e-6]
                    usual = float(np.median(steps)) if len(steps) else 0.0
                    wrap = min(dz, 1 - dz, abs(dz - usual))
                    gap_p = max(gap_p, float(max(d[0], d[1], wrap)))
                elif t in (0, 2):
                    gap_p = max(gap_p, float(np.abs(arr[0] - arr[-1]).max()))
            check(gap_r <= float(spec.get('loop_tol_deg', 0.5)) and gap_p <= float(spec.get('loop_tol_m', 0.002)),
                  'loop closes: last frame = first (%.3f deg, %.4f m)' % (gap_r, gap_p))
        if c.get('ped', spec.get('ped')):
            # The freemode bind skeleton has SKEL_ROOT turned 180 deg about Z; every game ped clip carries a SKEL_ROOT
            # rotation near identity (checked on 6 vanilla clips). A clip without it, or with the bind value,
            # plays with the ped facing backwards.
            rq = a['tracks'].get((0, 1))
            if rq is None:
                check(False, 'ped clip carries a SKEL_ROOT rotation track (game clips always do)')
            else:
                fwd = np.array([qmat(q / np.linalg.norm(q))[:, 1] for q in rq])
                flat = np.linalg.norm(fwd[:, :2], axis=1)
                backwards = int(((fwd[:, 1] < 0) & (flat > 0.2)).sum())
                check(backwards == 0, 'ped faces forward: SKEL_ROOT heading within 90 deg of +Y (%d backward frames)' % backwards)
        moving = sum(1 for arr in a['tracks'].values() if np.ptp(arr, axis=0).max() > 1e-4)
        if not c.get('pose', spec.get('pose')):
            check(moving > 0, 'something moves (%d of %d tracks)' % (moving, len(a['tracks'])))
    return res


def pool_workers(env='INF_PREVIEW_WORKERS', per_worker_gb=1.0, cap=None):
    """Worker processes for a render pool: env override, else cores - 4, capped by free commit memory (page file
    included) at per_worker_gb each (a preview worker measured 1.1 GB private), keeping 4 GB spare. 28 render workers ran out of memory while other chats held
    44 of 64 GB."""
    import os as _os
    if _os.environ.get(env):
        return max(1, int(_os.environ[env]))
    n = max(1, (_os.cpu_count() or 4) - 4)
    try:
        import ctypes

        class _MS(ctypes.Structure):
            _fields_ = [('dwLength', ctypes.c_ulong), ('dwMemoryLoad', ctypes.c_ulong), ('ullTotalPhys', ctypes.c_ulonglong),
                        ('ullAvailPhys', ctypes.c_ulonglong), ('ullTotalPageFile', ctypes.c_ulonglong),
                        ('ullAvailPageFile', ctypes.c_ulonglong), ('ullTotalVirtual', ctypes.c_ulonglong),
                        ('ullAvailVirtual', ctypes.c_ulonglong), ('ullAvailExtendedVirtual', ctypes.c_ulonglong)]
        m = _MS()
        m.dwLength = ctypes.sizeof(_MS)
        if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m)):
            free_gb = min(m.ullAvailPageFile, m.ullAvailPhys + m.ullAvailPageFile) / 2 ** 30
            n = min(n, max(1, int((free_gb - 4.0) / per_worker_gb)))
    except Exception:
        pass
    return min(n, cap) if cap else n
