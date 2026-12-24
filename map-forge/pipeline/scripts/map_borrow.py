"""Which other systems use a map resource's assets (ref).

    python -I map_borrow.py <resources_root> <target resource dir or name> [--json out.json]

For every streamed file of the target (ydr/ytd/ybn/ymap/ytyp/yft/ydd/...), finds:
  - references by base name in code/config of OTHER resources (lua/js/json/html/cfg/xml/meta/txt; skips _audit,
    backups, _qa, node_modules): switching the target off breaks them (ref: a zone tape texture lived in a casino map);
  - same-named stream files in other resources: one copy overrides the other, so removing or renaming changes what
    players get.
Read-only. Exit 0 when nothing borrows, 3 when something does (a finding, not an error).
"""
import json
import os
import re
import sys

STREAM_EXT = {'.ydr', '.ytd', '.ybn', '.ymap', '.ytyp', '.yft', '.ydd', '.ycd', '.ynv', '.ymf', '.ypt', '.awc'}
TEXT_EXT = {'.lua', '.js', '.ts', '.json', '.html', '.htm', '.cfg', '.xml', '.meta', '.txt', '.css', '.mjs', '.cjs'}
SKIP_DIRS = {'_audit', 'backups', 'backup', '_qa', 'node_modules', '.git', '_backup'}


def walk(root):
    for d, dirs, files in os.walk(root):
        dirs[:] = [x for x in dirs if x.lower() not in SKIP_DIRS and not x.lower().startswith('.bak')]
        for f in files:
            yield os.path.join(d, f)


def resolve_target(root, target):
    if os.path.isdir(target):
        return os.path.abspath(target)
    for d, dirs, _ in os.walk(root):
        for x in dirs:
            if x == target:
                return os.path.join(d, x)
    raise SystemExit('target resource not found: ' + target)


def borrowed(root, target):
    return _fast_borrowed(root, target) or _py_borrowed(root, target)


def _fast_borrowed(root, target):
    """studio-fast.exe map-borrow (optional accelerator, not included): this function in Rust, same dict
    STUDIO_FAST=off forces Python; STUDIO_FAST=<path> picks another exe;
    any failure (exit 4 = a case the exe cannot match byte for byte): None, and the Python below answers."""
    env = os.environ.get('STUDIO_FAST', '')
    exe = env or os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', '..', 'bin', 'studio-fast.exe')
    if env == 'off' or not os.path.exists(exe):
        return None
    import subprocess
    import tempfile
    fd, out = tempfile.mkstemp(prefix='mapborrow-', suffix='.json')
    os.close(fd)
    try:
        r = subprocess.run([exe, 'map-borrow', root, target, '--json', out], capture_output=True)
        if r.returncode not in (0, 3):
            if r.returncode != 1:  # 1 = target not found: the Python path raises the same message
                sys.stderr.write('studio-fast failed (%s), using Python: %s\n' % (r.returncode, r.stderr[:300].decode('utf-8', 'replace').strip()))
            return None
        with open(out, encoding='utf-8') as f:
            return json.load(f)
    except Exception as e:  # noqa: BLE001 - locked/missing exe or bad output: the Python scan still gives the right answer
        sys.stderr.write('studio-fast failed (%s), using Python\n' % e)
        return None
    finally:
        os.remove(out)


def _py_borrowed(root, target):
    root = os.path.abspath(root)  # ref: a '/' or relative root made tdir unnormalized, so the target's own files counted as DUP/REF
    tdir = os.path.abspath(resolve_target(root, target))
    names = {}
    for p in walk(tdir):
        b, ext = os.path.splitext(os.path.basename(p))
        if ext.lower() in STREAM_EXT:
            names.setdefault(b.lower(), []).append(os.path.relpath(p, root))
    refs, dupes = {}, {}
    pat = re.compile(r'(?<![A-Za-z0-9_])(' + '|'.join(re.escape(n) for n in sorted(names, key=len, reverse=True)) + r')(?![A-Za-z0-9_])', re.I) if names else None
    for p in walk(root):
        if os.path.abspath(p).startswith(tdir + os.sep):
            continue
        b, ext = os.path.splitext(os.path.basename(p))
        e = ext.lower()
        if e in STREAM_EXT and b.lower() in names:
            dupes.setdefault(b.lower(), []).append(os.path.relpath(p, root))
        elif e in TEXT_EXT and pat is not None:
            try:
                with open(p, encoding='utf-8', errors='replace') as f:
                    for i, line in enumerate(f, 1):
                        for m in pat.finditer(line):
                            refs.setdefault(m.group(1).lower(), []).append('%s:%d' % (os.path.relpath(p, root), i))
            except OSError:
                pass
    return {'target': os.path.relpath(tdir, root), 'stream_files': len(names), 'referenced_elsewhere': refs, 'same_name_elsewhere': dupes}


if __name__ == '__main__':
    a = sys.argv[1:]
    out = None
    if '--json' in a:
        i = a.index('--json')
        out = a[i + 1]
        a = a[:i] + a[i + 2:]
    r = borrowed(a[0], a[1])
    txt = json.dumps(r, indent=1, ensure_ascii=False)
    if out:
        with open(out, 'w', encoding='utf-8') as f:
            f.write(txt)
    print('target %s: %d stream names, %d referenced by other resources, %d also streamed elsewhere' %
          (r['target'], r['stream_files'], len(r['referenced_elsewhere']), len(r['same_name_elsewhere'])))
    for n, where in list(r['referenced_elsewhere'].items())[:20]:
        print('  REF  %s <- %s' % (n, ', '.join(where[:3])))
    for n, where in list(r['same_name_elsewhere'].items())[:20]:
        print('  DUP  %s also in %s' % (n, ', '.join(where[:3])))
    sys.exit(3 if r['referenced_elsewhere'] or r['same_name_elsewhere'] else 0)
