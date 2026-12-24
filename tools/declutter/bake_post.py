"""python bake_post.py <bake dir> <box copy root (…/work/box)> <started.tsv>
After DeclBake: writes <bake>/MANIFEST (sha256, size, path, and for in-place edits the sha256 of the box file it
replaces), lays out <bake>/_work/boxlike/resources = box copy + edited files + map_declutter for
ez streamcheck, and prints the counts bake.md quotes."""
import collections, csv, hashlib, os, shutil, sys

bake, box, started_tsv = sys.argv[1:4]
rep = os.path.join(bake, '_report')
sha = lambda p: hashlib.sha256(open(p, 'rb').read()).hexdigest()
files = list(csv.DictReader(open(os.path.join(rep, 'files.tsv'), encoding='utf-8'), delimiter='\t'))
assert all(f['check'] == 'ok' for f in files), 'a file failed its check'

rows = []
for f in files:
    out = os.path.join(bake, f['path'])
    assert os.path.isfile(out), out
    src = ''
    if f['kind'] != 'vanilla':
        boxrel = f['source'].replace('\\', '/').split('work/box/', 1)[1]
        src = sha(os.path.join(box, boxrel))
    else:
        boxrel = 'resources/[local]/' + f['path']
    rows.append((sha(out), os.path.getsize(out), f['path'], boxrel, src))
extra = [os.path.join('map_declutter', 'fxmanifest.lua')]
with open(os.path.join(bake, extra[0]), 'w', encoding='utf-8', newline='\n') as fm:
    fm.write('fx_version \'cerulean\'\ngame \'gta5\'\n\nthis_is_a_map \'yes\'\n')
for e in extra:
    p = os.path.join(bake, e)
    rows.append((sha(p), os.path.getsize(p), e.replace('\\', '/'), 'resources/[local]/' + e.replace('\\', '/'), ''))
on_disk = {os.path.relpath(os.path.join(r, n), bake).replace('\\', '/') for r, _, ns in os.walk(bake) for n in ns if os.path.relpath(r, bake).replace(os.sep, '/').split('/')[0] in {x[2].split('/')[0] for x in rows}}
listed = {r[2] for r in rows}
assert on_disk - {'MANIFEST', 'bake.md'} == listed, ('unlisted', on_disk - listed, 'missing', listed - on_disk)
with open(os.path.join(bake, 'MANIFEST'), 'w', encoding='utf-8', newline='\n') as m:
    m.write('# sha256\tbytes\tbake path\tbox path\tsha256 of the box file it replaces (in-place edits only)\n')
    for r in sorted(rows, key=lambda r: r[2]):
        m.write('\t'.join(map(str, r)) + '\n')

# box-like tree for streamcheck
bl = os.path.join(bake, '_work', 'boxlike')
if os.path.exists(bl):
    shutil.rmtree(bl)
shutil.copytree(os.path.join(box, 'resources'), os.path.join(bl, 'resources'))
for r in rows:
    dst = os.path.join(bl, r[3])
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    shutil.copyfile(os.path.join(bake, r[2]), dst)
names = [l.split('\t')[0] for l in open(started_tsv).read().splitlines()[1:]] + ['map_declutter']
open(os.path.join(bake, '_work', 'boxlike', 'started.txt'), 'w').write('\n'.join(names) + '\n')

by_res = collections.defaultdict(lambda: [0, 0])
for r in rows:
    by_res[r[2].split('/')[0]][0] += 1; by_res[r[2].split('/')[0]][1] += r[1]
print('files per resource:', {k: (v[0], round(v[1] / 1048576, 2)) for k, v in sorted(by_res.items())})
print('total', len(rows), 'files', round(sum(r[1] for r in rows) / 1048576, 2), 'MiB')
rem = [r for r in csv.DictReader(open(os.path.join(rep, 'removed.tsv'), encoding='utf-8'), delimiter='\t') if r['copy'] == 'live']
print('removed by group:', dict(collections.Counter(r['group'] or 'lod_parent' for r in rem).most_common()))
print('removed by why:', dict(collections.Counter(r['why'] for r in rem)))
print('removed extras by group:', dict(collections.Counter(r['group'] for r in rem if r['why'] == 'extra_trapped_tail').most_common()))
lt = list(csv.DictReader(open(os.path.join(rep, 'lights_removed.tsv'), encoding='utf-8'), delimiter='\t'))
print('lights removed by owner group:', dict(collections.Counter(r['owner_group'] for r in lt).most_common()), 'street-flagged', sum(r['street'] == '1' for r in lt))
print('light ymaps:', collections.Counter((r['res'] or 'vanilla') for r in {r['dist_ymap'] + r['res']: r for r in lt}.values()))
ents = [f for f in files if f['reason'] != 'lights' and f['reason'] != 'lod_mesh_cut']
print('entity ymaps touched: vanilla', sum(f['kind'] == 'vanilla' for f in ents), 'overrides', sum(f['kind'] != 'vanilla' for f in ents),
      '| light ymaps: vanilla', sum(f['kind'] == 'vanilla' and f['reason'] == 'lights' for f in files), 'overrides', sum(f['kind'] != 'vanilla' and f['reason'] == 'lights' for f in files),
      '| ydd', sum(f['reason'] == 'lod_mesh_cut' for f in files))
print('ents before/after (touched entity files):', sum(int(f['ents_before'] or 0) for f in ents), sum(int(f['ents_after'] or 0) for f in ents),
      'numChildren fixed', sum(int(f['numChildren_fixed'] or 0) for f in ents), 'parentIndex remapped', sum(int(f['parentIndex_remapped'] or 0) for f in ents))
box_before = sum(int(f['bytes_before']) for f in files if f['kind'] != 'vanilla')
box_after = sum(int(f['bytes_after']) for f in files if f['kind'] != 'vanilla')
print('in-place edits bytes', box_before, '->', box_after)
