"""One command from a mesh source (or a concept turnaround) to a checked FiveM prop and a grade sheet (ref).

    python -I build_prop.py <spec.json> [--sheet <turnaround.png>] [--from prep|textures|export|verify|gate]

Steps (each timed in <out>/report.json): [turnaround] -> [relief] -> prep -> textures -> export (lint first) -> verify -> [mockup on an in-game shot] -> gate.
--sheet runs turnaround.py on a concept sheet into <out>/../ta (or spec.source.dir) first; extra turnaround options go in
spec.turnaround_args (list of strings, e.g. ["--glow", "80,105,60,235"]).
Exit 0 only when the gate passed; then <out>/sheet.jpg is the one image to show for grading, with gate.json beside it.
Blender: env BLENDER or the default install path. Nothing here installs anything on a server.
"""
import json
import os
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
BLENDER = os.environ.get('BLENDER', 'C:/Program Files/Blender Foundation/Blender 5.1/blender.exe')
STEPS = ['turnaround', 'relief', 'prep', 'textures', 'export', 'verify', 'mockup', 'gate']


def main():
    a = sys.argv[1:]
    if not a:
        raise SystemExit(__doc__)
    spec_path = os.path.abspath(a[0])
    spec = json.load(open(spec_path, encoding='utf-8'))
    out = spec['out']
    os.makedirs(out, exist_ok=True)
    sheet = a[a.index('--sheet') + 1] if '--sheet' in a else None
    relief = bool(spec['source'].get('relief'))
    start = a[a.index('--from') + 1] if '--from' in a else ('turnaround' if sheet else ('relief' if relief else 'prep'))
    py = [sys.executable, '-I']
    bl = [BLENDER, '-b', '--factory-startup', '--python-exit-code', '1', '-P']
    cmds = {
        'turnaround': py + [os.path.join(HERE, 'turnaround.py'), sheet or '', spec['source'].get('dir', '')] + list(spec.get('turnaround_args', [])),
        'relief': py + [os.path.join(HERE, 'relief.py'), spec_path],
        'prep': bl + [os.path.join(HERE, 'propkit.py'), '--', 'prep', spec_path],
        'textures': py + [os.path.join(HERE, 'textures.py'), os.path.join(out, 'prep.json')],
        'export': bl + [os.path.join(HERE, 'propkit.py'), '--', 'export', spec_path],
        'verify': bl + [os.path.join(HERE, 'prop_verify.py'), '--', spec_path],
        'mockup': bl + [os.path.join(HERE, 'preview_ingame.py'), '--', spec_path],
        'gate': py + [os.path.join(HERE, 'prop_gate.py'), spec_path],
    }
    report = {'spec': spec_path, 'name': spec['name'], 'steps': [], 'started': time.strftime('%Y-%m-%dT%H:%M:%S')}
    log = open(os.path.join(out, 'build.log'), 'w', encoding='utf-8')
    ok = True
    for step in STEPS[STEPS.index(start):]:
        if (step == 'turnaround' and not sheet) or (step == 'relief' and not relief) or (step == 'mockup' and not spec.get('ingame')):
            continue
        if step == 'turnaround':   # a new atlas: relief.py must not paint over the stale copy
            stale = os.path.join(spec['source'].get('dir', ''), 'atlas_orig.png')
            if os.path.exists(stale):
                os.remove(stale)
        t0 = time.time()
        p = subprocess.run(cmds[step], capture_output=True, text=True, encoding='utf-8', errors='replace')
        dt = round(time.time() - t0, 1)
        text = (p.stdout or '') + (p.stderr or '')
        log.write('===== %s (exit %d, %.1fs)\n%s\n' % (step, p.returncode, dt, text))
        keep = [ln for ln in text.splitlines() if ln.startswith(('VIEW', 'TURNAROUND', 'RELIEF', 'LODS', 'INGAME', 'NORMAL', 'COLLISION', 'PREP', 'DDS', 'LINT', 'WROTE', 'GATE', 'RENDERED', 'Traceback'))
                or 'Error' in ln or 'lint failed' in ln]
        report['steps'].append({'step': step, 'exit': p.returncode, 'seconds': dt})
        print('[%s] exit %d in %.1fs' % (step, p.returncode, dt))
        for ln in keep[-25:]:
            print('   ', ln[:220])
        if p.returncode != 0:
            ok = False
            print('STOPPED at %s; full output in %s' % (step, os.path.join(out, 'build.log')))
            break
    report['seconds_total'] = round(sum(s['seconds'] for s in report['steps']), 1)
    report['passed'] = ok
    json.dump(report, open(os.path.join(out, 'report.json'), 'w'), indent=1)
    print('BUILD', 'PASS' if ok else 'FAIL', 'in %.1fs' % report['seconds_total'], '->', os.path.join(out, 'sheet.jpg') if ok else '')
    sys.exit(0 if ok else 1)


if __name__ == '__main__':
    main()
