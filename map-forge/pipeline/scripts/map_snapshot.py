"""Full live-map snapshot of YOUR FiveM server, read-only over ssh.

    python -I map_snapshot.py [out root, default $INF_SNAPSHOT_ROOT or ~/map-kit-data/map-snapshot] [--keep-tar]

Configure (environment variables):
    INF_SERVER_SSH    user@host of the game box, for example <SSH_USER>@<SERVER_HOST>   (required)
    INF_SERVER_KEY    ssh private key file (optional; default: your ssh agent / ~/.ssh/config)
    INF_SERVER_ROOT   folder on the box holding server.cfg and resources/, for example <YOUR_FIVEM_SERVER>   (required)
    INF_SERVER_FOLLOW "-L" (default) follows symlinked resource folders; "" does not
    INF_PROP_PACKS    comma list of live resources without a ymap whose models other ymaps place (their .ydr are pulled too)
    INF_EXPECT_FILES  comma list of file names that MUST be in the snapshot (guards against snapshotting the wrong server)

Steps (each timed in manifest.json):
1. ssh (read-only): list every fxmanifest and map file (ymap ybn ytyp ydr ydd yft, plus ytd listed only) under resources/, and the
   ensure/start/stop lines of server.cfg (commented lines do not count).
2. A resource is live when server.cfg ensures it by name or ensures a [category] folder above it and does not stop it.
   Live resources with a ymap or ybn, and live prop packs listed in INF_PROP_PACKS, give all their map files (never .ytd); every other
   live resource gives only its ytyp files (archetype names and sizes).
3. One `tar -cf - -T -` over ssh streams the files to <root>/<UTC date>/files (nothing is written on the box).
4. MapKit dumps them to world_live.csv (4 batches in parallel). Files CodeWalker cannot read are listed with the
   reason: escrow-encrypted .ydr ("Unknown block type"), .yft fragments and .ydd SLOD children (no reader in MapKit).
5. world_live.csv.cache.pkl (parsed arrays, mapkit.read_rows_fast) so World() loads it in seconds.
6. manifest.json (date, host, ytd_listed, live resources, live_ytd_resources, counts, unreadable files) and <root>/latest.json -> this snapshot.
"""
import concurrent.futures as cf
import glob
import json
import os
import re
import subprocess
import sys
import tarfile
import time
from collections import Counter, defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import mapkit  # noqa: E402

BOX_ROOT = os.environ.get('INF_SERVER_ROOT', '')
_csv = lambda v: tuple(x.strip() for x in os.environ.get(v, '').split(',') if x.strip())
MAP_EXT = ('ymap', 'ybn', 'ytyp', 'ydr', 'ydd', 'yft')
LIST_EXT = MAP_EXT + ('ytd',)   # listed in files.txt for gate txd inventory, never pulled or dumped
# a big asset pack can stream GBs of vehicles, clothes, weapons and emotes (no map model among them); their .ydr/.ydd/.yft are listed, never pulled
NONMAP_DIRS = ('vehicle', 'vehicle-meta', 'vehicle-rims', 'vehicle-sounds', 'cloth', 'weapons', 'weapon-looks', 'weapon-meta', 'gang', 'gangcue',
               'gangcue-static', 'gangfin', 'gangsound', 'emote-poses', 'emote-babe', 'emote-free', 'emote-dances', 'suit', 'fashion')
PRUNE = r'\( -path "*/_audit*" -o -iname "*backup*" -o -path "*/_qa*" -o -path "*/.git" -o -name "*.bak*" -o -path "*/_ytyp_source" \) -prune'
# live resources without a ymap whose models are placed by other resources' ymaps or by a decor script at runtime
PROP_PACKS = set(_csv('INF_PROP_PACKS'))


def ssh(host, key, cmd, stdin=None, binary=False):
    args = ['ssh'] + (['-i', key] if key else []) + ['-o', 'BatchMode=yes', '-o', 'ConnectTimeout=20'] + ([] if stdin else ['-n']) + [host, cmd]
    r = subprocess.run(args, input=stdin, capture_output=True, **({} if binary else {'text': True, 'encoding': 'utf-8', 'errors': 'replace'}))
    if r.returncode != 0:
        raise RuntimeError('ssh failed (%s): %s' % (cmd[:80], (r.stderr if not binary else r.stderr.decode('utf-8', 'replace'))[-400:]))
    return r.stdout


