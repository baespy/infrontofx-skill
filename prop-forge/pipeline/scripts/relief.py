"""Relief layers for the turnaround route (ref): turn parts of the design into real geometry.

    python -I relief.py <spec.json>          reads spec.source.relief, writes <source.dir>/relief.json (+ edits atlas.png)

A turnaround is the intersection of silhouettes, so everything inside the outline is flat paint. Each relief layer names a
region of one view and a depth: depth_m > 0 builds a raised piece (screen bezel, side shells, logo), depth_m < 0 cuts a
pocket (recessed panel). propkit.py reads relief.json and builds the pieces. Region sources (pixels of that view, y down):

  {"view": "front", "pick": [x, y], "tol": 30, "fill_holes": true, "shrink_px": 2, "depth_m": 0.04}
        flood fill from a seed point by colour (one connected region: a white shell, a dark screen frame)
  {"view": "front", "rect": [x0, y0, x1, y1], "depth_m": -0.012}
  {"view": "front", "poly": [[x, y], ...], "depth_m": 0.02}
  {"view": "front", "logo": "<path>/mark.png", "box": [x0, y0, x1, y1], "depth_m": 0.035,
   "material": "glow", "hue": 195, "paint": true}
        the outline is the logo file's own alpha (the real mark, not the AI redraw); "paint" composites the mark into
        the atlas at the box (recoloured to "hue" in degrees when given) so the raised piece carries the real artwork

Common keys: "name", "material": "body" (default) or "glow", "flat": true|"median"|"fit" (raised piece with one flat outer face at the most outward or the median hit, or a
plane fitted to the surface under it,
for screens, plates and logos that sit across steps of the body; ref round 3), "bevel_m" (edge bevel of a raised piece, default 0.004),
"eps_px" (outline simplification, default 1.5; outlines are traced at 8x and smoothed, so points are sub-pixel floats). Views: front, back and right (ref; a right layer is also built on the
left side, mirrored like the right view paints both sides, unless "mirror": false).
"""
import os as _os, subprocess as _sp, sys as _sys  # ref: studio-fast runs this tool; STUDIO_FAST=off = the Python below
if __name__ == '__main__' and _os.environ.get('STUDIO_FAST', '') != 'off':
    _exe = _os.environ.get('STUDIO_FAST') or ''
    if _os.path.isfile(_exe):
        _r = _sp.run([_exe, 'relief'] + _sys.argv[1:], capture_output=True)
        # 101 = a Rust panic, "unknown subcommand" = an exe older than this tool: run the Python below instead
        if not (_r.returncode == 101 or b'unknown subcommand' in _r.stderr[:200]):
            _sys.stdout.buffer.write(_r.stdout); _sys.stderr.buffer.write(_r.stderr); _sys.exit(_r.returncode)
import json
import os
import sys

import cv2
import numpy as np
from PIL import Image


SS = 8   # outline supersampling (ref round 3: outlines traced on sheet pixels were stair-stepped in close-ups)


def contour_polys(mask, eps, pre=1):
    """Outer outline + holes of the biggest region, in view px as floats. The mask (at `pre` x view px) is resampled to
    SS x, blurred and re-thresholded so pixel stairs become smooth curves, then simplified at eps view px."""
    m = mask.astype(np.float32) / (255.0 if mask.max() > 1 else 1.0)
    f = SS // pre if SS > pre else 1
    if f > 1:
        m = cv2.resize(m, (m.shape[1] * f, m.shape[0] * f), interpolation=cv2.INTER_LINEAR)
    m = cv2.GaussianBlur(m, (0, 0), 0.6 * SS / 2.0)
    mk = (m > 0.5).astype(np.uint8)
    sc = pre * f
    cs, hier = cv2.findContours(mk, cv2.RETR_CCOMP, cv2.CHAIN_APPROX_NONE)
    if not cs:
        return None, []
    def pts(c):
        return [[round((x + 0.5) / sc - 0.5, 3), round((y + 0.5) / sc - 0.5, 3)] for x, y in cv2.approxPolyDP(c, eps * sc, True)[:, 0, :]]
    outers = [i for i in range(len(cs)) if hier[0][i][3] < 0]
    big = max(outers, key=lambda i: cv2.contourArea(cs[i]))
    holes = [pts(cs[i]) for i in range(len(cs)) if hier[0][i][3] == big and cv2.contourArea(cs[i]) > 30 * sc * sc]
    return pts(cs[big]), holes


def recolor(rgba, hue_deg):
    """Keep the mark's light and shade, move its hue (the brand mark is orange, the kiosk is blue)."""
    a = np.asarray(rgba).astype(np.float32) / 255.0
    hsv = cv2.cvtColor(a[..., :3], cv2.COLOR_RGB2HSV)  # float: H in degrees
    hsv[..., 0] = hue_deg
    rgb = cv2.cvtColor(hsv, cv2.COLOR_HSV2RGB)
    out = np.dstack([rgb, a[..., 3:4]])
    return Image.fromarray((np.clip(out, 0, 1) * 255).astype(np.uint8), 'RGBA')


