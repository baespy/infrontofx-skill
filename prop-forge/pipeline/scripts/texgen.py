"""Seamless procedural PBR textures for kit pieces (ref): no download, no paid generator, crisp at any size.

    python -I texgen.py <kind> <out_prefix> [--size 1024] [--seed 7] [--tint r,g,b]
        kind: marble (polished white stone with grey veins) | gold (cast metal, fine brushed grain)
              | slab (marble cut into slabs with joint grooves, running bond: --cols/--rows per tile, ref)
              | water (dark teal, soft ripples) | goldenv, skyenv (small environment maps for a *_reflect shader)
        writes <out_prefix>_Diffuse.png, _Rough.png, _nor_gl.png (OpenGL convention, like Poly Haven nor_gl);
        goldenv/skyenv write only <out_prefix>_Env.png

Every map tiles: noise is built in the frequency domain (an FFT of random phases is periodic by construction) and veins
use integer wave counts across the tile, so nothing breaks at the edges. Why: the CC0 stone on hand had no polished
veined marble, and Gemini's pre-grade gate read the tinted plaster stand-in as "blurry matte cement" (ref).
"""
import os as _os, subprocess as _sp, sys as _sys  # ref: studio-fast runs this tool; STUDIO_FAST=off = the Python below
if __name__ == '__main__' and _os.environ.get('STUDIO_FAST', '') != 'off':
    _exe = _os.environ.get('STUDIO_FAST') or ''
    if _os.path.isfile(_exe):
        _r = _sp.run([_exe, 'texgen'] + _sys.argv[1:], capture_output=True)
        # 101 = a Rust panic, 2 + "unknown subcommand" = an exe older than this tool: run the Python below instead
        if not (_r.returncode == 101 or (_r.returncode == 2 and b'unknown subcommand' in _r.stderr)):
            _sys.stdout.buffer.write(_r.stdout); _sys.stderr.buffer.write(_r.stderr); _sys.exit(_r.returncode)
import argparse
import os

import numpy as np
from PIL import Image


def fbm(n, rng, beta=2.0, lo=1, hi=None):
    """Periodic fractal noise, zero mean, unit std: amplitude 1/f^(beta/2) above frequency lo."""
    fx = np.fft.fftfreq(n)[:, None] * n
    fy = np.fft.rfftfreq(n)[None, :] * n
    f = np.sqrt(fx ** 2 + fy ** 2)
    amp = np.where((f >= lo) & (f <= (hi or n)), 1.0 / np.maximum(f, 1e-9) ** (beta / 2), 0.0)
    spec = amp * np.exp(2j * np.pi * rng.random(amp.shape))
    a = np.fft.irfft2(spec, s=(n, n))
    return (a - a.mean()) / (a.std() + 1e-12)


def normal_from_height(h, strength):
    gx = (np.roll(h, -1, 1) - np.roll(h, 1, 1)) * 0.5 * strength
    gy = (np.roll(h, -1, 0) - np.roll(h, 1, 0)) * 0.5 * strength
    nz = 1.0 / np.sqrt(gx ** 2 + gy ** 2 + 1)
    nx, ny = -gx * nz, gy * nz   # OpenGL: green = up (image rows run downward, so +gy flips)
    return np.stack([nx, ny, nz], -1) * 0.5 + 0.5


def marble(n, rng, tint, veins_k=1.0):
    y, x = np.mgrid[0:n, 0:n] / n
    # the warp must stay smooth (low frequencies only) or the veins break into speckles
    warp = fbm(n, rng, 3.5, 1, 8) * 0.13 + fbm(n, rng, 3.0, 8, 40) * 0.018
    # two vein families at integer counts across the tile (periodic), sharpened into thin dark lines
    v1 = np.abs(np.sin(np.pi * (3 * x + 1 * y + warp * 2.2)))
    v2 = np.abs(np.sin(np.pi * (1 * x - 2 * y + warp * 1.7 + 0.37)))
    v3 = np.abs(np.sin(np.pi * (5 * x + 3 * y + warp * 3.1)))
    # gaussian lines with a width that wanders along the vein (thin hairlines plus a few soft bands)
    wid = 0.05 * (1 + 0.6 * fbm(n, rng, 3.0, 2, 16))
    veins = np.exp(-(v1 / np.maximum(wid, 0.01)) ** 2) * 0.9 + np.exp(-(v2 / 0.025) ** 2) * 0.6 + np.exp(-(v3 / 0.015) ** 2) * 0.35
    veins += np.exp(-(v1 / 0.25) ** 2) * 0.12   # soft halo around the main veins
    veins = np.clip(veins * veins_k, 0, 1)
    cloud = fbm(n, rng, 2.4, 1) * 0.035 + fbm(n, rng, 1.2, 16) * 0.012
    base = np.asarray(tint, float)[None, None, :] * (1 + cloud[..., None])
    vein_col = np.array([0.52, 0.53, 0.56])
    col = base * (1 - veins[..., None] * 0.6) + vein_col * veins[..., None] * 0.6 * 0.55
    rough = np.clip(0.22 + veins * 0.18 + fbm(n, rng, 1.0, 24) * 0.02, 0, 1)
    height = -veins * 0.35 + cloud * 2
    return col, rough, normal_from_height(height, 1.2)