def live_resources(ensure_lines, file_lines):
    started, stopped = set(), set()
    for line in ensure_lines:
        m = re.match(r'\s*(ensure|start|stop)\s+(\S+)', line)
        if m:
            (stopped if m.group(1) == 'stop' else started).add(m.group(2))
    mans, files = [], {}
    for line in file_lines:
        if line.startswith('M '):
            mans.append(line[2:].rsplit('/', 1)[0])
        elif line.startswith('F '):
            _, sz, p = line.split(' ', 2)
            files[p] = int(sz)
    mans = sorted(set(mans), key=len, reverse=True)
    per, size, owner_of = defaultdict(Counter), Counter(), {}
    for p, s in files.items():
        o = next((m for m in mans if p.startswith(m + '/')), None)
        if o:
            owner_of[p] = o
            per[o][p.rsplit('.', 1)[1].lower()] += 1
            size[o] += s
    out = []
    for o in sorted(per):
        parts = o.strip('./').split('/')
        name = parts[-1]
        if name in stopped:
            ok, why = False, 'stopped'
        elif name in started:
            ok, why = True, 'ensure ' + name
        else:
            cat = next((c for c in parts[:-1] if c.startswith('[') and c in started), None)
            anc = next((c for c in parts[:-1] if c in started and c not in stopped), None)   # a resource inside a started resource (e.g. server_live/<sub-resource>)
            ok, why = (True, 'ensure ' + (cat or anc)) if (cat or anc) else (False, 'not started in server.cfg')
        out.append({'res': o, 'name': name, 'live': ok, 'why': why, 'counts': dict(per[o]), 'mb': round(size[o] / 1e6, 1)})
    return out, files, owner_of


def select_pull(res, owner_of):
    """Return sorted resource-relative paths to pull; .ytd files are listed only and never change pull selection."""
    byres = {r['res']: r for r in res}
    pull = []
    for p, o in owner_of.items():
        r = byres[o]
        if not r['live']:
            continue
        ext = p.rsplit('.', 1)[1].lower()
        if ext == 'ytd':
            continue
        if ext in ('ydr', 'ydd', 'yft') and any('/stream/%s/' % d in p for d in NONMAP_DIRS):
            continue
        if ext in ('ymap', 'ybn', 'ytyp') or r['counts'].get('ymap') or r['counts'].get('ybn') or r['name'] in PROP_PACKS:
            pull.append(p)
    pull.sort()
    return pull


