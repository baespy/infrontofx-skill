"""Check the animations a FiveM resource asks for, without launching the game.

    python -I anim_lint.py <file.lua|folder> ... [--ycd-dir <stream folder>] [--game] [--cache <dir>] [--json out.json]

Finds string-literal uses in Lua: TaskPlayAnim / TaskPlayAnimAdvanced / IsEntityPlayingAnim (dict, clip),
PlayEntityAnim (clip, dict), RequestAnimDict / HasAnimDictLoaded (dict), config tables {dict = '..', name|anim|clip = '..',
flag = n} and pairs {'dict@..', 'clip'}. Each dict/clip is checked against the game's list (animDictsCompact.json,
about 20,000 dictionaries) and the custom .ycd files under --ycd-dir. Flags are decoded (eAnimationFlags).
--game also extracts every vanilla dictionary used from the installed GTA V (GtaAssets.exe, read-only, C:) and prints
each clip's real length, key rate and whether its loop closes, so replay timers and loop flags can be compared with it.
Exit 1 when a dict or clip does not exist.
"""
import json
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import animkit as k  # noqa: E402

# animDictsCompact.json: the public list of the game's animation dictionaries and clip names (bring your own copy)
DICTS = os.environ.get('INF_ANIM_DICTS', '')
GTA_ASSETS = os.path.join(os.environ.get('INF_CW_DIR', ''), 'GtaAssets.exe')
FLAGS = [(1, 'loop'), (2, 'hold last frame'), (4, 'reposition when finished'), (8, 'not interruptable'), (16, 'upper body'),
         (32, 'secondary (player keeps control)'), (64, 'reorient when finished'), (128, 'abort on ped movement'),
         (256, 'additive'), (512, 'turn off collision'), (1024, 'override physics'), (2048, 'ignore gravity')]
S = r"""['"]([^'"\n]+)['"]"""
CALLS = [
    (re.compile(r'TaskPlayAnim(?:Advanced)?\s*\(\s*[^,]+,\s*' + S + r'\s*,\s*' + S + r'(?P<rest>[^)\n]*)'), 'dict', 'clip'),
    (re.compile(r'IsEntityPlayingAnim\s*\(\s*[^,]+,\s*' + S + r'\s*,\s*' + S), 'dict', 'clip'),
    (re.compile(r'PlayEntityAnim\s*\(\s*[^,]+,\s*' + S + r'\s*,\s*' + S), 'clip', 'dict'),
    (re.compile(r'(?:RequestAnimDict|HasAnimDictLoaded|DoesAnimDictExist)\s*\(\s*' + S), 'dict', None),
]
TABLE = re.compile(r'\{[^{}]*?\bdict\s*=\s*' + S + r'[^{}]*?\}', re.S)
PAIR = re.compile(r'\{\s*' + S + r'\s*,\s*' + S + r'\s*\}')


def flag_text(v):
    names = [n for b, n in FLAGS if v & b]
    extra = v & ~sum(b for b, _ in FLAGS)
    return ', '.join(names + (['bits 0x%X' % extra] if extra else [])) or 'none (plays once, then stops)'


def scan(path):
    text = open(path, encoding='utf-8', errors='replace').read()
    out = []

    def line_of(pos):
        return text.count('\n', 0, pos) + 1
    for rx, first, second in CALLS:
        for m in rx.finditer(text):
            d = m.group(1) if first == 'dict' else m.group(2)
            c = (m.group(2) if first == 'dict' else m.group(1)) if second else None
            flag = None
            if 'rest' in rx.groupindex and m.group('rest'):
                nums = re.findall(r'-?\d+(?:\.\d+)?', m.group('rest'))
                if len(nums) >= 4 and '.' not in nums[3]:
                    flag = int(nums[3])
            out.append({'file': path, 'line': line_of(m.start()), 'dict': d, 'clip': c, 'flag': flag, 'how': rx.pattern.split('\\')[0].split('(')[0]})
    for m in TABLE.finditer(text):
        body = m.group(0)
        d = m.group(1)
        if re.search(r'\bscale\s*=', body) and '@' not in d and not re.search(r'\bflag\s*=', body):
            continue    # a particle effect table {dict = 'core', name = 'ent_..', scale = ..}, not an animation
        c = re.search(r'\b(?:name|anim|clip)\s*=\s*' + S, body)
        f = re.search(r'\bflag\s*=\s*(\d+)', body)
        out.append({'file': path, 'line': line_of(m.start()), 'dict': d, 'clip': c.group(1) if c else None,
                    'flag': int(f.group(1)) if f else None, 'how': 'table'})
    for m in PAIR.finditer(text):
        if '@' in m.group(1) or m.group(1) in ('dead', 'missfam5_yoga', 'mp_suicide'):
            out.append({'file': path, 'line': line_of(m.start()), 'dict': m.group(1), 'clip': m.group(2), 'flag': None, 'how': 'pair'})
    seen, uniq = set(), []
    for r in out:
        key = (r['file'], r['line'], r['dict'], r['clip'])
        if key not in seen and not ('{' in r['dict'] or '%' in r['dict'] or '..' in r['dict']):
            seen.add(key)
            uniq.append(r)
    return uniq