def gold(n, rng, tint, rough0=0.28):
    grain = fbm(n, rng, 1.0, 40)
    brushed = sum(np.roll(grain, k, 1) for k in range(-6, 7)) / 13.0   # streak along x (brushed)
    patina = fbm(n, rng, 2.6, 1) * 0.05
    base = np.asarray(tint, float)[None, None, :]
    col = base * (1 + np.asarray(brushed)[..., None] * 0.06 + patina[..., None])
    rough = np.clip(rough0 + brushed * 0.05 + patina * 0.6, 0, 1)
    return col, rough, normal_from_height(brushed * 0.12, 0.8)


def slab(n, rng, tint, veins_k=0.6, cols=2, rows=2, joint_px=None, bond=True):
    """Marble cut into cols x rows slabs per tile. Each slab takes a different window of the vein field (periodic, so
    every window is seamless) and a slightly different tone; joints are narrow dark grooves, every other row shifted by
    half a slab (running bond). cols/rows are integers so the tile repeats without a break (ref)."""
    col, rough, nor = marble(n, rng, tint, veins_k)
    cw, ch = n / cols, n / rows
    out_c, out_r = np.empty_like(col), np.empty_like(rough)
    yy, xx = np.mgrid[0:n, 0:n]
    jp = joint_px if joint_px else max(2.0, n / 250.0)
    joint = np.zeros((n, n))
    for r in range(rows):
        shift = (cw / 2 if (bond and r % 2) else 0.0)
        ya, yb = int(round(r * ch)), int(round((r + 1) * ch))
        for c in range(-1, cols + 1):
            xa, xb = c * cw + shift, (c + 1) * cw + shift
            ox, oy = int(rng.integers(0, n)), int(rng.integers(0, n))
            tone = 1.0 + (rng.random() - 0.5) * 0.07
            x0, x1 = max(0, int(round(xa))), min(n, int(round(xb)))
            if x1 <= x0:
                continue
            ix = (np.arange(x0, x1) + ox) % n
            iy = (np.arange(ya, yb) + oy) % n
            out_c[ya:yb, x0:x1] = col[np.ix_(iy, ix)] * tone
            out_r[ya:yb, x0:x1] = rough[np.ix_(iy, ix)]
        for c in range(-1, cols + 2):   # vertical joints of this course
            xe = c * cw + shift
            d = np.abs((xx[ya:yb] - xe + n / 2) % n - n / 2)   # periodic distance (xe may lie outside the tile)
            joint[ya:yb] = np.maximum(joint[ya:yb], np.clip(1.0 - d / jp, 0, 1))
        dy = np.abs((yy[ya:yb] - ya + n / 2) % n - n / 2)   # horizontal joint at the course edge
        joint[ya:yb] = np.maximum(joint[ya:yb], np.clip(1.0 - dy / jp, 0, 1))
    joint = np.clip(joint, 0, 1)
    jc = np.array([0.34, 0.34, 0.35])
    out_c = out_c * (1 - joint[..., None] * 0.85) + jc * joint[..., None] * 0.85
    out_r = np.clip(out_r + joint * 0.45, 0, 1)
    groove = normal_from_height(-joint * 1.6, 1.4) - 0.5   # slab faces keep the marble's own relief, joints sink
    return out_c, out_r, np.clip(nor + groove, 0, 1)


def water(n, rng, tint):
    """Dark teal water: soft low-frequency ripples (normal), very low roughness (a high, wide spec in the game)."""
    h = fbm(n, rng, 2.6, 2, 22) * 0.5 + fbm(n, rng, 2.0, 22, 60) * 0.12
    var = fbm(n, rng, 2.4, 1, 6) * 0.06
    base = np.asarray(tint, float)[None, None, :] * (1 + var[..., None])
    return base, np.full((n, n), 0.04) + fbm(n, rng, 1.0, 8) * 0.004, normal_from_height(h, 0.55)


