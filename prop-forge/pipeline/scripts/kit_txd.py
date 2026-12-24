"""One shared texture dictionary (.ytd) for a whole kit instead of the same textures embedded in every piece (ref).

    python -I kit_txd.py kit.json            (run by build_kit.py when kit.json has "txd")

kit.json: {"txd": "ez_wp_shared", ...}. Each piece is built with spec.txd = that name (propkit.py): its textures are named
<txd>_<material>[_n|_s|_e], the .ydr embeds none, the archetype's textureDictionary is the txd name. This step
  1. collects the DDS files of every piece (tex/<name>.dds); a name that appears in two pieces must be byte-identical
  2. writes <out>/ytd/<txd>/<name>.dds + <txd>.ytd.xml and builds <out>/pack/<txd>.ytd with CodeWalker (cw.ps1 frombin)
  3. reads the .ytd back (cw.ps1 toxml): names, sizes, formats, mips -> <out>/ytd/ytd.json
  4. copies every piece's .ydr/.ytyp next to it in <out>/pack/ (the shippable set: one .ytd, pieces without textures)
and kit_gate.py checks the result (every texture a piece names exists with mips, nothing stray, sizes).
"""
import os as _os, subprocess as _sp, sys as _sys  # ref: studio-fast runs this tool; STUDIO_FAST=off = the Python below
if __name__ == '__main__' and _os.environ.get('STUDIO_FAST', '') != 'off':
    _exe = _os.environ.get('STUDIO_FAST') or ''
    if _os.path.isfile(_exe):
        _r = _sp.run([_exe, 'kit-txd'] + _sys.argv[1:], capture_output=True)
        # 101 = a Rust panic, "unknown subcommand" = an exe older than this tool: run the Python below instead
        if not (_r.returncode == 101 or b'unknown subcommand' in _r.stderr[:200]):
            _sys.stdout.buffer.write(_r.stdout); _sys.stderr.buffer.write(_r.stderr); _sys.exit(_r.returncode)
import hashlib
import json
import os
import re
import shutil
import struct
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
CW = os.path.join(HERE, 'cw.ps1')
FOURCC = {'DXT1': 'D3DFMT_DXT1', 'DXT3': 'D3DFMT_DXT3', 'DXT5': 'D3DFMT_DXT5'}


def dds_head(path):
    b = open(path, 'rb').read(128)
    h, w = struct.unpack('<II', b[12:20])
    return {'w': w, 'h': h, 'mips': struct.unpack('<I', b[28:32])[0], 'fourcc': b[84:88].decode('ascii', 'replace')}


def ps(*args):
    r = subprocess.run(['powershell', '-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', CW] + [str(a) for a in args],
                       capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=300)
    return r.returncode, (r.stdout or '') + (r.stderr or '')


def main():
    kit = json.load(open(sys.argv[1], encoding='utf-8'))
    txd, out = kit['txd'], kit['out']
    src = {}    # texture name -> (sha, path, piece)
    problems = []
    for key in kit['pieces']:
        pj = os.path.join(out, key, 'prep.json')
        if not os.path.exists(pj):
            problems.append('%s: no prep.json' % key)
            continue
        for t in json.load(open(pj, encoding='utf-8'))['textures']:
            p = os.path.join(out, key, 'tex', t + '.dds')
            if not os.path.exists(p):
                problems.append('%s: %s.dds missing' % (key, t))
                continue
            sha = hashlib.sha256(open(p, 'rb').read()).hexdigest()
            if t in src and src[t][0] != sha:
                problems.append('texture %s differs between %s and %s' % (t, src[t][2], key))
            src.setdefault(t, (sha, p, key))
    d = os.path.join(out, 'ytd', txd)
    shutil.rmtree(d, ignore_errors=True)
    os.makedirs(d)
    items = []
    for t in sorted(src):
        shutil.copyfile(src[t][1], os.path.join(d, t + '.dds'))
        h = dds_head(src[t][1])
        items.append(' <Item>\n  <Name>%s</Name>\n  <Unk32 value="128" />\n  <Usage>UNKNOWN</Usage>\n'
                     '  <UsageFlags>X4, Y4, X16, X64, X128, X512, X1024, UNK24</UsageFlags>\n  <ExtraFlags value="0" />\n'
                     '  <Width value="%d" />\n  <Height value="%d" />\n  <MipLevels value="%d" />\n  <Format>%s</Format>\n'
                     '  <FileName>%s.dds</FileName>\n </Item>' % (t, h['w'], h['h'], h['mips'], FOURCC.get(h['fourcc'], 'D3DFMT_DXT1'), t))
    xml = os.path.join(d, txd + '.ytd.xml')
    open(xml, 'w', encoding='utf-8').write('<?xml version="1.0" encoding="UTF-8"?>\n<TextureDictionary>\n' + '\n'.join(items) + '\n</TextureDictionary>\n')
    pack = os.path.join(out, 'pack')
    os.makedirs(pack, exist_ok=True)
    ytd = os.path.join(pack, txd + '.ytd')
    code, txt = ps('frombin', xml, ytd)
    res = {'txd': txd, 'ytd': ytd, 'build': txt.strip()[-200:], 'problems': problems, 'textures': {}}
    if code == 0 and os.path.exists(ytd):
        back = os.path.join(out, 'ytd', 'readback')
        shutil.rmtree(back, ignore_errors=True)
        c2, t2 = ps('toxml', ytd, back)
        bx = os.path.join(back, txd + '.ytd.xml')
        if c2 == 0 and os.path.exists(bx):
            x = open(bx, encoding='utf-8', errors='replace').read()
            for it in re.findall(r'<Item>(.*?)</Item>', x, re.S):
                nm = re.search(r'<Name>([^<]+)</Name>', it)
                if nm:
                    res['textures'][nm.group(1)] = {'w': int(re.search(r'<Width value="(\d+)"', it).group(1)),
                                                    'h': int(re.search(r'<Height value="(\d+)"', it).group(1)),
                                                    'mips': int(re.search(r'<MipLevels value="(\d+)"', it).group(1)),
                                                    'format': re.search(r'<Format>([^<]+)</Format>', it).group(1)}
        else:
            problems.append('ytd read-back failed: ' + t2.strip()[-200:])
    else:
        problems.append('ytd build failed: ' + txt.strip()[-300:])
    res['bytes'] = os.path.getsize(ytd) if os.path.exists(ytd) else 0
    for key in kit['pieces']:
        st = os.path.join(out, key, 'stream')
        if os.path.isdir(st):
            for f in os.listdir(st):
                if os.path.isfile(os.path.join(st, f)):
                    shutil.copyfile(os.path.join(st, f), os.path.join(pack, f))
    json.dump(res, open(os.path.join(out, 'ytd', 'ytd.json'), 'w'), indent=1)
    print('KIT TXD %s: %d textures, %d bytes, %d problems' % (txd, len(src), res['bytes'], len(problems)))
    for p in problems:
        print('  PROBLEM', p)
    sys.exit(1 if problems or not res['textures'] else 0)


if __name__ == '__main__':
    main()
