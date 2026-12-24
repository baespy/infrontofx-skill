"""PNG -> DDS (DXT1, or DXT5 when the image has real alpha) with a full mip chain, power-of-two sides (ref).

Also writes the normal and spec maps a normal_spec.sps material asks for (ref), before compressing:
  normal_from "file": the source map, green flipped when it is OpenGL (the game reads DirectX: green = down; game
                      normal maps are plain DXT1, X in R, Y in G, Z in B - measured on 7 game textures)
  normal_from "auto": height = blurred brightness of the diffuse (dark = low), slopes -> DirectX normal map;
    with pbr.mode "seams" only thin dark lines (panel seams, holes, vents) become height (ref round 3).
  manifest normal_max (spec.normal_max) caps the normal and spec maps separately from texture_max.
  spec_from "roughness": (1 - roughness) * 0.8; "brightness": 0.12 + 0.45 * brightness (specMapIntMask reads red)

    python -I textures.py <out>/prep.json        every texture listed by propkit prep (tex/<name>.png -> tex/<name>.dds)
    python -I textures.py <in.png> <out.dds> [max side]

Pillow writes one DXT level per save; the levels are concatenated and the header patched (from ref garagekiosk/tex.py).
"""
import os as _os, subprocess as _sp, sys as _sys  # ref: studio-fast runs this tool; STUDIO_FAST=off = the Python below
if __name__ == '__main__' and _os.environ.get('STUDIO_FAST', '') != 'off':
    _exe = _os.environ.get('STUDIO_FAST') or ''
    if _os.path.isfile(_exe):
        _r = _sp.run([_exe, 'textures'] + _sys.argv[1:], capture_output=True)
        # 101 = a Rust panic, "unknown subcommand" = an exe older than this tool: run the Python below instead
        if not (_r.returncode == 101 or b'unknown subcommand' in _r.stderr[:200]):
            _sys.stdout.buffer.write(_r.stdout); _sys.stderr.buffer.write(_r.stderr); _sys.exit(_r.returncode)
import json
import os
import sys

import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bc1  # noqa: E402
from PIL import Image, ImageFilter


def pow2_floor(n):
    p = 4
    while p * 2 <= n:
        p *= 2
    return p


def write_dds(src, dst, max_side=1024):
    im = Image.open(src)
    alpha = im.mode in ('RGBA', 'LA') and im.getchannel('A').getextrema()[0] < 250
    im = im.convert('RGBA' if alpha else 'RGB')
    w, h = im.size
    tw, th = min(pow2_floor(w), max_side), min(pow2_floor(h), max_side)
    if (tw, th) != (w, h):
        im = im.resize((tw, th), Image.LANCZOS)
    fmt = 'DXT5' if alpha else 'DXT1'
    levels = [im]
    while min(levels[-1].size) > 4:
        levels.append(levels[-1].reduce(2))
    tmp = dst + '.lvl.dds'
    blobs = []
    for lv in levels:
        if fmt == 'DXT1':   # ref round 3: Pillow's DXT1 left 4x4 staircase blocks on sharp edges (jagged look)
            blobs.append(bc1.encode(np.asarray(lv)))
            continue
        lv.save(tmp, pixel_format=fmt)
        blobs.append(open(tmp, 'rb').read()[128:])
    levels[0].save(tmp, pixel_format=fmt)
    hdr = bytearray(open(tmp, 'rb').read()[:128])
    os.remove(tmp)
    hdr[8:12] = (int.from_bytes(hdr[8:12], 'little') | 0x20000).to_bytes(4, 'little')            # DDSD_MIPMAPCOUNT
    hdr[28:32] = len(levels).to_bytes(4, 'little')
    hdr[108:112] = (int.from_bytes(hdr[108:112], 'little') | 0x8 | 0x400000).to_bytes(4, 'little')  # COMPLEX | MIPMAP
    with open(dst, 'wb') as f:
        f.write(bytes(hdr) + b''.join(blobs))
    return {'file': os.path.basename(dst), 'size': [tw, th], 'format': fmt, 'mips': len(levels), 'bytes': os.path.getsize(dst)}


def convention_scores(path):
    """Share of the normal map's slope field that is curl-free under each convention (a real height field is
    curl-free). DirectX if the dx share is larger. Same test that showed the game's own maps are DirectX (ref)."""
    n = np.asarray(Image.open(path).convert('RGB')).astype(np.float64) / 255.0
    rp, gp = n[..., 0] - 0.5, n[..., 1] - 0.5
    win = np.outer(np.hanning(n.shape[0]), np.hanning(n.shape[1]))
    def share(fx, fy):
        h, w = fx.shape
        ky = np.fft.fftfreq(h)[:, None] * 2j * np.pi
        kx = np.fft.fftfreq(w)[None, :] * 2j * np.pi
        Fx, Fy = np.fft.fft2(fx), np.fft.fft2(fy)
        k2 = (kx * np.conj(kx) + ky * np.conj(ky)).real
        k2[0, 0] = 1
        proj = (np.conj(kx) * Fx + np.conj(ky) * Fy) / k2
        Gx, Gy = kx * proj, ky * proj
        return float((np.abs(Gx) ** 2 + np.abs(Gy) ** 2).sum() / ((np.abs(Fx) ** 2 + np.abs(Fy) ** 2).sum() or 1.0))
    flat = float(np.hypot(rp, gp).mean()) < 0.01   # a flat map has no slopes to judge
    return {'gl': round(share(-rp * win, gp * win), 3), 'dx': round(share(-rp * win, -gp * win), 3), 'flat': flat}