def env_map(kind, n=256):
    """Small environment image for a *_reflect shader (the game's gold bar uses a warm one, `rsn_os_v_gold_ref2`): sky
    on top, a bright horizon band, a darker ground below; gold is warm and strongly contrasted so a curved part shows
    bands of light and dark, which is what reads as polished metal."""
    g = np.mgrid[0:n, 0:n]
    t, xx = g[0] / (n - 1.0), g[1] / (n - 1.0)
    if kind == 'goldenv':
        top, hor, low = np.array([0.80, 0.62, 0.30]), np.array([1.0, 0.93, 0.70]), np.array([0.20, 0.12, 0.04])
    else:
        top, hor, low = np.array([0.34, 0.50, 0.72]), np.array([0.92, 0.96, 1.0]), np.array([0.05, 0.08, 0.10])
    k = np.clip(1 - np.abs(t - 0.5) / 0.5, 0, 1) ** 1.5
    upper = top + (hor - top) * k[..., None]
    lower = low + (hor - low) * (np.clip(1 - (t - 0.5) / 0.5, 0, 1) ** 2.5)[..., None]
    img = np.where((t < 0.5)[..., None], upper, lower)
    for cx, w in ((0.2, 0.05), (0.62, 0.09)):   # softbox windows
        img = img + np.exp(-(((xx - cx) / w) ** 2) - (((t - 0.30) / 0.12) ** 2))[..., None] * np.array([0.5, 0.5, 0.45])
    return np.clip(img, 0, 1)


KINDS = {'marble': (marble, (0.93, 0.92, 0.89)), 'gold': (gold, (0.86, 0.66, 0.29)), 'slab': (slab, (0.93, 0.92, 0.89)),
         'water': (water, (0.035, 0.13, 0.17)), 'goldenv': (None, None), 'skyenv': (None, None)}


def save(arr, path, srgb):
    a = np.clip(arr, 0, 1)
    if srgb:
        a = a ** (1 / 2.2)
    Image.fromarray((a * 255 + 0.5).astype(np.uint8)).save(path)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('kind', choices=sorted(KINDS))
    ap.add_argument('out')
    ap.add_argument('--size', type=int, default=1024)
    ap.add_argument('--seed', type=int, default=7)
    ap.add_argument('--tint', default=None)
    ap.add_argument('--veins', type=float, default=1.0, help='marble vein strength (0.4 = honed wall stone)')
    ap.add_argument('--cols', type=int, default=2, help='slab: slabs across one tile')
    ap.add_argument('--rows', type=int, default=2, help='slab: courses up one tile')
    ap.add_argument('--rough', type=float, default=None, help='gold: base roughness (default 0.28; 0.08 = polished)')
    a = ap.parse_args()
    if a.kind in ('goldenv', 'skyenv'):
        os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
        save(env_map(a.kind, min(a.size, 256)), a.out + '_Env.png', True)
        print('texgen %s -> %s_Env.png' % (a.kind, a.out))
        return
    fn, tint = KINDS[a.kind]
    if a.tint:
        tint = tuple(float(v) for v in a.tint.split(','))
    kw = {}
    if a.kind == 'marble':
        kw = {'veins_k': a.veins}
    elif a.kind == 'slab':
        kw = {'veins_k': a.veins, 'cols': a.cols, 'rows': a.rows}
    elif a.kind == 'gold' and a.rough is not None:
        kw = {'rough0': a.rough}
    col, rough, nor = fn(a.size, np.random.default_rng(a.seed), tint, **kw)
    os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
    save(col, a.out + '_Diffuse.png', True)
    save(rough, a.out + '_Rough.png', False)
    save(nor, a.out + '_nor_gl.png', False)
    # seam check: the step across the wrap (column n-1 -> 0, row n-1 -> 0) must look like an ordinary step inside the tile.
    # ref: compared by the 99th percentile as well as the mean, because a joint groove is a legitimate steep step
    c = np.asarray(Image.open(a.out + '_Diffuse.png'), float).mean(axis=2)
    steps_in = np.concatenate([np.abs(np.diff(c, axis=1)).ravel(), np.abs(np.diff(c, axis=0)).ravel()])
    steps_edge = np.concatenate([np.abs(c[:, 0] - c[:, -1]), np.abs(c[0, :] - c[-1, :])])
    inner, edge = steps_in.mean(), steps_edge.mean()
    p_in, p_edge = np.percentile(steps_in, 99), np.percentile(steps_edge, 99)
    ok = edge < inner * 2.0 + 0.5 and p_edge <= p_in * 1.25 + 1.0
    if a.kind == 'slab':
        # a joint sits exactly on the wrap line: the step there must equal the step at the same joint pixel of the next
        # joint inside the tile (columns n/cols, rows n/rows), not an ordinary pixel step
        jc, jr = a.size // a.cols % a.size, a.size // a.rows % a.size   # ref: cols/rows 1 = joint on the wrap (was IndexError)
        ref = np.concatenate([np.abs(c[:, jc] - c[:, jc - 1]), np.abs(c[jr, :] - c[jr - 1, :])])
        ok = abs(steps_edge.mean() - ref.mean()) <= 0.25 * ref.mean() + 1.0
        inner, p_in = ref.mean(), np.percentile(ref, 99)
    print('texgen %s %dpx -> %s_*.png  seam step %.2f vs inner %.2f, p99 %.1f vs %.1f (%s)' % (a.kind, a.size, a.out, edge, inner, p_edge, p_in,
                                                                                            'ok' if ok else 'SEAM'))

if __name__ == '__main__':
    main()
