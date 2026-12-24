"""High-quality BC1 (DXT1, opaque) encoder in numpy (ref round 3).

Pillow's DXT1 writer picks block end points crudely: on sharp colour edges (light strips, logo outlines, panel lines)
it left 4x4 staircase blocks that looked jagged and unsharp (p99 error 32/255 on the kiosk atlas). This encoder
fits each 4x4 block on its principal colour axis, then refines the two end points by least squares over the chosen
indices (2 rounds), keeping the better result per block.

    encode(rgb_uint8 HxWx3) -> bytes (BC1 blocks, row-major, H and W multiples of 4 or padded by edge repeat)
    decode(bytes, w, h) -> rgb_uint8 (reference decoder for the error check)
    python -I bc1.py <in.png>       prints mean / p99 error against Pillow's DXT1
"""
import os as _os, subprocess as _sp, sys as _sys  # ref: studio-fast runs this tool; STUDIO_FAST=off = the Python below
if __name__ == '__main__' and _os.environ.get('STUDIO_FAST', '') != 'off':
    _exe = _os.environ.get('STUDIO_FAST') or ''
    if _os.path.isfile(_exe):
        _r = _sp.run([_exe, 'bc1'] + _sys.argv[1:], capture_output=True)
        # 101 = a Rust panic, 2 + "unknown subcommand" = an exe older than this tool: run the Python below instead
        if not (_r.returncode == 101 or (_r.returncode == 2 and b'unknown subcommand' in _r.stderr)):
            _sys.stdout.buffer.write(_r.stdout); _sys.stderr.buffer.write(_r.stderr); _sys.exit(_r.returncode)
import os
import sys
from concurrent.futures import ThreadPoolExecutor

import numpy as np

CHUNK = 8192   # 4x4 blocks per worker task


