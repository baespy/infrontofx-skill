"""Checks that the map readers understand your own files, before a gate relies on them.

    python -I readers_selftest.py <stream folder> [work dir] [--max 400]

Reads every .ydr .yft .ydd .ybn .ymap .ytyp below the folder in one pass and reports:
  models      each .ydr and .yft gives triangles
  names       each model has an archetype in the .ytyp files that were read (a warning: it may live in another resource)
  bounds      visible triangles stay inside the archetype box (5 cm), or the bones or the scale were read wrongly
  world       the files load as a world, and entities whose model is in the folder are placed as meshes, not as boxes
Exit 1 when a model gives no triangles, leaves its box, or the world does not load.
"""
import glob
import os
import sys
import tempfile

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import mapkit  # noqa: E402

KINDS = ('.ydr', '.yft', '.ydd', '.ybn', '.ymap', '.ytyp')
MARGIN = 0.05


def spans(rows):
    """model name -> [count, lowest corner, highest corner] of its visible triangles"""
    out = {}
    for row in rows.get('T', []):
        if not row[1].startswith('ydr:'):
            continue
        points = np.array([float(v) for v in row[2:11]]).reshape(-1, 3)
        item = out.setdefault(row[1][4:].split('@')[0], [0, points.min(0), points.max(0)])
        item[0] += 1
        item[1] = np.minimum(item[1], points.min(0))
        item[2] = np.maximum(item[2], points.max(0))
    return out


def main(argv):
    limit = int(argv[argv.index('--max') + 1]) if '--max' in argv else 400
    places = [a for i, a in enumerate(argv) if not a.startswith('--') and (i == 0 or argv[i - 1] != '--max')]
    if not places or not os.path.isdir(places[0]):
        print(__doc__)
        return 2
    work = places[1] if len(places) > 1 else tempfile.mkdtemp(prefix='readers_')
    os.makedirs(work, exist_ok=True)
    root = places[0].replace('\\', '/')
    found = sorted(f.replace('\\', '/') for f in glob.glob(glob.escape(root) + '/**/*', recursive=True) if f.lower().endswith(KINDS))
    files = [f for f in found if '_hi.yft' not in f.lower() and '+hi' not in f.lower()][:limit]
    if not files:
        print('no map files below ' + root)
        return 2
    csv = os.path.join(work, 'readers.csv')
    mapkit.dump(files, csv)
    rows = mapkit.read_rows([csv])
    boxes = mapkit.archetypes_from_rows(rows, 'readers')
    seen = spans(rows)
    bad, warn = [], []
    for path in files:
        name, kind = os.path.splitext(os.path.basename(path).lower())
        if kind in ('.ydr', '.yft') and name not in seen:
            bad.append('%s gives no triangles' % os.path.basename(path))
    for name, (count, low, high) in sorted(seen.items()):
        box = boxes.get(mapkit.joaat(name))
        if box is None:
            warn.append('%s has no archetype here' % name)
            continue
        off = float(max(np.max(np.array(box['bbmin']) - low), np.max(high - np.array(box['bbmax'])), 0.0))
        if off > MARGIN:
            bad.append('%s leaves its archetype box by %.3f m (%d triangles)' % (name, off, count))
    placed = 0
    try:
        placed = sum(mapkit.World([csv]).placed.values())
    except Exception as error:  # noqa: BLE001 - one line for the person who runs it
        bad.append('the world does not load: %s: %s' % (type(error).__name__, error))
    for line in warn[:20]:
        print('WARN %s' % line)
    for line in bad[:40]:
        print('FAIL %s' % line)
    print('%s readers_selftest: %d files, %d models, %d archetypes, %d placed, %d warnings, %d faults' % (
        'FAIL' if bad else 'ok  ', len(files), len(seen), len(boxes), placed, len(warn), len(bad)))
    return 1 if bad else 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