def make_pbr(tex, m):
    """Write tex/<normal>.png and tex/<spec>.png for one normal_spec material of prep.json."""
    base = Image.open(os.path.join(tex, m['texture'] + '.png')).convert('RGB')
    if m.get('normal'):
        if m.get('normal_from') == 'file':
            n = np.asarray(Image.open(os.path.join(tex, m['normal'] + '.src.png')).convert('RGB')).astype(np.float32)
            if m.get('normal_flip_g'):
                n[..., 1] = 255.0 - n[..., 1]
        else:
            k = float(m.get('normal_strength', 2.0)) * 1024.0 / max(base.size)   # same slope at any texture size
            if m.get('normal_mode') == 'seams':
                # ref round 3: brightness of painted concept art is shading, not height; turned into bumps it gave
                # blotchy dents all over the body (jagged look). Only thin dark lines (panel seams, screw holes, vents) are
                # height: black-hat of the luminance, so flat paint and soft highlights stay flat.
                import cv2
                L = np.asarray(base.convert('L')).astype(np.float32) / 255.0
                r = max(2, int(round(max(base.size) / 512)))
                bh = cv2.morphologyEx(L, cv2.MORPH_BLACKHAT, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * r + 1, 2 * r + 1)))
                g = 1.0 - np.clip((bh - 0.06) * 4.0, 0, 1)
                g = cv2.GaussianBlur(g, (0, 0), max(1.0, r * 0.6))
                k *= max(base.size) / 1024.0 * 0.5   # seams are a few px wide at any size: keep their depth
            else:
                g = np.asarray(base.convert('L').filter(ImageFilter.GaussianBlur(1.2 * max(base.size) / 1024.0))).astype(np.float32) / 255.0
            dx = np.zeros_like(g)
            dy = np.zeros_like(g)
            dx[:, 1:-1] = (g[:, 2:] - g[:, :-2]) * 0.5
            dy[1:-1, :] = (g[2:, :] - g[:-2, :]) * 0.5      # y down, as stored
            x, y = -dx * k * 8.0, -dy * k * 8.0              # DirectX: R' = -dH/dx, G' = -dH/dy(down)
            z = np.ones_like(g)
            ln = np.sqrt(x * x + y * y + z * z)
            n = np.dstack([x / ln, y / ln, z / ln]) * 127.5 + 127.5
        Image.fromarray(np.clip(n, 0, 255).astype(np.uint8), 'RGB').save(os.path.join(tex, m['normal'] + '.png'))
        sc = convention_scores(os.path.join(tex, m['normal'] + '.png'))
        json.dump(sc, open(os.path.join(tex, m['normal'] + '.convention.json'), 'w'))
        print('NORMAL', m['normal'], m.get('normal_from'), 'curl-free share', sc)
    if m.get('spec'):
        if m.get('spec_from') == 'roughness':
            r = np.asarray(Image.open(os.path.join(tex, m['spec'] + '.src.png')).convert('RGB')).astype(np.float32) / 255.0
            ch = r[..., 1] if np.abs(r[..., 0] - r[..., 1]).mean() > 0.02 else r[..., 0]   # glTF packs roughness in G
            sp = (1.0 - ch) * 0.8
        else:
            sp = 0.12 + 0.45 * np.asarray(base.convert('L')).astype(np.float32) / 255.0
        v = (np.clip(sp, 0, 1) * 255).astype(np.uint8)
        Image.fromarray(np.dstack([v, v, v]), 'RGB').save(os.path.join(tex, m['spec'] + '.png'))


def main():
    a = sys.argv[1:]
    if len(a) == 1 and a[0].endswith('.json'):
        man = json.load(open(a[0], encoding='utf-8'))
        tex = os.path.join(os.path.dirname(os.path.abspath(a[0])), 'tex')
        done = set()
        for m in man['materials']:
            if m.get('normal') and m['normal'] not in done:
                make_pbr(tex, m)
                done.add(m['normal'])
        pbr_maps = {m.get('normal') for m in man['materials']} | {m.get('spec') for m in man['materials']}
        cap = lambda t: int(man.get('normal_max') or man.get('texture_max', 1024)) if t in pbr_maps else int(man.get('texture_max', 1024))
        res = [write_dds(os.path.join(tex, t + '.png'), os.path.join(tex, t + '.dds'), cap(t)) for t in man['textures']]
    elif len(a) >= 2:
        res = [write_dds(a[0], a[1], int(a[2]) if len(a) > 2 else 1024)]
    else:
        raise SystemExit(__doc__)
    for r in res:
        print('DDS', json.dumps(r))


if __name__ == '__main__':
    main()
