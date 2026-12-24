"""paint a livery directly on a car's UV template, panel by panel, in layers.
Inputs come from uvpos.py + uvraster.py (<map>.npz: per-texel object id, car-space position, normal).
Car space: x right, y forward, z up (GTA). Every colour edge is either a UV island edge (= a real panel gap)
or a 3D rule (height / distance along the body) so stripes meet exactly across door gaps.
Text and logos are stamped in UV space through a local affine fit UV <- panel(right, up), so they are never
mirrored or stretched by the unwrap; stretch is reported (> 10 % = warning)."""
import numpy as np
from PIL import Image, ImageDraw, ImageFont
from scipy import ndimage


def hexrgb(h):
    h = h.lstrip("#")
    return np.array([int(h[i:i + 2], 16) for i in (0, 2, 4)], np.float32) / 255


class Canvas:
    def __init__(self, npz, base="#FFFFFF"):
        d = np.load(npz)
        self.obj, self.pos, self.nrm = d["obj"], d["pos"], d["nrm"]
        self.names = [str(n) for n in d["names"]]
        self.S = self.obj.shape[0]
        self.island = self.obj >= 0
        self.shared = d["shared"] if "shared" in d.files else np.zeros_like(self.island)
        self.img = np.ones((self.S, self.S, 3), np.float32) * hexrgb(base)
        self.warn = []

    def mask(self, *names):
        m = np.zeros_like(self.island)
        for n in names:
            if n in self.names:
                m |= self.obj == self.names.index(n)
        return m

    def fill(self, mask, color, alpha=1.0):
        a = (mask.astype(np.float32) if mask.dtype == bool else mask) * alpha
        self.img = self.img * (1 - a[..., None]) + hexrgb(color) * a[..., None]

    def soft(self, field, edge):
        """coverage of field < edge (field in metres), anti-aliased over ~1 texel"""
        g = np.hypot(*np.gradient(field))
        g = np.clip(np.where(self.island, g, 0), 1e-5, 0.02)
        return np.clip(0.5 + (edge - field) / g, 0, 1) * self.island

    def band(self, field, lo, hi, within):
        return self.soft(field, hi) * (1 - self.soft(field, lo)) * within

    # ---- stamps -------------------------------------------------------------------------------------------
    def frame(self, n, up_hint):
        n = np.asarray(n, np.float64); n /= np.linalg.norm(n)
        up = np.asarray(up_hint, np.float64); up = up - up.dot(n) * n; up /= np.linalg.norm(up)
        right = np.cross(up, n)
        return right, up

    def stamp(self, rgba, mask, center, width_m, up_hint=(0, 0, 1), normal=None, radius=None, clip=True, label="", mode="surface"):
        """Draw RGBA image (PIL) on the panel(s) in `mask`, centred at 3D point `center`, `width_m` wide."""
        c = np.asarray(center, np.float64)
        h_m = width_m * rgba.height / rgba.width
        r = radius or max(width_m, h_m) * 0.75
        near = mask & (np.linalg.norm(self.pos - c, axis=2) < r)
        ys, xs = np.nonzero(near)
        if self.shared[ys, xs].mean() > 0.02 if len(xs) else False:
            self.warn.append(f"{label}: {self.shared[ys, xs].mean():.0%} of texels shared by another part/side (mirrored UV): decal shows reversed there")
        if len(xs) < 50:
            self.warn.append(f"{label}: only {len(xs)} texels near centre"); return
        nn = np.asarray(normal if normal is not None else self.nrm[ys, xs].mean(0), np.float64); nn /= np.linalg.norm(nn)
        keep = self.nrm[ys, xs] @ nn > 0.75  # only texels facing like the panel: a wrap-around lip would poison the fit
        ys, xs = ys[keep], xs[keep]
        if len(xs) < 50:
            self.warn.append(f"{label}: only {len(xs)} facing texels"); return
        P = self.pos[ys, xs].astype(np.float64)
        right, up = self.frame(nn, up_hint)
        st = np.c_[(P - c) @ right, (P - c) @ up, np.ones(len(P))]
        # affine fit: pixel (x,y) = st @ A
        A, *_ = np.linalg.lstsq(st, np.c_[xs + 0.5, ys + 0.5], rcond=None)
        J = A[:2].T  # d(px)/d(s,t)
        res = np.sqrt(((st @ A - np.c_[xs + 0.5, ys + 0.5]) ** 2).sum(1).mean())
        if res > 3:
            self.warn.append(f"{label}: affine fit residual {res:.1f}px (curved or split island)")
        sv = np.linalg.svd(J, compute_uv=False)
        stretch = sv[0] / sv[1] - 1
        if stretch > 0.10:
            self.warn.append(f"{label}: UV stretch {stretch:.0%}")
        if mode == "surface":
            return self._surface(rgba, mask if clip else self.island, c, right, up, width_m, h_m, r, sv, stretch)
        # mode "affine": map stamp pixel (u,v) -> (s,t): s = (u/W - .5)*width, t = (.5 - v/H)*h  -> canvas pixel
        W, H = rgba.size
        M = np.array([[width_m / W, 0, -width_m / 2], [0, -h_m / H, h_m / 2], [0, 0, 1]])
        T = np.eye(3); T[:2, :2] = J; T[:2, 2] = A[2]
        full = T @ M  # stamp px -> canvas px
        inv = np.linalg.inv(full)
        lay = rgba.transform((self.S, self.S), Image.AFFINE, tuple(inv[:2].ravel()), resample=Image.BICUBIC)
        a = np.asarray(lay, np.float32) / 255
        cov = a[..., 3] * (mask if clip else self.island)
        self.img = self.img * (1 - cov[..., None]) + a[..., :3] * cov[..., None]
        return stretch

    def _surface(self, rgba, mask, c, right, up, width_m, h_m, r, sv, stretch):
        """per-texel decal: every texel of the panel samples the art at its own 3D (right, up) coordinates, so the decal
        is continuous on the real surface (no kink at a crease, unlike one affine fit). Art is pre-shrunk to ~2 px per
        texel so the bilinear sample does not alias."""
        texel_m = 1.0 / sv.mean()  # metres per texel
        W = max(8, int(round(width_m / texel_m * 2))); H = max(8, int(round(W * rgba.height / rgba.width)))
        a = np.asarray(rgba.convert("RGBA").resize((W, H), Image.LANCZOS), np.float32) / 255
        a[..., :3] *= a[..., 3:]  # premultiply so the bilinear edge does not darken
        n = np.cross(right, up)  # outward normal; texels facing away (wrapped edges, inner lips) get nothing
        ys, xs = np.nonzero(mask & (np.linalg.norm(self.pos - c, axis=2) < r * 1.6) & (self.nrm @ n > 0.3))
        d = self.pos[ys, xs].astype(np.float64) - c
        u = (d @ right / width_m + 0.5) * W - 0.5
        v = (0.5 - d @ up / h_m) * H - 0.5
        ok = (u > -1) & (u < W) & (v > -1) & (v < H)
        ys, xs, u, v = ys[ok], xs[ok], u[ok], v[ok]
        u0 = np.floor(u).astype(int); v0 = np.floor(v).astype(int); fu = (u - u0)[:, None]; fv = (v - v0)[:, None]
        def px(uu, vv):
            inside = (uu >= 0) & (uu < W) & (vv >= 0) & (vv < H)
            out = np.zeros((len(uu), 4), np.float32)
            out[inside] = a[vv[inside], uu[inside]]
            return out
        smp = (px(u0, v0) * (1 - fu) * (1 - fv) + px(u0 + 1, v0) * fu * (1 - fv)
               + px(u0, v0 + 1) * (1 - fu) * fv + px(u0 + 1, v0 + 1) * fu * fv)
        al = smp[:, 3:]
        self.img[ys, xs] = self.img[ys, xs] * (1 - al) + smp[:, :3]
        return stretch

    # ---- output ---------------------------------------------------------------------------------------------
    def dilate(self, px=16):
        """push island colours into empty texels so mips never pull the background into a seam"""
        idx = ndimage.distance_transform_edt(~self.island, return_distances=False, return_indices=True)
        out = self.img[idx[0], idx[1]]
        far = ndimage.distance_transform_edt(~self.island) > px
        out[far] = self.img[far]
        self.img = np.where(self.island[..., None], self.img, out)

    def save(self, path):
        Image.fromarray((np.clip(self.img, 0, 1) * 255 + 0.5).astype(np.uint8)).save(path)