def main(argv):
    root = next((a for a in argv if not a.startswith('--')), None) or (os.environ.get('INF_SNAPSHOT_ROOT') or os.path.expanduser('~/map-kit-data/map-snapshot'))
    root = root.replace(os.sep, '/')
    T, t0 = {}, time.time()
    host, key, follow, expect = os.environ.get('INF_SERVER_SSH', ''), os.environ.get('INF_SERVER_KEY', ''), os.environ.get('INF_SERVER_FOLLOW', '-L'), _csv('INF_EXPECT_FILES')
    if not host or not BOX_ROOT:
        raise SystemExit('set INF_SERVER_SSH (user@host) and INF_SERVER_ROOT (folder with server.cfg and resources/) first')
    key = os.path.expanduser(key).replace(os.sep, '/') if key else ''
    stamp = time.strftime('%Y-%m-%dT%H%MZ', time.gmtime())
    out = os.path.join(root, stamp).replace(os.sep, '/')
    os.makedirs(out, exist_ok=True)

    t = time.time()
    names = ' -o '.join(('-iname' if e == 'ytd' else '-name') + ' "*.%s"' % e for e in LIST_EXT)   # .YTD streams too; MAP_EXT pulls unchanged
    listing = ssh(host, key, 'cd %s/resources && find %s . %s -o -type f \\( -name fxmanifest.lua -o -name __resource.lua \\) -printf "M %%p\\n" '
                             '-o -type f \\( %s \\) -printf "F %%s %%p\\n"' % (BOX_ROOT, follow, PRUNE, names))
    ensure = ssh(host, key, 'grep -E "^[[:space:]]*(ensure|start|stop)[[:space:]]" %s/server.cfg' % BOX_ROOT)
    open(os.path.join(out, 'files.txt'), 'w', encoding='utf-8', newline='\n').write(listing)
    open(os.path.join(out, 'ensure.txt'), 'w', encoding='utf-8', newline='\n').write(ensure)
    T['list'] = time.time() - t

    res, files, owner_of = live_resources(ensure.splitlines(), listing.splitlines())
    pull = select_pull(res, owner_of)
    missing = [e for e in expect if not any(p.endswith('/' + e) for p in pull)]
    if missing:
        raise SystemExit('FAIL: expected file(s) %s are not in the snapshot (box_root %s): wrong server or wrong folders' % (missing, BOX_ROOT))
    t = time.time()
    tar_path = os.path.join(out, 'live_maps.tar')
    data = ssh(host, key, 'cd %s/resources && tar -cf - -T -' % BOX_ROOT, stdin=('\n'.join(pull) + '\n').encode('utf-8'), binary=True)
    open(tar_path, 'wb').write(data)
    fdir = os.path.join(out, 'files')
    with tarfile.open(tar_path) as tf:
        tf.extractall(fdir, filter='data')
    if '--keep-tar' not in argv:
        os.remove(tar_path)
    T['pull'] = time.time() - t

    t = time.time()
    exe = mapkit.ensure_exe()
    groups = defaultdict(list)
    for p in glob.glob(fdir + '/**/*', recursive=True):
        if os.path.isfile(p) and p.rsplit('.', 1)[-1].lower() in MAP_EXT:
            p = p.replace(os.sep, '/')
            rel = p[len(fdir):]
            groups[rel.split('/stream/')[0] if '/stream/' in rel else os.path.dirname(rel)].append(p)
    parts = os.path.join(out, 'parts')
    os.makedirs(parts, exist_ok=True)
    jobs = [(r, '%s/%03d_%02d.csv' % (parts, i, j // 120), fs[j:j + 120])
            for i, (r, fs) in enumerate(sorted(groups.items())) for j in range(0, len(fs), 120)]

    def run(job):
        r = subprocess.run([exe, mapkit.CW_DIR, 'dump', job[1]] + job[2], capture_output=True, text=True)
        return job[0], [ln for ln in r.stdout.splitlines() if ln.startswith('FAIL')]

    unreadable = defaultdict(list)
    with cf.ThreadPoolExecutor(4) as ex:
        for r, fails in ex.map(run, jobs):
            for ln in fails:
                fn, _, why = ln[5:].partition(' ')
                kind = ('escrow-encrypted or unknown format' if 'Unknown block type' in why else
                        'no reader in MapKit (.yft)' if fn.endswith('.yft') else
                        'no reader in MapKit (.ydd, SLOD children)' if fn.endswith('.ydd') else why[:80])
                unreadable[kind].append(r.rsplit('/', 1)[-1] + '/' + fn)
    world = os.path.join(out, 'world_live.csv')
    rows = Counter()
    with open(world, 'w', encoding='utf-8', newline='\n') as w:
        for _, csv, _ in jobs:
            if os.path.exists(csv):
                for line in open(csv, encoding='utf-8'):
                    rows[line[:1]] += 1
                    w.write(line)
    for _, csv, _ in jobs:
        if os.path.exists(csv):
            os.remove(csv)
    os.rmdir(parts)
    T['dump'] = time.time() - t
    t = time.time()
    mapkit.read_rows_fast([world])  # writes world_live.csv.cache.pkl so every job loads the snapshot in seconds
    T['cache'] = time.time() - t
    T['total'] = time.time() - t0

    live = [r for r in res if r['live'] and (r['counts'].get('ymap') or r['counts'].get('ybn') or r['counts'].get('ytyp'))]
    live_ytd = sorted(r['res'] for r in res if r['live'] and r['counts'].get('ytd'))
    man = {'taken_utc': stamp, 'host': host.split('@')[-1], 'box_root': BOX_ROOT, 'world_csv': world.replace(os.sep, '/'),
           'ytd_listed': True,
           'live_resources': [{k: r[k] for k in ('name', 'res', 'why', 'counts', 'mb')} for r in live],
           'live_ytd_resources': live_ytd,
           'not_live_map_resources': sorted(r['name'] for r in res if not r['live'] and (r['counts'].get('ymap') or r['counts'].get('ybn'))),
           'files_pulled': len(pull), 'mb_pulled': round(sum(files[p] for p in pull) / 1e6, 1), 'rows': dict(rows),
           'unreadable': {k: {'count': len(v), 'examples': v[:12]} for k, v in unreadable.items()},
           'seconds': {k: round(v, 1) for k, v in T.items()}}
    json.dump(man, open(os.path.join(out, 'manifest.json'), 'w', encoding='utf-8'), indent=1, ensure_ascii=False)
    json.dump({'snapshot': out, 'world_csv': man['world_csv'], 'taken_utc': stamp}, open(os.path.join(root, 'latest.json'), 'w'), indent=1)
    print('snapshot %s: %d live map resources, %d files (%.1f MB), %d triangle rows, unreadable %s, %.0f s -> %s' % (
        stamp, len(live), len(pull), man['mb_pulled'], rows['T'], {k: len(v) for k, v in unreadable.items()}, T['total'], man['world_csv']))
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