def layer_region(L, view_img, tdir, ta):
    eps = float(L.get('eps_px', 1.5))
    h, w = view_img.shape[:2]
    if 'poly' in L:
        return [list(map(float, p)) for p in L['poly']], [], None
    if 'rect' in L:
        x0, y0, x1, y1 = L['rect']
        return [[x0, y0], [x1, y0], [x1, y1], [x0, y1]], [], None
    if 'pick' in L:
        x, y = map(int, L['pick'])
        tol = int(L.get('tol', 30))
        img = view_img[..., :3].copy()
        if view_img.shape[2] == 4:              # never leak into the background (a white shell next to a white page)
            img[view_img[..., 3] < 128] = (255, 0, 255)
        mask = np.zeros((h + 2, w + 2), np.uint8)
        cv2.floodFill(img, mask, (x, y), (0, 0, 0), (tol,) * 3, (tol,) * 3, cv2.FLOODFILL_MASK_ONLY | cv2.FLOODFILL_FIXED_RANGE | 8 | (255 << 8))
        m = mask[1:-1, 1:-1]
        m = cv2.morphologyEx(m, cv2.MORPH_CLOSE, np.ones((5, 5), np.uint8))
        if L.get('fill_holes', True):
            cs, _ = cv2.findContours(m, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
            m = np.zeros_like(m)
            cv2.drawContours(m, cs, -1, 255, -1)
        k = int(L.get('shrink_px', 2))
        if k > 0:
            m = cv2.erode(m, np.ones((2 * k + 1, 2 * k + 1), np.uint8))
        outer, holes = contour_polys(m, eps)
        return outer, holes, int(m.sum() // 255)
    if 'logo' in L:
        im = Image.open(L['logo']).convert('RGBA')
        im = im.crop(im.getbbox())
        x0, y0, x1, y1 = L['box']
        k = min((x1 - x0) / im.width, (y1 - y0) / im.height)
        nw, nh = max(4, int(im.width * k)), max(4, int(im.height * k))
        ox, oy = x0 + ((x1 - x0) - nw) / 2.0, y0 + ((y1 - y0) - nh) / 2.0
        hi = im.resize((nw * SS, nh * SS), Image.LANCZOS)    # trace the mark at SS x, not at sheet px
        im = im.resize((nw, nh), Image.LANCZOS)
        alpha = (np.asarray(im)[..., 3] > 128).astype(np.uint8) * 255
        outer, holes = contour_polys((np.asarray(hi)[..., 3] > 128).astype(np.uint8), max(0.4, eps * 0.3), pre=SS)
        outer = [[ox + px, oy + py] for px, py in outer]
        holes = [[[ox + px, oy + py] for px, py in hp] for hp in holes]
        if L.get('paint', True):
            mark = recolor(im, float(L['hue'])) if 'hue' in L else im
            paint_atlas(tdir, ta, L['view'], mark, ox, oy)
        return outer, holes, int(alpha.sum() // 255)
    raise SystemExit('relief layer needs pick, rect, poly or logo: %s' % L)


def paint_atlas(tdir, ta, view, mark, ox, oy):
    """Composite the mark into the atlas cell of this view (view px -> atlas px), so the raised piece shows it."""
    v = ta['views'][view]
    path = os.path.join(tdir, 'atlas.png')
    orig = os.path.join(tdir, 'atlas_orig.png')
    if not os.path.exists(orig):            # always paint onto the untouched atlas: re-runs do not stack
        Image.open(path).save(orig)
    atlas = Image.open(orig).convert('RGBA')
    A = atlas.width
    u0, v0, u1, v1 = v['atlas_box']
    sx, sy = (u1 - u0) * A / v['w'], (v1 - v0) * A / v['h']
    m = mark.resize((max(1, int(mark.width * sx)), max(1, int(mark.height * sy))), Image.LANCZOS)
    atlas.alpha_composite(m, (int(u0 * A + ox * sx), int(v0 * A + oy * sy)))
    atlas.convert('RGB').save(path)


def main():
    if len(sys.argv) != 2:
        raise SystemExit(__doc__)
    spec = json.load(open(sys.argv[1], encoding='utf-8'))
    src = spec['source']
    tdir = src['dir']
    ta = json.load(open(os.path.join(tdir, 'turnaround.json'), encoding='utf-8'))
    orig = os.path.join(tdir, 'atlas_orig.png')
    if os.path.exists(orig):
        Image.open(orig).save(os.path.join(tdir, 'atlas.png'))
    out, dbg = [], {}
    for i, L in enumerate(src.get('relief', [])):
        view = L.get('view', 'front')
        assert view in ('front', 'back', 'right'), 'relief views: front, back, right (right is mirrored onto the left side unless "mirror": false)'
        if view not in dbg:
            dbg[view] = cv2.cvtColor(np.asarray(Image.open(os.path.join(tdir, 'view_%s.png' % view)).convert('RGB')), cv2.COLOR_RGB2BGR)
        vimg = np.asarray(Image.open(os.path.join(tdir, 'view_%s.png' % view)).convert('RGBA'))
        outer, holes, area = layer_region(L, vimg, tdir, ta)
        assert outer and len(outer) >= 3, 'relief layer %d (%s) found no region' % (i, L.get('name', ''))
        rec = {'name': L.get('name', 'relief%d' % i), 'view': view, 'outer': outer, 'holes': holes,
               'depth_m': float(L['depth_m']), 'material': L.get('material', 'body'), 'bevel_m': float(L.get('bevel_m', 0.004)),
               'mirror': bool(L.get('mirror', True)), 'flat': L['flat'] if L.get('flat') in ('median', 'fit') else bool(L.get('flat', False))}
        out.append(rec)
        col = (0, 200, 0) if rec['depth_m'] > 0 else (0, 0, 230)
        cv2.polylines(dbg[view], [np.int32(np.round(np.array(outer)))], True, col, 2)
        for hp in holes:
            cv2.polylines(dbg[view], [np.int32(np.round(np.array(hp)))], True, (200, 0, 200), 1)
        print('RELIEF', rec['name'], view, 'depth %.3f' % rec['depth_m'], 'points', len(outer), 'holes', len(holes), 'area_px', area)
    json.dump({'layers': out}, open(os.path.join(tdir, 'relief.json'), 'w'), indent=1)
    for view, im in dbg.items():
        cv2.imwrite(os.path.join(tdir, 'debug_relief_%s.png' % view), im)


if __name__ == '__main__':
    main()
