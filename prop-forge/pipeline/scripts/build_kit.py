"""Build a whole procedural kit (modular structure pieces and hero props) and check it as a set (ref).

    python -I build_kit.py kit.json [--only a,b] [--jobs 3] [--no-build]

kit.json (ref: "txd": "ez_wp_shared" builds one shared .ytd for the kit, see kit_txd.py; "ao": true bakes corner AO):
  {"prefix": "ez_wp_", "out": "<WORK_DIR>/<issue>-kit/kit", "script": "<path>/builder.py",
   "defaults": {"texture_max": 512, "collision": "kit", "pbr": {"normal": "file"}, "lod_dist": 100, ...},
   "pieces": {"wall_4m": {"category": "wall", "max_tris": 3500, "kit": {"size": [4, 0.76], "connect": ["+x", "-x"],
                          "profile": "wall"}}, "fountain": {"category": "fountain", "lod_dist": 90}, ...}}

Each piece becomes <out>/<piece>/spec.json (source = procedural, piece = its key) and goes through build_prop.py (the
whole prop gate), several at once. Then kit_gate.py checks the set and writes <out>/kit_gate.json and
<out>/kit_sheet.jpg (one day render per piece with its numbers). Exit 0 only when every piece and the kit gate passed.
"""
import json
import os
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))


def main():
    a = sys.argv[1:]
    if not a:
        raise SystemExit(__doc__)
    kit = json.load(open(a[0], encoding='utf-8'))
    only = set(a[a.index('--only') + 1].split(',')) if '--only' in a else None
    jobs = int(a[a.index('--jobs') + 1]) if '--jobs' in a else 3
    out = kit['out']
    os.makedirs(out, exist_ok=True)
    specs = {}
    for key, over in kit['pieces'].items():
        spec = dict(kit.get('defaults', {}))
        spec.update({k: v for k, v in over.items()})
        spec['name'] = kit['prefix'] + key
        if kit.get('txd'):   # ref: one shared .ytd for the kit (kit_txd.py), no texture embedded per piece
            spec['txd'] = kit['txd']
        spec['out'] = '%s/%s' % (out, key)
        spec['source'] = {'type': 'procedural', 'script': kit['script'], 'piece': key, 'args': over.get('args', {})}
        os.makedirs(spec['out'], exist_ok=True)
        p = os.path.join(spec['out'], 'spec.json')
        json.dump(spec, open(p, 'w', encoding='utf-8'), indent=1)
        specs[key] = p
    todo = [k for k in specs if not only or k in only]
    results = {}
    if '--no-build' not in a:
        def run(k):
            t0 = time.time()
            r = subprocess.run([sys.executable, '-I', os.path.join(HERE, 'build_prop.py'), specs[k]], capture_output=True, text=True,
                               encoding='utf-8', errors='replace')
            return k, r.returncode, round(time.time() - t0, 1), (r.stdout or '')[-600:]
        t0 = time.time()
        with ThreadPoolExecutor(jobs) as ex:
            for k, rc, dt, tail in ex.map(run, todo):
                results[k] = {'exit': rc, 'seconds': dt}
                print('[%s] %s in %.1fs' % (k, 'PASS' if rc == 0 else 'FAIL', dt))
                if rc:
                    print('   ', tail.replace('\n', '\n    ')[-500:])
        print('KIT BUILD %d pieces in %.1fs wall time' % (len(todo), time.time() - t0))
        json.dump(results, open(os.path.join(out, 'kit_build.json'), 'w'), indent=1)
    if kit.get('txd'):
        rt = subprocess.run([sys.executable, '-I', os.path.join(HERE, 'kit_txd.py'), a[0]], capture_output=True, text=True, encoding='utf-8', errors='replace')
        print((rt.stdout or '').strip()[-600:])
    r = subprocess.run([sys.executable, '-I', os.path.join(HERE, 'kit_gate.py'), a[0]])
    sys.exit(0 if r.returncode == 0 and all(v['exit'] == 0 for v in results.values()) else 1)


if __name__ == '__main__':
    main()
