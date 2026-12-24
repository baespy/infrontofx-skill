"""Concept turnaround sheet (front / side / back views on a plain light background) -> masks, outline polygons,
glow polygons and one texture atlas, for propkit.py's `turnaround` source (ref).

    python -I turnaround.py <sheet.png> <out dir> [--views front,right,back] [--bg-tol 28] [--glow "h0,h1,smin,vmin"]
                                                  [--atlas 2048] [--eps 1.2] [--upscale auto|0|4]

Views are found left to right as separate blobs. `right` means seen from the prop's right (+X when the front faces +Y),
so its front edge is on the image right. All views must share one scale (one sheet, same top and bottom rows).
Writes <out>/turnaround.json, atlas.png, view_<name>.png (crop, alpha = mask) and debug_masks.png (mask outline red, glow green) to look at before building.
Glow = pixels whose OpenCV HSV hue is within h0..h1 (0-179), saturation >= smin and value >= vmin (0-255);
the default catches light cyan light strips and screens on a blue body. Tune per prop and look at debug_masks.png.
--upscale (ref round 3, jagged and unsharp texture): the sheet is super-resolved 4x with Real-ESRGAN (upscale.py) before the
atlas and the glow outlines are cut, so the texture has ~2x the texel density and clean edges. Geometry, masks, view_*.png
and every px coordinate in turnaround.json stay in sheet px (relief specs keep working); glow outlines become sub-pixel
floats. auto = on when the model file exists and the tallest view is under 1600 px.
"""
import os as _os, subprocess as _sp, sys as _sys  # ref: studio-fast runs this tool; STUDIO_FAST=off = the Python below
if __name__ == '__main__' and _os.environ.get('STUDIO_FAST', '') != 'off':
    _exe = _os.environ.get('STUDIO_FAST') or ''
    if _os.path.isfile(_exe):
        _r = _sp.run([_exe, 'turnaround'] + _sys.argv[1:], capture_output=True)
        # 101 = a Rust panic, "unknown subcommand" = an exe older than this tool: run the Python below instead
        if not (_r.returncode == 101 or b'unknown subcommand' in _r.stderr[:200]):
            _sys.stdout.buffer.write(_r.stdout); _sys.stderr.buffer.write(_r.stderr); _sys.exit(_r.returncode)
import argparse
import json
import os

import sys