def custom_dicts(folder):
    """dict name -> clip names (or None when the .ycd could not be read) for .ycd files under folder."""
    res = {}
    if not folder:
        return res
    for root, _, files in os.walk(folder):
        for f in files:
            if f.lower().endswith('.ycd'):
                res[f[:-4].lower()] = None
                x = os.path.join(root, f + '.xml')
                if os.path.exists(x):
                    res[f[:-4].lower()] = {c['hash'].lower() for c in k.read_ycd_xml(x)['clips']}
    return res


def game_info(dicts, cache):
    os.makedirs(cache, exist_ok=True)
    need = [d for d in dicts if not os.path.exists(os.path.join(cache, d + '.ycd.xml'))]
    if need:
        rx = '|'.join(r'(^|\\)' + re.escape(d) + r'\.ycd$' for d in need)
        p = subprocess.run([GTA_ASSETS, 'extract', rx, cache], capture_output=True, text=True, timeout=1200)
        if p.returncode != 0:
            print('GAME extract failed:', (p.stdout + p.stderr)[-400:])
    info = {}
    for d in dicts:
        x = os.path.join(cache, d + '.ycd.xml')
        if not os.path.exists(x):
            continue
        y = k.read_ycd_xml(x)
        for c in y['clips']:
            v = k.clip_view(y, c)
            if v is None:
                continue
            g = k.gate_clip(y, {'clips': [{'name': c['hash'], 'loop': True, 'pose': True}], 'fps': v['fps'] or 30,
                                'allow_tracks': list(range(200))})
            closes = all(ok for ok, lab in g if lab.startswith('loop closes'))
            info[(d, c['hash'].lower())] = {'seconds': round(v['duration'], 3), 'frames': v['frames'], 'fps': round(v['fps'], 2), 'loop_closes': closes}
    return info


def main():
    a = sys.argv[1:]
    if not a or set(a) & {'-h', '--help'}:
        raise SystemExit(__doc__)
    paths = [x for x in a if not x.startswith('--') and (a.index(x) == 0 or not a[a.index(x) - 1] in ('--ycd-dir', '--cache', '--json'))]
    ycd_dir = a[a.index('--ycd-dir') + 1] if '--ycd-dir' in a else None
    cache = a[a.index('--cache') + 1] if '--cache' in a else os.path.join(os.environ.get('TEMP', '.'), 'anim-lint-cache')
    files = []
    for p in paths:
        if os.path.isdir(p):
            for root, _, fs in os.walk(p):
                files += [os.path.join(root, f) for f in fs if f.endswith('.lua')]
        else:
            files.append(p)
    if not os.path.isfile(DICTS):
        raise SystemExit('set INF_ANIM_DICTS to your copy of animDictsCompact.json (the game\'s dictionary and clip names)')
    vanilla = {e['DictionaryName'].lower(): {x.lower() for x in e['Animations']} for e in json.load(open(DICTS, encoding='utf-8'))}
    custom = custom_dicts(ycd_dir)
    rows = [r for f in files for r in scan(f)]
    used = sorted({r['dict'].lower() for r in rows if r['dict'].lower() in vanilla})
    info = game_info(used, cache) if '--game' in a else {}
    bad = 0
    for r in rows:
        d, c = r['dict'].lower(), (r['clip'] or '').lower()
        if d in custom:
            st = 'ok (custom .ycd)' if not c or custom[d] is None or c in custom[d] or ('hash_%08x' % k.joaat(c)) in custom[d] else 'UNKNOWN CLIP in custom dict'
        elif d in vanilla:
            st = 'ok' if not c or c in vanilla[d] else 'UNKNOWN CLIP (dict has %s)' % ', '.join(sorted(vanilla[d])[:6])
        else:
            st = 'UNKNOWN DICT'
        if st.startswith('UNKNOWN'):
            bad += 1
        r['status'] = st
        extra = ''
        if (d, c) in info:
            i = info[(d, c)]
            r['game'] = i
            extra = '  | %.3f s, %d keys at %.0f/s, loop %s' % (i['seconds'], i['frames'], i['fps'], 'closes' if i['loop_closes'] else 'does NOT close')
        fl = '' if r['flag'] is None else '  flag %d = %s' % (r['flag'], flag_text(r['flag']))
        print('%s:%d  %s / %s  [%s]  %s%s%s' % (os.path.relpath(r['file']), r['line'], r['dict'], r['clip'] or '-', r['how'], st, fl, extra))
    print('LINT %d references, %d unknown' % (len(rows), bad))
    if '--json' in a:
        json.dump(rows, open(a[a.index('--json') + 1], 'w'), indent=1, default=str)
    sys.exit(1 if bad else 0)


if __name__ == '__main__':
    main()