def _blocks(img):
    h, w = img.shape[:2]
    H, W = (h + 3) // 4 * 4, (w + 3) // 4 * 4
    if (H, W) != (h, w):
        img = np.pad(img, ((0, H - h), (0, W - w), (0, 0)), mode='edge')
    b = img.reshape(H // 4, 4, W // 4, 4, 3).transpose(0, 2, 1, 3, 4).reshape(-1, 16, 3).astype(np.float32)
    return b, H, W


def _q565(c):
    """float RGB 0-255 (N,3) -> uint16 565 and its expanded float colour."""
    r = np.clip(np.round(c[:, 0] * 31 / 255), 0, 31).astype(np.uint16)
    g = np.clip(np.round(c[:, 1] * 63 / 255), 0, 63).astype(np.uint16)
    b = np.clip(np.round(c[:, 2] * 31 / 255), 0, 31).astype(np.uint16)
    v = (r << 11) | (g << 5) | b
    return v, _expand(v)


def _expand(v):
    v = v.astype(np.uint32)
    r, g, b = (v >> 11) & 31, (v >> 5) & 63, v & 31
    return np.stack([(r << 3) | (r >> 2), (g << 2) | (g >> 4), (b << 3) | (b >> 2)], 1).astype(np.float32)


W8 = np.array([0.30, 0.59, 0.11], np.float32) * 3.0   # perceptual channel weights for the error


def _fit(px, e0, e1):
    """indices + weighted squared error for end points e0, e1 (expanded floats) in 4-colour mode."""
    pal = np.stack([e0, e1, (2 * e0 + e1) / 3, (e0 + 2 * e1) / 3], 1)          # N,4,3
    d = (((px[:, :, None, :] - pal[:, None, :, :]) ** 2) * W8).sum(-1)          # N,16,4
    idx = d.argmin(-1)
    err = np.take_along_axis(d, idx[..., None], -1)[..., 0].sum(-1)
    return idx, err


def _lsq(px, idx):
    w0 = np.array([1.0, 0.0, 2 / 3, 1 / 3], np.float32)[idx]                     # N,16
    w1 = 1.0 - w0
    a, b, c = (w0 * w0).sum(1), (w0 * w1).sum(1), (w1 * w1).sum(1)
    det = a * c - b * b
    ok = np.abs(det) > 1e-6
    det = np.where(ok, det, 1.0)
    x0, x1 = (w0[..., None] * px).sum(1), (w1[..., None] * px).sum(1)
    e0 = (c[:, None] * x0 - b[:, None] * x1) / det[:, None]
    e1 = (a[:, None] * x1 - b[:, None] * x0) / det[:, None]
    return np.clip(e0, 0, 255), np.clip(e1, 0, 255), ok


def _fast_encode(img):
    """ref: the same bytes from `studio-fast bc1 encode` (parity: byte-identical, ~50x faster); None = use numpy.
    STUDIO_FAST=off forces numpy, STUDIO_FAST=<path> picks another exe; any failure falls back."""
    import os
    import subprocess
    import tempfile
    env = os.environ.get('STUDIO_FAST', '')
    exe = env if env not in ('', 'off') else ''
    if env == 'off' or not os.path.isfile(exe):
        return None
    from PIL import Image
    a = np.ascontiguousarray(np.asarray(img)[..., :3], dtype=np.uint8)
    with tempfile.TemporaryDirectory(prefix='bc1-') as d:
        src, dst = os.path.join(d, 'in.png'), os.path.join(d, 'out.bin')
        Image.fromarray(a, 'RGB').save(src, compress_level=1)
        r = subprocess.run([exe, 'bc1', 'encode', src, dst], capture_output=True)
        if r.returncode != 0 or not os.path.isfile(dst):
            print('studio-fast failed, bc1 numpy encoder:', (r.stderr or b'')[-200:], file=sys.stderr)
            return None
        return open(dst, 'rb').read()


def encode(img):
    fast = _fast_encode(img)
    if fast is not None:
        return fast
    px, H, W = _blocks(np.asarray(img)[..., :3])
    parts = [px[i:i + CHUNK] for i in range(0, len(px), CHUNK)]
    if len(parts) == 1:
        return _encode_blocks(px)
    with ThreadPoolExecutor(min(len(parts), os.cpu_count() or 1)) as pool:       # numpy releases the GIL; small chunks stay in cache
        return b''.join(pool.map(_encode_blocks, parts))


def _encode_blocks(px):
    n = len(px)
    mean = px.mean(1)
    cen = px - mean[:, None]
    cov = np.einsum('nki,nkj->nij', cen, cen)
    axis = np.ones((n, 3), np.float32) / np.sqrt(3)
    for _ in range(8):                                                            # power iteration
        axis = np.einsum('nij,nj->ni', cov, axis)
        axis /= np.maximum(np.linalg.norm(axis, axis=1, keepdims=True), 1e-8)
    t = np.einsum('nki,ni->nk', cen, axis)
    lo, hi = t.min(1), t.max(1)
    inset = (hi - lo) / 32.0
    v0, e0 = _q565(mean + axis * (hi - inset)[:, None])
    v1, e1 = _q565(mean + axis * (lo + inset)[:, None])
    idx, err = _fit(px, e0, e1)
    for _ in range(2):
        f0, f1, ok = _lsq(px, idx)
        w0_, g0 = _q565(f0)
        w1_, g1 = _q565(f1)
        idx2, err2 = _fit(px, g0, g1)
        better = ok & (err2 < err)
        v0, v1 = np.where(better, w0_, v0), np.where(better, w1_, v1)
        e0, e1 = np.where(better[:, None], g0, e0), np.where(better[:, None], g1, e1)
        idx, err = np.where(better[:, None], idx2, idx), np.where(better, err2, err)
    # 4-colour mode needs c0 > c1: swap end points (index 0<->1, 2<->3); equal end points -> one colour
    swap = v0 < v1
    v0, v1 = np.where(swap, v1, v0), np.where(swap, v0, v1)
    idx = np.where(swap[:, None], idx ^ 1, idx)
    idx = np.where((v0 == v1)[:, None], 0, idx)
    bits = (idx.astype(np.uint32) << (2 * np.arange(16, dtype=np.uint32))).sum(1).astype(np.uint32)
    out = np.zeros(n, dtype=[('c0', '<u2'), ('c1', '<u2'), ('i', '<u4')])
    out['c0'], out['c1'], out['i'] = v0, v1, bits
    return out.tobytes()


def decode(data, w, h):
    W, H = (w + 3) // 4 * 4, (h + 3) // 4 * 4
    a = np.frombuffer(data, dtype=[('c0', '<u2'), ('c1', '<u2'), ('i', '<u4')], count=(W // 4) * (H // 4))
    e0, e1 = _expand(a['c0']), _expand(a['c1'])
    four = (a['c0'] > a['c1'])[:, None]
    p2 = np.where(four, (2 * e0 + e1) / 3, (e0 + e1) / 2)
    p3 = np.where(four, (e0 + 2 * e1) / 3, 0)
    pal = np.stack([e0, e1, p2, p3], 1)
    idx = (a['i'][:, None] >> (2 * np.arange(16, dtype=np.uint32))) & 3
    px = np.take_along_axis(pal, idx[..., None].astype(np.int64), 1)
    img = px.reshape(H // 4, W // 4, 4, 4, 3).transpose(0, 2, 1, 3, 4).reshape(H, W, 3)
    return np.clip(np.round(img), 0, 255).astype(np.uint8)[:h, :w]


if __name__ == '__main__':
    import io
    import sys
    from PIL import Image
    im = np.asarray(Image.open(sys.argv[1]).convert('RGB'))
    h, w = im.shape[:2]
    mine = decode(encode(im), w, h).astype(float)
    buf = io.BytesIO()
    Image.fromarray(im).save(buf, 'DDS', pixel_format='DXT1')
    pil = np.asarray(Image.open(io.BytesIO(buf.getvalue())).convert('RGB')).astype(float)
    for name, d in (('bc1.py', mine), ('pillow', pil)):
        e = np.abs(d - im).max(2)
        print('%-7s mean %.2f  p99 %.1f  max %.0f' % (name, np.abs(d - im).mean(), np.percentile(e, 99), e.max()))