import cv2
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('sheet')
    ap.add_argument('out')
    ap.add_argument('--views', default='front,right,back')
    ap.add_argument('--bg-tol', type=float, default=28.0, help='max distance from the background colour (0-441)')
    ap.add_argument('--glow', default='80,105,60,235', help='h0,h1,smin,vmin in OpenCV HSV; "" for none')
    ap.add_argument('--glow-min-area', type=int, default=40, help='drop glow blobs smaller than this (px)')
    ap.add_argument('--atlas', type=int, default=2048)
    ap.add_argument('--upscale', default='auto')
    ap.add_argument('--close', default='', help='per-view closing of notches in the outline used for geometry, e.g. "right:21" (px); '
                    'a 4 cm shadow gap in the side view became a notch whose ledges and the shells over it read as glitchy bands (ref round 3)')
    ap.add_argument('--eps', type=float, default=1.2, help='polygon simplification in px')
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    names = [v.strip() for v in a.views.split(',') if v.strip()]

    img = cv2.imread(a.sheet, cv2.IMREAD_COLOR)
    assert img is not None, 'cannot read ' + a.sheet
    h, w = img.shape[:2]
    # background colour = median of the outer 4 px frame
    frame = np.concatenate([img[:4].reshape(-1, 3), img[-4:].reshape(-1, 3), img[:, :4].reshape(-1, 3), img[:, -4:].reshape(-1, 3)])
    bg = np.median(frame, axis=0)
    dist = np.linalg.norm(img.astype(np.float32) - bg[None, None, :], axis=2)
    fg = (dist > a.bg_tol).astype(np.uint8)
    fg = cv2.morphologyEx(fg, cv2.MORPH_CLOSE, np.ones((5, 5), np.uint8))
    # fill holes: flood the background from the border, everything not reached is the object
    ff = fg.copy() * 255
    pad = cv2.copyMakeBorder(ff, 1, 1, 1, 1, cv2.BORDER_CONSTANT, value=0)
    mask_ff = np.zeros((h + 4, w + 4), np.uint8)
    cv2.floodFill(pad, mask_ff, (0, 0), 128)
    fg = (pad[1:-1, 1:-1] != 128).astype(np.uint8)

    # columns with any foreground -> runs = views
    col = fg.sum(axis=0) > 0
    runs, x = [], 0
    while x < w:
        if col[x]:
            x0 = x
            while x < w and col[x]:
                x += 1
            if x - x0 > 0.03 * w:
                runs.append((x0, x))
        x += 1
    assert len(runs) == len(names), f'found {len(runs)} views {runs}, expected {len(names)} ({names})'

    glow_rule = [float(v) for v in a.glow.split(',')] if a.glow else None
    tallest = max(int(np.ptp(np.where(fg[:, x0:x1].sum(axis=1) > 0)[0])) + 1 for x0, x1 in runs)
    import upscale as _up
    up = 4 if (a.upscale == '4' or (a.upscale == 'auto' and _up.available() and tallest < 1600)) else 1
    if up > 1:
        import hashlib
        key = hashlib.sha1(open(a.sheet, 'rb').read()).hexdigest()[:12]
        cache = os.path.join(a.out, 'sheet_x4_%s.png' % key)
        big = cv2.imread(cache, cv2.IMREAD_COLOR) if os.path.exists(cache) else None
        if big is None:
            big = _up.upscale4(img)
            cv2.imwrite(cache, big)
        fg_big = (cv2.resize(fg.astype(np.float32), (w * 4, h * 4), interpolation=cv2.INTER_LINEAR) > 0.5).astype(np.uint8)
    else:
        big, fg_big = img, fg
    hsv = cv2.cvtColor(big, cv2.COLOR_BGR2HSV)
    views, crops = {}, []
    for name, (x0, x1) in zip(names, runs):
        sub = fg[:, x0:x1]
        rows = np.where(sub.sum(axis=1) > 0)[0]
        y0, y1 = int(rows[0]), int(rows[-1]) + 1
        m = sub[y0:y1].copy()
        crop = big[y0 * up:y1 * up, x0 * up:x1 * up].copy()
        mb = fg_big[y0 * up:y1 * up, x0 * up:x1 * up].copy()
        crop[mb == 0] = 0
        from relief import contour_polys          # 8x supersampled + smoothed outline: no pixel stairs (ref round 3)
        close = dict((kv.split(':')[0], int(kv.split(':')[1])) for kv in a.close.split(',') if ':' in kv)
        mg = m
        if close.get(name):
            k = close[name] | 1
            mg = cv2.morphologyEx(cv2.copyMakeBorder(m, k, k, k, k, cv2.BORDER_CONSTANT, value=0), cv2.MORPH_CLOSE,
                                  cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (k, k)))[k:-k, k:-k]
        poly, _ = contour_polys(mg, a.eps)
        glow_polys = []
        if glow_rule:
            h0, h1, smin, vmin = glow_rule
            hs = hsv[y0 * up:y1 * up, x0 * up:x1 * up]
            g = ((hs[..., 0] >= h0) & (hs[..., 0] <= h1) & (hs[..., 1] >= smin) & (hs[..., 2] >= vmin) & (mb > 0)).astype(np.uint8)
            g = cv2.morphologyEx(g, cv2.MORPH_OPEN, np.ones((2 * up, 2 * up), np.uint8))
            g = cv2.dilate(g, np.ones((2 * up + 1, 2 * up + 1), np.uint8))
            gc, _ = cv2.findContours(g, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
            for gg in gc:
                if cv2.contourArea(gg) < a.glow_min_area * up * up:
                    continue
                p = cv2.approxPolyDP(gg, 0.6 * up if up > 1 else 1.0, True)[:, 0, :]
                if len(p) >= 3:
                    glow_polys.append([[round(float(x) / up, 3), round(float(y) / up, 3)] for x, y in p] if up > 1 else p.tolist())
        views[name] = {'w': x1 - x0, 'h': y1 - y0, 'sheet_box': [x0, y0, x1, y1], 'poly': poly, 'glow': glow_polys,
                       'area_px': int(m.sum())}
        if mg is not m:   # closed notches: the geometry is there now, so paint it as a dark shadow gap, not background bleed
            fill = cv2.resize(((mg > 0) & (m == 0)).astype(np.uint8), (crop.shape[1], crop.shape[0]), interpolation=cv2.INTER_NEAREST)
            if fill.any():
                ring = cv2.dilate(fill, np.ones((9 * up, 9 * up), np.uint8)) & (mb > 0) & (fill == 0)
                near = crop[ring > 0].astype(np.float32)
                lum = near.mean(1)
                dark = near[lum <= np.median(lum)] if len(near) else np.array([[60, 55, 50]], np.float32)
                crop[fill > 0] = np.median(dark, axis=0).astype(np.uint8)
                mb = np.maximum(mb, fill)
        crops.append((name, crop, mb))
        rgba = np.dstack([img[y0:y1, x0:x1], m * 255])
        cv2.imwrite(os.path.join(a.out, 'view_%s.png' % name), rgba)   # concept crop + mask, for the gate's comparison

    # atlas: views side by side at one common scale, padded, in a square power-of-two image
    pad = 8
    tot_w = sum(c.shape[1] / up for _, c, _ in crops) + pad * (len(crops) + 1)
    max_h = max(c.shape[0] / up for _, c, _ in crops) + 2 * pad
    k = min(a.atlas / tot_w, a.atlas / max_h)
    atlas = np.zeros((a.atlas, a.atlas, 3), np.uint8)
    x = pad * k
    for name, crop, m in crops:
        cw, ch = max(1, int(round(crop.shape[1] / up * k))), max(1, int(round(crop.shape[0] / up * k)))
        rs = cv2.resize(crop, (cw, ch), interpolation=cv2.INTER_AREA if cw < crop.shape[1] else cv2.INTER_CUBIC)
        # bleed the colours 6 px outward so mips and seams do not pull in black
        mm = cv2.resize(m * 255, (cw, ch), interpolation=cv2.INTER_NEAREST)
        for _ in range(6):
            dil = cv2.dilate(rs, np.ones((3, 3), np.uint8))
            rs = np.where(mm[..., None] > 0, rs, dil)
            mm = cv2.dilate(mm, np.ones((3, 3), np.uint8))
        ax, ay = int(round(x)), int(round(pad * k))
        atlas[ay:ay + ch, ax:ax + cw] = rs
        views[name]['atlas_box'] = [ax / a.atlas, ay / a.atlas, (ax + cw) / a.atlas, (ay + ch) / a.atlas]  # u0,v0(top),u1,v1
        x += crop.shape[1] / up * k + pad * k
    cv2.imwrite(os.path.join(a.out, 'atlas.png'), atlas)

    dbg = img.copy()
    for name in names:
        v = views[name]
        x0, y0 = v['sheet_box'][:2]
        cv2.polylines(dbg, [np.int32(np.round(np.array(v['poly']) + [x0, y0]))], True, (0, 0, 255), 2)
        for gp in v['glow']:
            cv2.polylines(dbg, [np.int32(np.round(np.array(gp) + [x0, y0]))], True, (0, 200, 0), 1)
    cv2.imwrite(os.path.join(a.out, 'debug_masks.png'), dbg)
    json.dump({'sheet': os.path.abspath(a.sheet), 'background_bgr': bg.tolist(), 'views': views, 'atlas_size': a.atlas,
               'upscale': up, 'atlas_px_per_sheet_px': round(k, 3)},
              open(os.path.join(a.out, 'turnaround.json'), 'w'), indent=1)
    for name in names:
        v = views[name]
        print(f"VIEW {name}: {v['w']}x{v['h']} px, outline {len(v['poly'])} points, glow blobs {len(v['glow'])}")
    print(f"ATLAS {a.atlas}px, upscale x{up}, {k:.2f} atlas px per sheet px")


if __name__ == '__main__':
    main()