def text_img(txt, font, size, color="#FFFFFF", track=0.0, pad=4, stroke=0, stroke_color=None):
    f = ImageFont.truetype(font, size)
    # measure with tracking
    widths = [f.getbbox(ch)[2] - f.getbbox(ch)[0] if ch != " " else size * 0.28 for ch in txt]
    adv = [f.getlength(ch) for ch in txt]
    W = int(sum(adv) + track * size * (len(txt) - 1) + 2 * pad + 2 * stroke)
    asc, desc = f.getmetrics()
    H = asc + desc + 2 * pad + 2 * stroke
    im = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    x = pad + stroke
    for ch, a in zip(txt, adv):
        d.text((x, pad + stroke), ch, font=f, fill=color, stroke_width=stroke, stroke_fill=stroke_color or color)
        x += a + track * size
    return im.crop(im.getbbox())


if __name__ == "__main__":
    # self-check: a flat side panel (normal -x) whose UV island is mirrored in u; a stamp whose left half is red must
    # land with red toward car-front (+y) side as seen from the left, i.e. the stamp is not mirrored by the island.
    import tempfile, os
    S = 256
    yy, xx = np.mgrid[0:S, 0:S]
    pos = np.zeros((S, S, 3), np.float32)
    pos[..., 0] = -1; pos[..., 1] = (xx / S - 0.5); pos[..., 2] = (0.5 - yy / S)  # u grows toward +y (front)
    obj = np.zeros((S, S), np.int16); nrm = np.zeros((S, S, 3), np.float32); nrm[..., 0] = -1
    f = os.path.join(tempfile.gettempdir(), "livery_selftest.npz")
    np.savez(f, obj=obj, pos=pos, nrm=nrm, names=np.array(["panel"]))
    cv = Canvas(f, "#000000")
    st = Image.new("RGBA", (200, 100), (0, 0, 255, 255)); ImageDraw.Draw(st).rectangle([0, 0, 99, 99], fill=(255, 0, 0, 255))
    cv.stamp(st, cv.mask("panel"), (-1, 0, 0), 0.5, normal=(-1, 0, 0), label="t")
    row = cv.img[S // 2]
    red_x = np.nonzero(row[:, 0] > 0.5)[0].mean(); blue_x = np.nonzero(row[:, 2] > 0.5)[0].mean()
    # seen from the left (-x) the reader's left is car-front (+y) = larger u here
    assert red_x > blue_x, (red_x, blue_x)
    assert abs((row[:, 0] > 0.5).sum() - (row[:, 2] > 0.5).sum()) < 6, "stamp stretched"
    print("livery selftest ok")
