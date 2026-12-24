"""Read-back check of a snapshot (map B found a ymap rebuilt from XML that read back 511 -> 128 entities): for every ymap in the snapshot's
files/ (default: those under myserver_live, our own packs), count the CEntityDef items in CodeWalker's bin2xml and compare with the E rows of
world_live.csv for the same ymap name. Lists the files that differ; exit 1 when any does.
    python -I snapshot_readback.py [snapshot dir, default: latest.json] [--all] [--only <substring>]"""
import csv, glob, json, os, re, subprocess, sys, tempfile
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import mapkit  # noqa: E402
argv = sys.argv[1:]
snap = next((a for a in argv if not a.startswith('--')), None) or json.load(open((os.environ.get('EZ_SNAPSHOT_ROOT') or os.path.expanduser('~/map-kit-data/map-snapshot')).replace(os.sep, '/').rstrip('/') + '/latest.json'))['snapshot']
only = argv[argv.index('--only') + 1] if '--only' in argv else ('' if '--all' in argv else 'myserver_live')
if snap in (only,):
    snap = json.load(open((os.environ.get('EZ_SNAPSHOT_ROOT') or os.path.expanduser('~/map-kit-data/map-snapshot')).replace(os.sep, '/').rstrip('/') + '/latest.json'))['snapshot']
files = sorted(p.replace(os.sep, '/') for p in glob.glob(snap + '/files/**/*.ymap', recursive=True) if only in p.replace(os.sep, '/'))
rows = {}
with open(snap + '/world_live.csv', encoding='utf-8', errors='replace', newline='') as f:
    for r in csv.reader(f):
        if r and r[0] == 'E':
            rows[r[1]] = rows.get(r[1], 0) + 1
tmp = tempfile.mkdtemp(prefix='readback_'); bad = []; seen = {}
for p in files:
    name = os.path.basename(p)[:-5]; xml = os.path.join(tmp, name + '.xml')
    mapkit.bin2xml(p, xml)
    n = len(re.findall(r'<Item type="CEntityDef"', open(xml, encoding='utf-8', errors='replace').read())) if os.path.exists(xml) else -1
    seen[name] = seen.get(name, 0) + n
for name, n in sorted(seen.items()):
    if rows.get(name, 0) != n:
        bad.append((name, n, rows.get(name, 0)))
print('%d ymaps under "%s": %d differ (name, bin2xml CEntityDef, MapKit E rows)' % (len(seen), only or 'all', len(bad)))
for b in bad:
    print('  DIFF %s xml=%d dump=%d' % b)
sys.exit(1 if bad else 0)
