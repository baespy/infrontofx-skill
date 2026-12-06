"""weapon-forge V2: Clean Pro-Studio Molded Weapon Forge & Pure-NumPy Vector Decal Engine.

Trained from commercial FiveM top-studio references (arcade_set, clean_scifi, mono_street,
street-arcade, luxury minimal):
  - Compact real-weapon silhouettes (Poolcue max r <= 0.022m, ZERO oversized mage-staff toppers;
    Bottle-Knife streamlined integrated bolster, ZERO oversized fantasy broadsword wings)
  - Smooth 2-segment molded rounded bevels (1.4-2.4 mm ABS/CNC fillets) + crisp dark AO seams
  - Silky noise-free satin vinyl, ribbed rubber grip, glossy puffy 3D emblem medallions,
    and smooth metallic anodized sunset-fade blades
  - Pure-NumPy Anti-Aliased SDF 2D Vector Graphic Decal & Typography Canvas (no Pillow needed!)
  - Full Cycles EMIT bake (1024/2048) + DXT5 DDS + Dual 96x96 Icons + GTA V Skeleton + .ydr/.ytd

Usage:
  blender -t 10 -b --factory-startup --python-exit-code 1 -P clean_forge.py -- \
      --spec weapon_<id>/source/spec.json --out weapon_<id>/source \
      [--preview] [--bake 1024] [--icons] [--ydr weapon_<id>/stream] [--samples 32]
"""

import argparse
import json
import math
import os
import struct
import sys
import zlib

import bmesh
import bpy
import numpy as np
from mathutils import Euler, Matrix, Vector

TAU = math.tau

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
if SCRIPT_DIR not in sys.path:
    sys.path.insert(0, SCRIPT_DIR)


def hex_srgb(value):
    v = value.strip().lstrip("#")
    return (int(v[0:2], 16) / 255.0, int(v[2:4], 16) / 255.0, int(v[4:6], 16) / 255.0)


def hex_linear(value):
    r, g, b = hex_srgb(value)
    to_l = lambda c: c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4
    return (to_l(r), to_l(g), to_l(b), 1.0)


def xform(loc=(0, 0, 0), rot=(0, 0, 0), scale=1.0):
    s = (scale, scale, scale) if isinstance(scale, (int, float)) else scale
    return Matrix.LocRotScale(
        Vector(loc),
        Euler([math.radians(a) for a in rot], "XYZ"),
        Vector(s),
    )


def save_rgba_png(path, rgba_u8):
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    h, w, _ = rgba_u8.shape
    raw = b"".join(b"\x00" + rgba_u8[y].tobytes() for y in range(h))
    comp = zlib.compress(raw, level=6)

    def chunk(tag, data):
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    ihdr = struct.pack(">IIBBBBB", w, h, 8, 6, 0, 0, 0)
    data = b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) + chunk(b"IDAT", comp) + chunk(b"IEND", b"")
    with open(path, "wb") as fh:
        fh.write(data)


# ---------------------------------------------------------------------------
# Pure-NumPy Anti-Aliased SDF 2D Graphic Decal & Typography Engine
# ---------------------------------------------------------------------------

FONT_5X7 = {
    "0": ["01110", "10001", "10011", "10101", "11001", "10001", "01110"],
    "1": ["00100", "01100", "00100", "00100", "00100", "00100", "01110"],
    "2": ["01110", "10001", "00001", "00110", "01000", "10000", "11111"],
    "3": ["11110", "00001", "00001", "01110", "00001", "00001", "11110"],
    "4": ["00010", "00110", "01010", "10010", "11111", "00010", "00010"],
    "5": ["11111", "10000", "11110", "00001", "00001", "10001", "01110"],
    "6": ["01110", "10000", "11110", "10001", "10001", "10001", "01110"],
    "7": ["11111", "00001", "00010", "00100", "01000", "01000", "01000"],
    "8": ["01110", "10001", "10001", "01110", "10001", "10001", "01110"],
    "9": ["01110", "10001", "10001", "01111", "00001", "00010", "01100"],
    "A": ["01110", "10001", "10001", "11111", "10001", "10001", "10001"],
    "B": ["11110", "10001", "10001", "11110", "10001", "10001", "11110"],
    "C": ["01111", "10000", "10000", "10000", "10000", "10000", "01111"],
    "D": ["11110", "10001", "10001", "10001", "10001", "10001", "11110"],
    "E": ["11111", "10000", "10000", "11110", "10000", "10000", "11111"],
    "F": ["11111", "10000", "10000", "11110", "10000", "10000", "10000"],
    "G": ["01111", "10000", "10000", "10111", "10001", "10001", "01111"],
    "H": ["10001", "10001", "10001", "11111", "10001", "10001", "10001"],
    "I": ["01110", "00100", "00100", "00100", "00100", "00100", "01110"],
    "K": ["10001", "10010", "10100", "11000", "10100", "10010", "10001"],
    "L": ["10000", "10000", "10000", "10000", "10000", "10000", "11111"],
    "M": ["10001", "11011", "10101", "10001", "10001", "10001", "10001"],
    "N": ["10001", "11001", "10101", "10011", "10001", "10001", "10001"],
    "O": ["01110", "10001", "10001", "10001", "10001", "10001", "01110"],
    "P": ["11110", "10001", "10001", "11110", "10000", "10000", "10000"],
    "R": ["11110", "10001", "10001", "11110", "10100", "10010", "10001"],
    "S": ["01111", "10000", "10000", "01110", "00001", "00001", "11110"],
    "T": ["11111", "00100", "00100", "00100", "00100", "00100", "00100"],
    "U": ["10001", "10001", "10001", "10001", "10001", "10001", "01110"],
    "V": ["10001", "10001", "10001", "10001", "10001", "01010", "00100"],
    "W": ["10001", "10001", "10001", "10101", "10101", "11011", "10001"],
    "X": ["10001", "10001", "01010", "00100", "01010", "10001", "10001"],
    "Y": ["10001", "10001", "01010", "00100", "00100", "00100", "00100"],
    "Z": ["11111", "00001", "00010", "00100", "01000", "10000", "11111"],
    "!": ["00100", "00100", "00100", "00100", "00100", "00000", "00100"],
    "-": ["00000", "00000", "00000", "11111", "00000", "00000", "00000"],
    "/": ["00001", "00010", "00010", "00100", "01000", "01000", "10000"],
    " ": ["00000", "00000", "00000", "00000", "00000", "00000", "00000"],
}


class GraphicCanvas:
    """Anti-aliased pure-numpy 2D vector graphic decal & sticker renderer (UV-ready)."""

    def __init__(self, w=1024, h=1024, bg_hex="#f3ddc1"):
        self.w = w
        self.h = h
        bg = hex_srgb(bg_hex)
        self.rgb = np.zeros((h, w, 3), dtype=np.float32)
        self.rgb[..., 0], self.rgb[..., 1], self.rgb[..., 2] = bg
        self.yy, self.xx = np.mgrid[0:h, 0:w].astype(np.float32)
        self.u = (self.xx + 0.5) / w
        self.v = 1.0 - (self.yy + 0.5) / h  # Blender UV convention: V=0 bottom, V=1 top

    def blend(self, mask, color_hex, alpha=1.0):
        m = np.clip(mask * alpha, 0.0, 1.0)[..., None]
        col = np.array(hex_srgb(color_hex), dtype=np.float32)[None, None, :]
        self.rgb = self.rgb * (1.0 - m) + col * m

    def rect(self, u0, v0, u1, v1, color_hex, radius=0.0, border_hex=None, border_w=0.004):
        uc, vc = 0.5 * (u0 + u1), 0.5 * (v0 + v1)
        hw, hh = 0.5 * abs(u1 - u0), 0.5 * abs(v1 - v0)
        dx = np.abs(self.u - uc) - max(0.0, hw - radius)
        dy = np.abs(self.v - vc) - max(0.0, hh - radius)
        outside = np.hypot(np.maximum(dx, 0.0), np.maximum(dy, 0.0))
        inside = np.minimum(np.maximum(dx, dy), 0.0)
        sdf = outside + inside - radius
        aa = 1.4 / float(min(self.w, self.h))
        fill_m = np.clip(0.5 - sdf / aa, 0.0, 1.0)
        self.blend(fill_m, color_hex)
        if border_hex:
            ring_m = np.clip(0.5 - (np.abs(sdf) - border_w * 0.5) / aa, 0.0, 1.0)
            self.blend(ring_m, border_hex)

    def circle(self, uc, vc, r, color_hex, border_hex=None, border_w=0.004, aspect_v=1.0):
        sdf = np.hypot(self.u - uc, (self.v - vc) * aspect_v) - r
        aa = 1.4 / float(min(self.w, self.h))
        self.blend(np.clip(0.5 - sdf / aa, 0.0, 1.0), color_hex)
        if border_hex:
            self.blend(np.clip(0.5 - (np.abs(sdf) - border_w * 0.5) / aa, 0.0, 1.0), border_hex)

    def star(self, uc, vc, r_out, r_in, points, color_hex, border_hex=None, rot_deg=0.0, aspect_v=1.0):
        dx = self.u - uc
        dy = (self.v - vc) * aspect_v
        dist = np.hypot(dx, dy)
        ang = np.arctan2(dy, dx) - math.radians(rot_deg + 90.0)
        sector = TAU / float(points)
        a_mod = np.abs(((ang % sector) + sector) % sector - sector * 0.5)
        t = a_mod / (sector * 0.5)
        r_edge = r_out * (1.0 - t) + r_in * t
        sdf = dist - r_edge
        aa = 1.6 / float(min(self.w, self.h))
        self.blend(np.clip(0.5 - sdf / aa, 0.0, 1.0), color_hex)
        if border_hex:
            self.blend(np.clip(0.5 - (np.abs(sdf) - 0.0035) / aa, 0.0, 1.0), border_hex)

    def hazard_stripes(self, u0, v0, u1, v1, color_a, color_b, period=0.035, angle_deg=45.0, aspect_v=1.0):
        in_box = (self.u >= u0) & (self.u <= u1) & (self.v >= v0) & (self.v <= v1)
        ca, sa = math.cos(math.radians(angle_deg)), math.sin(math.radians(angle_deg))
        proj = (self.u * ca + self.v * aspect_v * sa) / period
        frac = proj - np.floor(proj)
        stripe = np.clip((0.5 - np.abs(frac - 0.25)) * 28.0, 0.0, 1.0)
        self.blend(in_box.astype(np.float32), color_b)
        self.blend(in_box.astype(np.float32) * stripe, color_a)

    def checker_band(self, u0, v0, u1, v1, color_a, color_b, cell_u=0.045, aspect_v=1.0):
        """Aspect-corrected crisp 2x2 racing / streetwear checkered flag band."""
        in_box = (self.u >= u0) & (self.u <= u1) & (self.v >= v0) & (self.v <= v1)
        iu = np.floor((self.u - u0) / max(1e-4, cell_u)).astype(np.int32)
        iv = np.floor(((self.v - v0) * aspect_v) / max(1e-4, cell_u)).astype(np.int32)
        chk = ((iu + iv) & 1).astype(np.float32)
        self.blend(in_box.astype(np.float32), color_b)
        self.blend(in_box.astype(np.float32) * chk, color_a)

    def halftone_band(self, u0, v0, u1, v1, color_hex, pitch=0.018, fade_axis="v", aspect_v=1.0):
        in_box = (self.u >= u0) & (self.u <= u1) & (self.v >= v0) & (self.v <= v1)
        gu = ((self.u / pitch) % 1.0) - 0.5
        gv = (((self.v * aspect_v) / pitch) % 1.0) - 0.5
        if fade_axis == "v":
            t = np.clip((self.v - v0) / max(1e-4, v1 - v0), 0.0, 1.0)
        else:
            t = np.clip((self.u - u0) / max(1e-4, u1 - u0), 0.0, 1.0)
        rad = 0.42 * t
        dot = np.clip((rad - np.hypot(gu, gv)) * 18.0, 0.0, 1.0)
        self.blend(in_box.astype(np.float32) * dot, color_hex)

    def caution_badge(self, uc, vc, size, fill_hex="#ffd43b", border_hex="#181a22", aspect_v=1.0):
        dx = self.u - uc
        dy = (self.v - vc) * aspect_v
        s = size
        d1 = -dy - s * 0.45
        d2 = (dx * 0.866 + dy * 0.5) - s * 0.45
        d3 = (-dx * 0.866 + dy * 0.5) - s * 0.45
        sdf = np.maximum(np.maximum(d1, d2), d3)
        aa = 1.6 / float(min(self.w, self.h))
        self.blend(np.clip(0.5 - (sdf - 0.005) / aa, 0.0, 1.0), border_hex)
        self.blend(np.clip(0.5 - sdf / aa, 0.0, 1.0), fill_hex)
        bar = (np.abs(dx) < s * 0.08) & (dy > -s * 0.08) & (dy < s * 0.34)
        dot = np.hypot(dx, dy + s * 0.24) < s * 0.085
        self.blend((bar | dot).astype(np.float32), border_hex)

    def bolt_badge(self, uc, vc, size, fill_hex="#24f0ff", border_hex="#181a22", aspect_v=1.0):
        dx = (self.u - uc) / size
        dy = ((self.v - vc) * aspect_v) / size
        upper = (dy >= 0.0) & (dy <= 0.9) & (dx >= -0.35 + dy * 0.25) & (dx <= 0.15 + dy * 0.25)
        lower = (dy <= 0.12) & (dy >= -0.9) & (dx >= -0.15 + dy * 0.25) & (dx <= 0.35 + dy * 0.25)
        self.circle(uc, vc, size * 1.08, border_hex, aspect_v=aspect_v)
        self.circle(uc, vc, size * 0.94, "#ffffff", aspect_v=aspect_v)
        self.blend((upper | lower).astype(np.float32), fill_hex)

    def no_badge(self, uc, vc, size, ring_hex="#ff3a98", bg_hex="#f3ddc1", ink_hex="#181a22", aspect_v=1.0):
        self.circle(uc, vc, size, ink_hex, aspect_v=aspect_v)
        self.circle(uc, vc, size * 0.86, bg_hex, aspect_v=aspect_v)
        self.circle(uc, vc, size * 0.72, ring_hex, aspect_v=aspect_v)
        self.circle(uc, vc, size * 0.54, bg_hex, aspect_v=aspect_v)
        dx = self.u - uc
        dy = (self.v - vc) * aspect_v
        slash = (np.abs(dx + dy) < size * 0.14) & (np.hypot(dx, dy) < size * 0.64)
        self.blend(slash.astype(np.float32), ring_hex)

    def text(self, text_str, u0, v0, cell_u, cell_v, color_hex, vertical=False, spacing=1.35):
        s = text_str.upper()
        for idx, ch in enumerate(s):
            grid = FONT_5X7.get(ch, FONT_5X7[" "])
            for r, row in enumerate(grid):
                for c, bit in enumerate(row):
                    if bit == "1":
                        if vertical:
                            cu = u0 + c * cell_u
                            cv = v0 - idx * (7.0 * cell_v * spacing) - r * cell_v
                        else:
                            cu = u0 + idx * (5.0 * cell_u * spacing) + c * cell_u
                            cv = v0 - r * cell_v
                        mask = (
                            (self.u >= cu)
                            & (self.u <= cu + cell_u * 1.05)
                            & (self.v <= cv)
                            & (self.v >= cv - cell_v * 1.05)
                        )
                        self.blend(mask.astype(np.float32), color_hex)

    def save(self, path):
        u8 = np.empty((self.h, self.w, 4), dtype=np.uint8)
        u8[..., :3] = np.clip(np.round(self.rgb * 255.0), 0, 255).astype(np.uint8)
        u8[..., 3] = 255
        save_rgba_png(path, u8)
        return path


def build_street_arcade_atlas(out_dir, spec):
    """Render aspect-matched crisp pure-numpy 1024x1024 graphic atlases for clean_forge:
       1. <id>_poolcue_atlas.png — aspect-corrected (1:5.5) cylindrical streetwear decals for Poolcue!
       2. <id>_blade_atlas.png   — aspect-corrected (1:4.2) crisp spine armor decals for Bottle Knife!
       3. <id>_fade_blade.png    — silky gold -> coral -> hot-pink -> deep-violet anodized steel fade!
    """
    pal = spec.get("palette", {})
    cream = pal.get("primary", "#f3ddc1")
    pink = pal.get("accent", "#ff3a98")
    dark = pal.get("grip", "#181a22")
    yellow = pal.get("sticker_yellow", "#ffd43b")
    cyan = pal.get("glow", "#29e8ff")
    violet = pal.get("blade_violet", "#5528f0")
    gold = pal.get("blade_gold", "#ffc247")
    tag_short = spec.get("tag", "PLAY")[:4]
    use_checker = bool(spec.get("style", {}).get("checker", False))

    # --- 1. Poolcue Cylindrical Decal Atlas (real surface aspect ~5.5:1 V vs U -> aspect_v = 5.4!) ---
    # Lower visible sleeve Z=0.122..0.355 -> V=0.000..0.448 | Upper grip covers V=0.448..0.679 | Upper barrel V=0.679..1.000
    av_p = 5.4
    cp = GraphicCanvas(1024, 1024, bg_hex=cream)
    cp.rect(0.0, 0.000, 1.0, 0.068, dark)
    if use_checker:
        cp.checker_band(0.0, 0.068, 1.0, 0.126, dark, "#ffffff", cell_u=0.048, aspect_v=av_p)
    else:
        cp.hazard_stripes(0.0, 0.068, 1.0, 0.126, dark, yellow, period=0.10, angle_deg=45.0, aspect_v=av_p)
    cp.rect(0.0, 0.126, 1.0, 0.135, dark)
    cp.rect(0.0, 0.135, 1.0, 0.620, cream)
    cp.halftone_band(0.0, 0.620, 1.0, 0.680, pink, pitch=0.045, fade_axis="v", aspect_v=av_p)
    cp.rect(0.0, 0.680, 1.0, 0.905, pink)
    if use_checker:
        cp.checker_band(0.0, 0.905, 1.0, 0.958, dark, "#ffffff", cell_u=0.045, aspect_v=av_p)
    else:
        cp.hazard_stripes(0.0, 0.905, 1.0, 0.958, dark, cream, period=0.09, angle_deg=-45.0, aspect_v=av_p)
    cp.rect(0.0, 0.958, 1.0, 1.000, dark)
    for vy in (0.135, 0.680, 0.903):
        cp.rect(0.0, vy - 0.0025, 1.0, vy + 0.0025, dark)

    # Front (-Y -> U~0.25) and Back (+Y -> U~0.75) clean undistorted street-arcade decals!
    for cu in (0.25, 0.75):
        # Clean pill badge "PLAY" in lower cream barrel zone (V=0.160..0.205, crisp 4:3 letter aspect!)
        cp.rect(cu - 0.13, 0.162, cu + 0.13, 0.204, "#ffffff", radius=0.007, border_hex=dark, border_w=0.004)
        cp.text(tag_short, cu - 0.102, 0.193, 0.0084, 0.0024, dark, spacing=1.24)
        # Undistorted circular/triangular arcade badges stacked cleanly below collar
        cp.caution_badge(cu - 0.056, 0.255, 0.068, fill_hex=yellow, border_hex=dark, aspect_v=av_p)
        cp.no_badge(cu + 0.068, 0.255, 0.056, ring_hex=pink, bg_hex="#ffffff", ink_hex=dark, aspect_v=av_p)
        # Clean micro-barcode strip
        for k in range(8):
            bw = 0.009 if k % 2 == 0 else 0.017
            cp.rect(cu - 0.11 + k * 0.029, 0.305, cu - 0.11 + k * 0.029 + bw, 0.332, dark)
        # Compact "01" racing pill positioned safely below the silver collar ring (V=0.358..0.398 << 0.448!)
        cp.rect(cu - 0.085, 0.358, cu + 0.085, 0.398, dark, radius=0.006)
        cp.text("01", cu - 0.052, 0.388, 0.0095, 0.0025, yellow, spacing=1.35)
        # Hot-Pink upper barrel stickers (V: 0.70..0.89)
        cp.star(cu - 0.054, 0.752, 0.068, 0.030, 5, yellow, border_hex=dark, rot_deg=12, aspect_v=av_p)
        cp.bolt_badge(cu + 0.065, 0.752, 0.054, fill_hex=cyan, border_hex=dark, aspect_v=av_p)
        cp.rect(cu - 0.105, 0.822, cu + 0.105, 0.862, dark, radius=0.006)
        cp.text("1UP", cu - 0.075, 0.852, 0.0085, 0.0025, "#ffffff", spacing=1.30)

    pool_atlas_path = os.path.join(out_dir, f"{spec['id']}_poolcue_atlas.png")
    cp.save(pool_atlas_path)

    # --- 2. Knife Spine Armor Decal Atlas (width ~15.5mm vs length ~134.5mm -> real aspect ~8.5:1!) ---
    av_b = 8.4
    cb = GraphicCanvas(1024, 1024, bg_hex=cream)
    cb.rect(0.0, 0.00, 1.0, 0.06, dark)
    if use_checker:
        cb.checker_band(0.0, 0.06, 1.0, 0.165, dark, "#ffffff", cell_u=0.16, aspect_v=av_b)
    else:
        cb.hazard_stripes(0.0, 0.06, 1.0, 0.165, dark, yellow, period=0.14, angle_deg=45.0, aspect_v=av_b)
    cb.rect(0.0, 0.165, 1.0, 0.178, dark)
    cb.rect(0.0, 0.178, 1.0, 0.64, cream)
    cb.halftone_band(0.0, 0.64, 1.0, 0.71, pink, pitch=0.08, fade_axis="v", aspect_v=av_b)
    cb.rect(0.0, 0.71, 1.0, 0.94, pink)
    cb.rect(0.0, 0.94, 1.0, 1.00, dark)
    # Clean crisp vertically-stacked arcade badges with true 1:1 physical proportions on the spine plate!
    cb.rect(0.12, 0.235, 0.88, 0.305, "#ffffff", radius=0.012, border_hex=dark, border_w=0.007)
    cb.text(tag_short, 0.19, 0.285, 0.025, 0.0040, dark, spacing=1.24)
    cb.caution_badge(0.50, 0.435, 0.31, fill_hex=yellow, border_hex=dark, aspect_v=av_b)
    cb.no_badge(0.50, 0.565, 0.26, ring_hex=pink, bg_hex="#ffffff", ink_hex=dark, aspect_v=av_b)
    cb.star(0.50, 0.820, 0.32, 0.145, 5, yellow, border_hex=dark, rot_deg=15, aspect_v=av_b)
    blade_atlas_path = os.path.join(out_dir, f"{spec['id']}_blade_atlas.png")
    cb.save(blade_atlas_path)

    # --- 3. Silky Metallic Anodized Sunset-Fade Blade Texture (V: 0 root -> 1 tip) ---
    w, h = 512, 1024
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    u = (xx + 0.5) / w
    v = 1.0 - (yy + 0.5) / h
    # Smooth 4-stop anodized metallic fade (defaults to Violet->Pink->Coral->Gold, overridable via palette!)
    mid1 = pal.get("blade_mid1", "#982ef5" if violet == "#5528f0" else violet)
    mid2 = pal.get("blade_mid2", "#ff7b4a" if gold == "#ffc247" else gold)
    stops = [
        (0.00, np.array(hex_srgb(violet), dtype=np.float32)),
        (0.28, np.array(hex_srgb(mid1), dtype=np.float32)),
        (0.58, np.array(hex_srgb(pink), dtype=np.float32)),
        (0.82, np.array(hex_srgb(mid2), dtype=np.float32)),
        (1.00, np.array(hex_srgb(gold), dtype=np.float32)),
    ]
    fade = np.zeros((h, w, 3), dtype=np.float32)
    for (p0, c0), (p1, c1) in zip(stops, stops[1:]):
        t = np.clip((v - p0) / max(1e-5, p1 - p0), 0.0, 1.0)
        mask = ((v >= p0) & (v <= p1)).astype(np.float32)[..., None]
        fade += (c0 * (1.0 - t[..., None]) + c1 * t[..., None]) * mask
    brush = 0.96 + 0.04 * np.sin(u * 260.0 + np.sin(v * 24.0) * 1.5)
    edge_gleam = np.clip((u - 0.78) / 0.16, 0.0, 1.0)[..., None]
    steel_hi = np.array([0.92, 0.94, 0.99], dtype=np.float32)[None, None, :]
    fade = np.clip(fade * brush[..., None] * (1.0 - edge_gleam * 0.45) + steel_hi * (edge_gleam * 0.45), 0.0, 1.0)

    fade_u8 = np.empty((h, w, 4), dtype=np.uint8)
    fade_u8[..., :3] = np.clip(np.round(fade * 255.0), 0, 255).astype(np.uint8)
    fade_u8[..., 3] = 255
    fade_path = os.path.join(out_dir, f"{spec['id']}_fade_blade.png")
    save_rgba_png(fade_path, fade_u8)

    return pool_atlas_path, blade_atlas_path, fade_path


# ---------------------------------------------------------------------------
# Clean Molded Geometry Primitives (Smooth 2-Segment Fillets + Clean UV Tags)
# ---------------------------------------------------------------------------

class CleanPartBuilder:
    def __init__(self):
        self.parts = {}

    def put(self, bm, key, mat=None, flat_shade=False):
        if mat is not None:
            bmesh.ops.transform(bm, matrix=mat, verts=bm.verts)
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        me = bpy.data.meshes.new("_tmp_clean")
        bm.to_mesh(me)
        bm.free()
        dst, _ = self.parts.setdefault(key, (bmesh.new(), flat_shade))
        dst.from_mesh(me)
        bpy.data.meshes.remove(me)


def make_lathe(profile, seg=32, phase=0.0, oval_y=1.0):
    bm = bmesh.new()
    rings = []
    for r, z in profile:
        rings.append([
            bm.verts.new((r * math.cos(phase + i / seg * TAU), r * math.sin(phase + i / seg * TAU) * oval_y, z))
            for i in range(seg)
        ])
    for lo, hi in zip(rings, rings[1:]):
        for j in range(seg):
            k = (j + 1) % seg
            bm.faces.new((lo[j], lo[k], hi[k], hi[j]))
    bm.faces.new(list(reversed(rings[0])))
    bm.faces.new(rings[-1])
    return bm


def make_molded_box(sx, sy, sz, fillet=0.0018, segs=3):
    """Chunky molded ABS / CNC block with lush smooth multi-segment rounded fillets."""
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.scale(bm, vec=(sx, sy, sz), verts=bm.verts)
    if fillet > 0.0:
        safe_f = min(fillet, sx * 0.42, sy * 0.42, sz * 0.42)
        bmesh.ops.bevel(bm, geom=bm.edges[:], offset=safe_f, segments=segs, profile=0.55, affect="EDGES")
    return bm


def make_loft(rings, cap_start=True, cap_end=True):
    bm = bmesh.new()
    v_rings = [[bm.verts.new(p) for p in ring] for ring in rings]
    n = len(v_rings[0])
    for r0, r1 in zip(v_rings, v_rings[1:]):
        for j in range(n):
            jn = (j + 1) % n
            bm.faces.new((r0[j], r0[jn], r1[jn], r1[j]))
    if cap_start:
        bm.faces.new(list(reversed(v_rings[0])))
    if cap_end:
        bm.faces.new(v_rings[-1])
    return bm


def make_puffy_star_medallion(b, center, normal_axis, radius=0.0145, depth=0.0055):
    """Sculpt a glossy, puffy, designer-toy 3D Star-Bolt Emblem Medallion button (100% original!)."""
    # Build in local space where +Z faces outward along normal_axis, then transform
    rot = Vector(normal_axis).normalized().to_track_quat("Z", "Y").to_matrix().to_4x4()
    base_m = Matrix.Translation(Vector(center)) @ rot

    # 1. Machined dark recessed bezel socket ring
    b.put(
        make_lathe(
            [
                (radius * 1.12, -depth * 0.35),
                (radius * 1.15, depth * 0.10),
                (radius * 1.06, depth * 0.36),
                (radius * 0.90, depth * 0.36),
                (radius * 0.86, depth * 0.14),
            ],
            seg=32,
        ),
        "charcoal",
        base_m,
    )
    # 2. Bright satin-silver inner trim ring
    b.put(
        make_lathe(
            [
                (radius * 0.92, depth * 0.16),
                (radius * 1.02, depth * 0.34),
                (radius * 0.94, depth * 0.44),
                (radius * 0.82, depth * 0.30),
            ],
            seg=32,
        ),
        "chrome",
        base_m,
    )
    # 3. Glossy puffy candy-dome hot-pink medallion cushion button!
    dome_prof = []
    for i in range(8):
        t = i / 7.0
        ang = t * math.pi * 0.5
        rr = max(0.0008, radius * 0.86 * math.cos(ang))
        zz = depth * 0.24 + depth * 0.62 * math.sin(ang)
        dome_prof.append((rr, zz))
    b.put(make_lathe(dome_prof, seg=28), "puffy_pink", base_m)

    # 4. Sculpted puffy 5-point Cream-Gold Star Emblem resting softly on top of the pink dome!
    star_rings = []
    pts_n = 10
    for lvl, (sc, zz) in enumerate([(1.0, depth * 0.62), (0.94, depth * 0.86), (0.68, depth * 1.04), (0.16, depth * 1.12)]):
        ring = []
        for k in range(pts_n):
            a = k / pts_n * TAU + math.pi * 0.5
            rr = radius * (0.58 if k % 2 == 0 else 0.28) * sc
            ring.append((rr * math.cos(a), rr * math.sin(a), zz))
        star_rings.append(ring)
    b.put(make_loft(star_rings), "puffy_cream", base_m)


def make_beveled_ring_xz(outer_r, inner_r, half_y, seg=24):
    """Smooth rounded-bevel circular pommel lanyard ring in XZ plane."""
    bm = bmesh.new()
    hy = half_y
    ch = min(0.0016, hy * 0.44, (outer_r - inner_r) * 0.34)
    profile = [
        (outer_r, hy - ch),
        (outer_r - ch, hy),
        (inner_r + ch, hy),
        (inner_r, hy - ch),
        (inner_r, -hy + ch),
        (inner_r + ch, -hy),
        (outer_r - ch, -hy),
        (outer_r, -hy + ch),
    ]
    loops = [
        [bm.verts.new((r * math.cos(i / seg * TAU), y, r * math.sin(i / seg * TAU))) for i in range(seg)]
        for r, y in profile
    ]
    np_ = len(loops)
    for s in range(seg):
        sn = (s + 1) % seg
        for p in range(np_):
            pn = (p + 1) % np_
            bm.faces.new((loops[p][s], loops[p][sn], loops[pn][sn], loops[pn][s]))
    return bm


def make_ball_chain_hangtag(b, anchor, tilt_deg=-18.0):
    """Compact streetwear chrome ball-chain + rounded-bevel metal/acrylic hangtag (hand-safe, <= 16 mm drop)."""
    base_m = Matrix.Translation(Vector(anchor)) @ Matrix.Rotation(math.radians(tilt_deg), 4, "Y")
    # Mounting eyelet ring
    b.put(make_beveled_ring_xz(0.0026, 0.0012, 0.0010, seg=14), "chrome", base_m)
    # 4-bead micro chrome ball-chain hanging downward (-Z in local tilted frame)
    for k in range(4):
        bm = bmesh.new()
        bmesh.ops.create_uvsphere(bm, u_segments=10, v_segments=6, radius=0.00115)
        b.put(bm, "chrome", base_m @ Matrix.Translation((0.0, 0.0, -(0.0028 + k * 0.0022))))
    # Sleek rounded-bevel streetwear tag plate with accent inlay border
    tag_m = base_m @ Matrix.Translation((0.0, 0.0, -0.0155))
    b.put(make_molded_box(0.0092, 0.0020, 0.0138, fillet=0.0008, segs=2), "charcoal", tag_m)
    b.put(make_molded_box(0.0068, 0.0024, 0.0108, fillet=0.0005, segs=2), "satin_cream", tag_m)
    b.put(make_molded_box(0.0052, 0.0026, 0.0022, fillet=0.0003, segs=2), "satin_pink", tag_m @ Matrix.Translation((0.0, 0.0, -0.0032)))


# ---------------------------------------------------------------------------
# WEAPON 1: CLEAN PRO-STUDIO POOLCUE (max r <= 0.0195 m, ZERO wizard topper!)
# Matches arcade_set.png / SCIFI / SWAG sleek real-cue proportions!
# Z: -0.138 .. +0.692 m (0.830 m) | Gun_GripR Z=+0.0123 | Gun_GripL Z=+0.4127
# ---------------------------------------------------------------------------

def build_clean_poolcue(style=None):
    style = style or {}
    b = CleanPartBuilder()

    # 1. Compact Molded Rounded-Bevel Butt Cap (Z: -0.138 .. -0.098)
    b.put(
        make_lathe(
            [
                (0.0105, -0.1380),
                (0.0148, -0.1355),
                (0.0166, -0.1305),
                (0.0168, -0.1180),
                (0.0156, -0.1160),
            ],
            seg=32,
        ),
        "puffy_pink",
    )
    b.put(
        make_lathe(
            [
                (0.0156, -0.1165),
                (0.0168, -0.1145),
                (0.0168, -0.1045),
                (0.0158, -0.1025),
            ],
            seg=32,
        ),
        "chrome",
    )

    # 2. Tactile Ribbed Matte-Charcoal Lower Grip (Z: -0.103 .. +0.072, covers Gun_GripR Z=+0.0123)
    # Smooth ergonomic Ø 31.2 mm cylinder with subtle micro-rib rings (100% hand-safe!)
    grip_prof = [(0.0156, -0.1030)]
    for i in range(16):
        z0 = -0.095 + i * 0.010
        grip_prof.extend([(0.0158, z0), (0.0151, z0 + 0.0022), (0.0158, z0 + 0.0044), (0.0158, z0 + 0.0085)])
    grip_prof.append((0.0154, +0.0720))
    b.put(make_lathe(grip_prof, seg=32), "rubber_grip")

    # 3. Sculpted Collar Hub + Iconic Flush 3D Puffy Star Medallion (Z: +0.072 .. +0.122)
    # Compact silhouette (r <= 0.0178 m) echoing arcade_set.png's signature collar button!
    b.put(
        make_lathe(
            [
                (0.0152, +0.0715),
                (0.0174, +0.0745),
                (0.0176, +0.0835),
                (0.0162, +0.0855),
                (0.0162, +0.1095),
                (0.0174, +0.1115),
                (0.0174, +0.1205),
                (0.0150, +0.1230),
            ],
            seg=32,
        ),
        "chrome",
    )
    b.put(make_lathe([(0.0165, +0.0850), (0.0165, +0.1100)], seg=32), "charcoal")
    # Flush sculpted 3D Puffy Pink Star Medallion on BOTH front (-Y) and back (+Y) of collar!
    make_puffy_star_medallion(b, (0.0, -0.0155, +0.0975), (0.0, -1.0, 0.0), radius=0.0145, depth=0.0050)
    make_puffy_star_medallion(b, (0.0, +0.0155, +0.0975), (0.0, +1.0, 0.0), radius=0.0145, depth=0.0050)

    # 4. Main Designer Graphic Barrel — UV-Mapped Street-Arcade Decal Sleeve (Z: +0.122 .. +0.358)
    # Clean smooth tapered cue body carrying crisp hazard stripes, typography & stickers!
    b.put(
        make_lathe(
            [
                (0.0152, +0.1220),
                (0.0154, +0.1280),
                (0.0149, +0.2400),
                (0.0144, +0.3520),
                (0.0138, +0.3580),
            ],
            seg=36,
        ),
        "decal_panel",
    )
    # Molded chunky Hot-Pink & Cream side bumper rails hugging the graphic sleeve tightly (+-X)
    for sx in (-1.0, 1.0):
        b.put(
            make_molded_box(0.0044, 0.0092, 0.148, fillet=0.0018, segs=3),
            "satin_pink",
            xform((sx * 0.0148, 0.0, +0.238)),
        )
        b.put(
            make_molded_box(0.0036, 0.0054, 0.105, fillet=0.0012, segs=2),
            "satin_cream",
            xform((sx * 0.0156, 0.0, +0.238)),
        )
        # 2 precision micro hex-rivet bolts clamping each rail
        for rz in (0.178, 0.298):
            b.put(
                make_lathe([(0.0022, 0.0), (0.0020, 0.0012)], seg=6),
                "chrome",
                xform((sx * 0.0168, 0.0, rz), (0, 90 * sx, 0)),
            )

    # 5. Upper Hand-Safe Grip Sleeve (Z: +0.356 .. +0.474, covers Gun_GripL Z=+0.4127)
    # Clean smooth warm milk-cream & charcoal flush grip with twin machined chrome transition collars!
    b.put(
        make_lathe(
            [
                (0.0138, +0.3550),
                (0.0154, +0.3575),
                (0.0154, +0.3655),
                (0.0138, +0.3680),
            ],
            seg=32,
        ),
        "chrome",
    )
    b.put(
        make_lathe(
            [
                (0.0138, +0.3675),
                (0.0134, +0.4127),
                (0.0130, +0.4640),
            ],
            seg=32,
        ),
        "satin_cream",
    )
    # Flush hot-pink inlay band at top & bottom of upper grip (100% smooth for left hand!)
    b.put(make_lathe([(0.01385, +0.370), (0.01385, +0.382)], seg=32), "satin_pink")
    b.put(make_lathe([(0.01325, +0.450), (0.01325, +0.462)], seg=32), "satin_pink")
    b.put(
        make_lathe(
            [
                (0.0130, +0.4630),
                (0.0146, +0.4655),
                (0.0146, +0.4730),
                (0.0128, +0.4755),
            ],
            seg=32,
        ),
        "charcoal",
    )

    # 6. Upper Cue Graphic Barrel & Compact Designer Ferrule Tip (Z: +0.475 .. +0.692)
    # Clean slim cue taper all the way to a precision rounded billiard tip — ZERO oversized wings!
    b.put(
        make_lathe(
            [
                (0.0128, +0.4750),
                (0.0124, +0.5600),
                (0.0118, +0.6420),
            ],
            seg=36,
        ),
        "decal_panel",
    )
    # Sleek rounded hot-pink molded bumper sleeves at top shaft (tight profile!)
    for sx in (-1.0, 1.0):
        b.put(
            make_molded_box(0.0032, 0.0068, 0.095, fillet=0.0014, segs=3),
            "satin_pink",
            xform((sx * 0.0118, 0.0, +0.558)),
        )
    # Precision Stepped Chrome + Hot-Pink + Charcoal Billiard Ferrule & Rounded Cue Tip (Z: 0.640..0.692)
    b.put(
        make_lathe(
            [
                (0.0118, +0.6400),
                (0.0134, +0.6430),
                (0.0134, +0.6540),
                (0.0118, +0.6565),
                (0.0118, +0.6680),
                (0.0130, +0.6705),
                (0.0130, +0.6775),
                (0.0114, +0.6800),
            ],
            seg=32,
        ),
        "chrome",
    )
    b.put(make_lathe([(0.0122, +0.6560), (0.0122, +0.6685)], seg=32), "puffy_pink")
    # Rounded billiard cue tip cap (smooth, clean, compact!)
    b.put(
        make_lathe(
            [
                (0.0114, +0.6795),
                (0.0110, +0.6855),
                (0.0092, +0.6895),
                (0.0052, +0.6920),
            ],
            seg=32,
        ),
        "charcoal",
    )

    # Optional dangling chrome ball-chain streetwear hangtag mounted off the collar (swings outward +X, hand-safe!)
    if style.get("hangtag", False):
        make_ball_chain_hangtag(b, (+0.0182, 0.0, +0.1120), tilt_deg=-26.0)

    return b


# ---------------------------------------------------------------------------
# WEAPON 2: CLEAN PRO-STUDIO DESIGNER TACTICAL DAGGER (Bottle Slot)
# Matches arcade_set.png Dagger/Machete chunky molded cleanliness + sunset-fade blade!
# Z: -0.055 .. +0.282 m (0.337 m) | Cutting Edge: +X | Spine: -X
# Gun_GripR Z = +0.0123 (grip centered cleanly at X=0, Y=0)
# ---------------------------------------------------------------------------

def build_clean_bottle_knife(style=None):
    style = style or {}
    b = CleanPartBuilder()

    # 1. Compact Molded Rounded Lanyard Pommel Boss + Mini Puffy Button (Z: -0.055 .. -0.025)
    # Chunky smooth rounded-bevel pommel seamlessly integrated with handle (NOT floating!)
    b.put(
        make_beveled_ring_xz(0.0155, 0.0085, 0.0068, seg=28),
        "satin_pink",
        xform((-0.0020, 0.0, -0.0395)),
    )
    b.put(
        make_beveled_ring_xz(0.0120, 0.0082, 0.0074, seg=28),
        "charcoal",
        xform((-0.0020, 0.0, -0.0395)),
    )

    # 2. Ergonomic Molded Warm-Cream & Hot-Pink Contoured Handle + Recessed Ribbed Rubber Grip Inlay
    # (Z: -0.032 .. +0.052, centered cleanly at X=0, Y=0 around Gun_GripR Z=+0.0123!)
    h_steps = 20
    cream_body = []
    pink_rim = []
    for i in range(h_steps):
        u = i / float(h_steps - 1)
        z = -0.032 + 0.088 * u
        # Smooth organic palm contour + subtle ergonomic bolster flare near guard (u > 0.78)!
        swell = math.sin(u * math.pi)
        flare = 0.0085 * max(0.0, (u - 0.72) / 0.28) ** 1.5
        xf = +0.0124 + 0.0018 * swell + flare
        xb = -(0.0118 + 0.0022 * swell + flare * 0.75)
        hy = 0.0082 + 0.0014 * swell
        cream_body.append([
            (xf, +hy * 0.45, z),
            (xf - 0.0032, +hy, z),
            (xb + 0.0032, +hy, z),
            (xb, +hy * 0.45, z),
            (xb, -hy * 0.45, z),
            (xb + 0.0032, -hy, z),
            (xf - 0.0032, -hy, z),
            (xf, -hy * 0.45, z),
        ])
        # Sleek hot-pink spine & pommel bumper wrap hugging the lower/back contour (matching concept art!)
        if u <= 0.85:
            hy_p = hy * 0.74
            pink_rim.append([
                (xb + 0.0045, +hy_p, z),
                (xb - 0.0022, +hy_p * 0.65, z),
                (xb - 0.0022, -hy_p * 0.65, z),
                (xb + 0.0045, -hy_p, z),
            ])
    b.put(make_loft(cream_body), "satin_cream")
    b.put(make_loft(pink_rim), "satin_pink")

    # Recessed oval Hot-Pink bezel + Ribbed Matte-Charcoal tactile rubber pad centered on BOTH handle faces!
    b.put(
        make_molded_box(0.0135, 0.0196, 0.056, fillet=0.0042, segs=3),
        "satin_pink",
        xform((0.0005, 0.0, +0.008)),
    )
    b.put(
        make_molded_box(0.0096, 0.0206, 0.050, fillet=0.0032, segs=3),
        "rubber_grip",
        xform((0.0005, 0.0, +0.008)),
    )
    # 7 tactile horizontal ribbed grooves across the matte-charcoal grip insert
    for k in range(7):
        rz = -0.010 + k * 0.0062
        b.put(
            make_molded_box(0.0082, 0.0216, 0.0024, fillet=0.0008, segs=2),
            "charcoal",
            xform((0.0005, 0.0, rz)),
        )

    # 3. Integrated Streamlined Bolster Guard & Sculpted 3D Puffy Star Pivot Hub (Z: +0.044 .. +0.080)
    # Clean contoured cream bolster (smooth, zero boxy sticking tabs!) + flush puffy star medallion!
    b.put(
        make_molded_box(0.041, 0.0185, 0.022, fillet=0.0065, segs=3),
        "satin_cream",
        xform((+0.0020, 0.0, +0.056)),
    )
    hub_z = +0.057
    make_puffy_star_medallion(b, (0.0, -0.0092, hub_z), (0.0, -1.0, 0.0), radius=0.0148, depth=0.0048)
    make_puffy_star_medallion(b, (0.0, +0.0092, hub_z), (0.0, +1.0, 0.0), radius=0.0148, depth=0.0048)

    # 4. Sleek Anodized Sunset-Fade Satin Steel Blade (Z: +0.072 .. +0.282, cutting edge +X!)
    # Smooth, crisp double-bevel drop-point / tactical dagger profile matching arcade_set.png Dagger!
    def blade_shape(z):
        # Z spans 0.072 .. 0.282
        t = max(0.0, min(1.0, (z - 0.072) / (0.282 - 0.072)))
        if t < 0.10:
            u = t / 0.10
            x_sp = -0.0155 - 0.0025 * u
            x_ed = +0.0165 + 0.0060 * u
        elif t < 0.74:
            u = (t - 0.10) / 0.64
            x_sp = -0.0180 + 0.0025 * u
            x_ed = +0.0225 - 0.0018 * u
        else:
            # Smooth graceful dagger/spear sweep to razor tip at (X=-0.002, Z=0.282)
            u = (t - 0.74) / 0.26
            curve = u ** 1.35
            x_sp = -0.0155 * (1.0 - curve) + (-0.0020) * curve
            x_ed = +0.0207 * (1.0 - curve) + (-0.0015) * curve

        x_mid = 0.45 * x_sp + 0.55 * x_ed
        thick_env = (1.0 - 0.86 * (t ** 1.8))
        hy_mid = 0.0048 * thick_env + 0.0003
        hy_sp = 0.0038 * thick_env + 0.00025
        return x_sp, x_mid, x_ed, hy_sp, hy_mid

    z_steps = [0.072 + (0.282 - 0.072) * (i / 36.0) for i in range(37)]
    blade_rings = []
    for z in z_steps:
        x_sp, x_mid, x_ed, hy_sp, hy_mid = blade_shape(z)
        # Sleek 6-point satin diamond-bevel dagger cross section (razor sharp at +X edge!)
        blade_rings.append([
            (x_ed, 0.0, z),                                        # razor cutting edge (+X)
            (x_ed - (x_ed - x_mid) * 0.35, +hy_mid * 0.46, z),     # polished primary bevel +Y
            (x_mid, +hy_mid, z),                                   # crisp center shinogi ridge +Y
            (x_sp + 0.0018, +hy_sp, z),                            # beveled spine shoulder +Y
            (x_sp, 0.0, z),                                        # sleek dorsal swedge spine (-X)
            (x_sp + 0.0018, -hy_sp, z),                            # beveled spine shoulder -Y
            (x_mid, -hy_mid, z),                                   # crisp center shinogi ridge -Y
            (x_ed - (x_ed - x_mid) * 0.35, -hy_mid * 0.46, z),     # polished primary bevel -Y
        ])
    b.put(make_loft(blade_rings), "fade_blade")

    # 5. Bolted Molded Designer Spine Shroud & Sleek Tapered Graphic Armor Plate (Z: +0.076 .. +0.238)
    # Runs sleekly up along the dorsal spine to a crisp angled nose just like our concept art!
    sh_steps = 22
    shroud_rings = []
    decal_plate_rings = []
    for i in range(sh_steps):
        u = i / float(sh_steps - 1)
        z = 0.076 + (0.238 - 0.076) * u
        x_sp, x_mid, _, hy_sp, hy_mid = blade_shape(z)
        taper = 1.0 - 0.78 * (u ** 1.8)
        x_out = x_sp - 0.0038 * taper
        x_in = x_sp + (x_mid - x_sp) * (0.78 - 0.45 * (u ** 2.2))
        hy = max(hy_sp, hy_mid) + 0.0018 * (0.35 + 0.65 * taper)
        shroud_rings.append([
            (x_in, +hy * 0.62, z),
            (x_in - 0.0018, +hy, z),
            (x_out + 0.0018, +hy, z),
            (x_out, +hy * 0.52, z),
            (x_out, -hy * 0.52, z),
            (x_out + 0.0018, -hy, z),
            (x_in - 0.0018, -hy, z),
            (x_in, -hy * 0.62, z),
        ])
        if 0.05 <= u <= 0.88:
            hy_d = hy + 0.00075
            decal_plate_rings.append([
                (x_in - 0.0012, +hy_d, z),
                (x_out + 0.0024, +hy_d, z),
                (x_out + 0.0018, +hy * 0.78, z),
                (x_out + 0.0018, -hy * 0.78, z),
                (x_out + 0.0024, -hy_d, z),
                (x_in - 0.0012, -hy_d, z),
            ])
    b.put(make_loft(shroud_rings), "satin_pink")
    b.put(make_loft(decal_plate_rings), "decal_panel")

    # 3 micro chrome hex bolts along the tapered spine shroud
    for rz in (0.088, 0.155, 0.214):
        x_sp, x_mid, _, hy_sp, _ = blade_shape(rz)
        for sy in (-1.0, 1.0):
            b.put(
                make_lathe([(0.0017, 0.0), (0.0015, 0.0009)], seg=6),
                "chrome",
                xform((0.5 * (x_sp + x_mid) - 0.002, sy * (hy_sp + 0.0020), rz), (-90 * sy, 0, 0)),
            )

    # Optional tactical machined dorsal sawback teeth along upper spine (for street_racing / mono_street!)
    if style.get("sawback", False):
        for k in range(6):
            tz = 0.146 + k * 0.0125
            x_sp, _, _, hy_sp, _ = blade_shape(tz)
            tooth = make_molded_box(0.0048, max(0.0030, hy_sp * 1.45), 0.0058, fillet=0.0006, segs=2)
            b.put(tooth, "charcoal", xform((x_sp - 0.0036, 0.0, tz), (0.0, -28.0, 0.0)))

    # Optional compact dangling ball-chain streetwear hangtag mounted off lower spine bolster (swings outward -X, hand-safe!)
    if style.get("hangtag", False):
        make_ball_chain_hangtag(b, (-0.0205, 0.0, +0.0500), tilt_deg=+30.0)

    return b


# ---------------------------------------------------------------------------
# Silky Clean Pro-Studio Emission Shaders (ZERO noisy Voronoi blotches!)
# ---------------------------------------------------------------------------

class NodeBuilder:
    def __init__(self, mat):
        mat.use_nodes = True
        self.tree = mat.node_tree
        self.tree.nodes.clear()

    def node(self, kind, **props):
        n = self.tree.nodes.new(kind)
        for k, v in props.items():
            setattr(n, k, v)
        return n

    def link(self, a, b):
        self.tree.links.new(a, b)

    def rgb(self, col):
        n = self.node("ShaderNodeRGB")
        n.outputs[0].default_value = col
        return n.outputs[0]

    def math(self, op, a, b=None):
        n = self.node("ShaderNodeMath", operation=op)
        if isinstance(a, (int, float)):
            n.inputs[0].default_value = a
        else:
            self.link(a, n.inputs[0])
        if b is not None:
            if isinstance(b, (int, float)):
                n.inputs[1].default_value = b
            else:
                self.link(b, n.inputs[1])
        return n.outputs[0]

    def mix(self, a, b, fac, blend="MIX"):
        n = self.node("ShaderNodeMix", data_type="RGBA", blend_type=blend)
        if isinstance(fac, (int, float)):
            n.inputs[0].default_value = fac
        else:
            self.link(fac, n.inputs[0])
        self.link(a, n.inputs[6])
        self.link(b, n.inputs[7])
        return n.outputs[2]

    def ramp(self, fac, stops):
        n = self.node("ShaderNodeValToRGB")
        cr = n.color_ramp
        while len(cr.elements) > 1:
            cr.elements.remove(cr.elements[0])
        c0 = stops[0][1]
        cr.elements[0].position = stops[0][0]
        cr.elements[0].color = (c0, c0, c0, 1.0) if isinstance(c0, (int, float)) else c0
        for pos, val in stops[1:]:
            e = cr.elements.new(pos)
            e.color = (val, val, val, 1.0) if isinstance(val, (int, float)) else val
        self.link(fac, n.inputs[0])
        return n.outputs[0]


def build_clean_materials(spec, decal_path, fade_path, z_min_decal, z_max_decal, z_min_blade, z_max_blade, is_cylinder_decal=True):
    pal = spec.get("palette", {})
    cream_hex = pal.get("primary", "#f3ddc1")
    pink_hex = pal.get("accent", "#ff3a98")
    charcoal_hex = pal.get("grip", "#181a22")
    chrome_hex = pal.get("metal", "#d4dce8")

    decal_img = bpy.data.images.load(decal_path, check_existing=True)
    decal_img.colorspace_settings.name = "sRGB"
    fade_img = bpy.data.images.load(fade_path, check_existing=True)
    fade_img.colorspace_settings.name = "sRGB"

    def studio_rig(g):
        geo = g.node("ShaderNodeNewGeometry")
        tc = g.node("ShaderNodeTexCoord")
        obj = tc.outputs["Object"]
        bevel = g.node("ShaderNodeBevel", samples=6)
        bevel.inputs["Radius"].default_value = 0.0018
        sep = g.node("ShaderNodeSeparateXYZ")
        g.link(bevel.outputs[0], sep.inputs[0])

        # Soft clean symmetric dual-softbox studio lighting (both -Y front & +Y back bake crisp and vivid!)
        abs_ny = g.math("ABSOLUTE", sep.outputs[1])
        key_l = g.math("ADD", g.math("MULTIPLY", sep.outputs[2], 0.42), g.math("MULTIPLY", abs_ny, 0.62))
        key_l = g.math("ADD", key_l, g.math("MULTIPLY", g.math("ABSOLUTE", sep.outputs[0]), 0.18))
        fill_l = g.math("ADD", g.math("MULTIPLY", sep.outputs[2], -0.10), g.math("MULTIPLY", abs_ny, 0.35))
        rim_l = g.math("SUBTRACT", 1.0, abs_ny)
        rim = g.math("POWER", g.math("MAXIMUM", rim_l, 0.0), 3.0)
        light = g.math("ADD", key_l, g.math("MULTIPLY", g.math("MAXIMUM", fill_l, 0.0), 0.30))

        dotn = g.node("ShaderNodeVectorMath", operation="DOT_PRODUCT")
        g.link(bevel.outputs[0], dotn.inputs[0])
        g.link(geo.outputs["Normal"], dotn.inputs[1])
        edge = g.math("MINIMUM", g.math("MULTIPLY", g.math("SUBTRACT", 1.0, dotn.outputs["Value"]), 2.8), 1.0)

        # Clean dual-radius Cavity AO strictly for crisp dark panel-line separation!
        ao1 = g.node("ShaderNodeAmbientOcclusion", samples=8)
        ao1.inputs["Distance"].default_value = 0.015
        ao2 = g.node("ShaderNodeAmbientOcclusion", samples=8)
        ao2.inputs["Distance"].default_value = 0.0038
        occl = g.math(
            "MULTIPLY",
            g.ramp(ao1.outputs["AO"], [(0.0, 0.42), (1.0, 1.0)]),
            g.ramp(ao2.outputs["AO"], [(0.0, 0.50), (1.0, 1.0)]),
        )
        return obj, light, rim, edge, occl

    def out_emit(g, col_sock):
        em = g.node("ShaderNodeEmission")
        g.link(col_sock, em.inputs["Color"])
        out = g.node("ShaderNodeOutputMaterial")
        g.link(em.outputs[0], out.inputs["Surface"])

    def make_satin_vinyl(name, col_hex, spec_pow=14.0, spec_amt=0.32, rim_hex="#ffd2ec", rim_amt=0.14):
        m = bpy.data.materials.new(name)
        g = NodeBuilder(m)
        _, light, rim, edge, occl = studio_rig(g)
        c = g.rgb(hex_linear(col_hex))
        spec = g.math("MULTIPLY", g.math("POWER", g.math("MAXIMUM", light, 0.0), spec_pow), spec_amt)
        base = g.mix(c, g.rgb((1.0, 1.0, 1.0, 1.0)), g.math("MINIMUM", g.math("ADD", spec, g.math("MULTIPLY", edge, 0.24)), 0.72))
        base = g.mix(base, g.rgb(hex_linear(rim_hex)), g.math("MULTIPLY", rim, rim_amt))
        lit = g.math("ADD", g.math("MULTIPLY", light, 0.34), 0.80)
        shaded = g.mix(base, g.math("MULTIPLY", lit, occl), 1.0, "MULTIPLY")
        out_emit(g, shaded)
        return m

    mats = {}
    mats["satin_cream"] = make_satin_vinyl("clean_satin_cream", cream_hex, spec_pow=12.0, spec_amt=0.22, rim_hex="#fff4e4", rim_amt=0.10)
    mats["satin_pink"] = make_satin_vinyl("clean_satin_pink", pink_hex, spec_pow=16.0, spec_amt=0.34, rim_hex="#ff94ce", rim_amt=0.18)
    mats["puffy_pink"] = make_satin_vinyl("clean_puffy_pink", pink_hex, spec_pow=24.0, spec_amt=0.68, rim_hex="#ffbce0", rim_amt=0.24)
    mats["puffy_cream"] = make_satin_vinyl("clean_puffy_cream", "#fff0d6", spec_pow=20.0, spec_amt=0.52, rim_hex="#ffffff", rim_amt=0.18)
    mats["charcoal"] = make_satin_vinyl("clean_charcoal", charcoal_hex, spec_pow=14.0, spec_amt=0.28, rim_hex="#68789c", rim_amt=0.16)
    mats["rubber_grip"] = make_satin_vinyl("clean_rubber_grip", "#15171e", spec_pow=8.0, spec_amt=0.14, rim_hex="#465066", rim_amt=0.10)

    # Brushed Satin Chrome / Machined Aluminum
    m_ch = bpy.data.materials.new("clean_chrome")
    g = NodeBuilder(m_ch)
    obj, light, rim, edge, occl = studio_rig(g)
    band = g.math("ADD", g.math("MULTIPLY", light, 0.48), 0.48)
    ramp = g.ramp(band, [(0.0, 0.24), (0.30, 0.46), (0.50, 0.96), (0.64, 0.44), (0.85, 0.90), (1.0, 1.0)])
    base = g.mix(g.rgb(hex_linear(chrome_hex)), ramp, 1.0, "MULTIPLY")
    base = g.mix(base, g.rgb((1.0, 1.0, 1.0, 1.0)), g.math("MULTIPLY", edge, 0.55))
    out_emit(g, g.mix(base, occl, 1.0, "MULTIPLY"))
    mats["chrome"] = m_ch

    # Pure-NumPy Vector Decal Panel Shader (cylindrical UV on Poolcue, planar XZ UV on Knife armor!)
    m_dec = bpy.data.materials.new("clean_decal_panel")
    g = NodeBuilder(m_dec)
    obj, light, rim, edge, occl = studio_rig(g)
    pos = g.node("ShaderNodeSeparateXYZ")
    g.link(obj, pos.inputs[0])
    v_norm = g.math("MINIMUM", g.math("MAXIMUM", g.math("DIVIDE", g.math("SUBTRACT", pos.outputs[2], z_min_decal), max(0.01, z_max_decal - z_min_decal)), 0.0), 1.0)
    if is_cylinder_decal:
        ang = g.math("ARCTAN2", pos.outputs[1], pos.outputs[0])
        u_norm = g.math("DIVIDE", g.math("ADD", ang, math.pi), TAU)
    else:
        # Map knife spine armor width X ∈ [-0.020, -0.002] onto U ∈ [0, 1], flipping on +Y back face so text NEVER mirrors!
        u_raw = g.math("MINIMUM", g.math("MAXIMUM", g.math("DIVIDE", g.math("ADD", pos.outputs[0], 0.020), 0.018), 0.0), 1.0)
        n_sep = g.node("ShaderNodeSeparateXYZ")
        g.link(g.node("ShaderNodeNewGeometry").outputs["Normal"], n_sep.inputs[0])
        is_back = g.math("GREATER_THAN", n_sep.outputs[1], 0.0)
        u_flip = g.math("SUBTRACT", 1.0, u_raw)
        mix_u = g.node("ShaderNodeMix", data_type="FLOAT")
        g.link(is_back, mix_u.inputs[0])
        g.link(u_raw, mix_u.inputs[2])
        g.link(u_flip, mix_u.inputs[3])
        u_norm = mix_u.outputs[0]
    comb = g.node("ShaderNodeCombineXYZ")
    g.link(u_norm, comb.inputs[0])
    g.link(v_norm, comb.inputs[1])
    tex = g.node("ShaderNodeTexImage")
    tex.image = decal_img
    tex.extension = "REPEAT"
    g.link(comb.outputs[0], tex.inputs["Vector"])
    spec = g.math("MULTIPLY", g.math("POWER", g.math("MAXIMUM", light, 0.0), 14.0), 0.24)
    col = g.mix(tex.outputs["Color"], g.rgb((1.0, 1.0, 1.0, 1.0)), g.math("MINIMUM", g.math("ADD", spec, g.math("MULTIPLY", edge, 0.20)), 0.55))
    lit = g.math("ADD", g.math("MULTIPLY", light, 0.32), 0.82)
    out_emit(g, g.mix(col, g.math("MULTIPLY", lit, occl), 1.0, "MULTIPLY"))
    mats["decal_panel"] = m_dec

    # Silky Anodized Sunset-Fade Satin Steel Blade Shader (Gold -> Coral -> Hot-Pink -> Deep Violet!)
    m_fb = bpy.data.materials.new("clean_fade_blade")
    g = NodeBuilder(m_fb)
    obj, light, rim, edge, occl = studio_rig(g)
    pos = g.node("ShaderNodeSeparateXYZ")
    g.link(obj, pos.inputs[0])
    v_b = g.math("MINIMUM", g.math("MAXIMUM", g.math("DIVIDE", g.math("SUBTRACT", pos.outputs[2], z_min_blade), max(0.01, z_max_blade - z_min_blade)), 0.0), 1.0)
    u_b = g.math("MINIMUM", g.math("MAXIMUM", g.math("DIVIDE", g.math("ADD", pos.outputs[0], 0.020), 0.044), 0.0), 1.0)
    comb = g.node("ShaderNodeCombineXYZ")
    g.link(u_b, comb.inputs[0])
    g.link(v_b, comb.inputs[1])
    tex = g.node("ShaderNodeTexImage")
    tex.image = fade_img
    tex.extension = "EXTEND"
    g.link(comb.outputs[0], tex.inputs["Vector"])
    # Luminous anodized metallic specular sheen across the bevels (keeps sunny-gold tip bright after EMIT bake!)
    band = g.math("MINIMUM", g.math("MAXIMUM", g.math("ADD", g.math("MULTIPLY", light, 0.36), 0.64), 0.0), 1.0)
    met = g.ramp(band, [(0.0, 0.82), (0.42, 0.94), (0.72, 1.0), (1.0, 1.0)])
    base = g.mix(tex.outputs["Color"], met, 1.0, "MULTIPLY")
    base = g.mix(base, g.rgb((1.0, 0.98, 1.0, 1.0)), g.math("MULTIPLY", edge, 0.42))
    # Gentle guard-only AO (0.76 floor) so ultra-thin blade tip never darkens during bake!
    blade_ao = g.ramp(occl, [(0.0, 0.76), (1.0, 1.0)])
    out_emit(g, g.mix(base, blade_ao, 1.0, "MULTIPLY"))
    mats["fade_blade"] = m_fb

    return mats


# ---------------------------------------------------------------------------
# Finalize, Bake, Skeleton, Dual 96x96 Icons, Renders & Export
# ---------------------------------------------------------------------------

def finalize_mesh(builder, name, mats):
    bm = bmesh.new()
    me = bpy.data.meshes.new(name)
    order = sorted(builder.parts.keys())
    for idx, key in enumerate(order):
        part, flat_s = builder.parts[key]
        bmesh.ops.recalc_face_normals(part, faces=part.faces)
        tmp = bpy.data.meshes.new("_p")
        part.to_mesh(tmp)
        part.free()
        before = len(bm.faces)
        bm.from_mesh(tmp)
        bpy.data.meshes.remove(tmp)
        bm.faces.ensure_lookup_table()
        for f in bm.faces[before:]:
            f.material_index = idx
            f.smooth = not flat_s
        me.materials.append(mats[key])

    bmesh.ops.triangulate(bm, faces=bm.faces, quad_method="BEAUTY", ngon_method="BEAUTY")
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5)
    degen = [f for f in bm.faces if f.calc_area() < 1e-10]
    if degen:
        bmesh.ops.delete(bm, geom=degen, context="FACES")

    limit = math.radians(42.0)
    for e in bm.edges:
        if len(e.link_faces) == 2 and e.calc_face_angle(0.0) > limit:
            e.smooth = False

    bm.to_mesh(me)
    bm.free()
    me.update()

    while me.uv_layers:
        me.uv_layers.remove(me.uv_layers[0])
    me.uv_layers.new(name="UVMap 0")
    me.color_attributes.new(name="Color 1", type="BYTE_COLOR", domain="CORNER")
    col = me.color_attributes["Color 1"]
    col.data.foreach_set("color", [1.0] * (len(col.data) * 4))
    ob = bpy.data.objects.new(name, me)
    return ob, sum(len(p.vertices) - 2 for p in me.polygons)


def compute_bounds(ob):
    me = ob.data
    flat = [0.0] * (len(me.vertices) * 3)
    me.vertices.foreach_get("co", flat)
    return (
        Vector((min(flat[0::3]), min(flat[1::3]), min(flat[2::3]))),
        Vector((max(flat[0::3]), max(flat[1::3]), max(flat[2::3]))),
    )


def setup_cycles(samples=28):
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    sc.cycles.device = "CPU"
    sc.cycles.samples = samples
    sc.cycles.use_denoising = False
    sc.cycles.max_bounces = 0
    sc.cycles.use_adaptive_sampling = False
    sc.view_settings.view_transform = "Standard"
    sc.view_settings.look = "None"


def bake_texture(ob, size, out_dir, samples=32):
    import export_ydr

    sc = bpy.context.scene
    sc.collection.objects.link(ob)
    bpy.context.view_layer.objects.active = ob
    ob.select_set(True)
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.smart_project(angle_limit=math.radians(58.0), island_margin=0.005)
    try:
        bpy.ops.uv.pack_islands(margin=0.004, shape_method="CONCAVE")
    except Exception:
        pass
    bpy.ops.object.mode_set(mode="OBJECT")

    img = bpy.data.images.new(f"{ob.name}_d", size, size, alpha=True)
    img.generated_color = (0.0, 0.0, 0.0, 1.0)
    img.colorspace_settings.name = "sRGB"
    for m in ob.data.materials:
        n = m.node_tree.nodes.new("ShaderNodeTexImage")
        n.image = img
        m.node_tree.nodes.active = n

    sc.cycles.samples = samples
    sc.render.bake.margin = 8
    sc.render.bake.use_clear = True
    bpy.ops.object.bake(type="EMIT", use_clear=True, margin=8)

    png_path = os.path.join(out_dir, f"{ob.name}_d.png")
    img.filepath_raw = png_path
    img.file_format = "PNG"
    img.save()

    dds_path = os.path.join(out_dir, f"{ob.name}_d.dds")
    export_ydr.image_to_dxt5(img, dds_path=dds_path, bloom=False)

    img.filepath = png_path
    final_mat = bpy.data.materials.new(f"{ob.name}_body")
    g = NodeBuilder(final_mat)
    tex = g.node("ShaderNodeTexImage")
    tex.image = img
    em = g.node("ShaderNodeEmission")
    out = g.node("ShaderNodeOutputMaterial")
    g.link(tex.outputs[0], em.inputs["Color"])
    g.link(em.outputs[0], out.inputs["Surface"])

    ob.data.materials.clear()
    ob.data.materials.append(final_mat)
    ob.select_set(False)
    sc.collection.objects.unlink(ob)
    return png_path, dds_path


def add_skeleton(ob, model_name, slot):
    arm = bpy.data.armatures.new(model_name)
    rig = bpy.data.objects.new(model_name, arm)
    sc = bpy.context.scene
    sc.collection.objects.link(rig)
    bpy.context.view_layer.objects.active = rig
    bpy.ops.object.mode_set(mode="EDIT")
    bones = [
        ("Gun_Root", None, (0.0, 0.0, 0.0)),
        ("Gun_GripR", "Gun_Root", (-0.045597, 0.002018, 0.012259)),
        ("Gun_Main_Bone", "Gun_GripR", (0.0, 0.0, 0.0)),
    ]
    if slot == "poolcue":
        bones.append(("Gun_GripL", "Gun_Root", (0.0, 0.0, 0.412707)))
    for bname, parent, head in bones:
        eb = arm.edit_bones.new(bname)
        eb.head = head
        eb.tail = Vector(head) + Vector((0.0, 0.0, 0.03))
        if parent:
            eb.parent = arm.edit_bones[parent]
    bpy.ops.object.mode_set(mode="OBJECT")
    sc.collection.objects.unlink(rig)

    ob.name = "Gun_Root"
    rig.name = model_name
    arm.name = model_name
    ob.parent = rig
    ob.vertex_groups.clear()
    vg = ob.vertex_groups.new(name="Gun_Main_Bone")
    vg.add(range(len(ob.data.vertices)), 1.0, "REPLACE")
    return rig


def purge_orphans():
    for coll in (bpy.data.meshes, bpy.data.materials, bpy.data.images, bpy.data.armatures):
        for blk in list(coll):
            if blk.users == 0:
                coll.remove(blk)
    try:
        bpy.ops.outliner.orphans_purge(do_local_ids=True, do_linked_ids=True, do_recursive=True)
    except Exception:
        pass


def save_clean_blend(rig, ob, slot, blend_path, dds_path=None):
    import export_ydr

    sc = bpy.data.scenes.new(rig.name)
    sc.collection.objects.link(rig)
    sc.collection.objects.link(ob)
    ob.name = "Gun_Root"
    export_ydr.attach_sollumz_hierarchy(rig, ob, slot, dds_path=dds_path)
    for child in rig.children:
        if child.name not in sc.collection.objects:
            sc.collection.objects.link(child)
        for sub in child.children:
            if sub.name not in sc.collection.objects:
                sc.collection.objects.link(sub)
    bpy.data.libraries.write(blend_path, {sc}, path_remap="RELATIVE", fake_user=True, compress=True)
    bpy.data.scenes.remove(sc)


def render_showcase(items, out_path, yaw_deg=0.0, bg_hex="#13141c", samples=28):
    sc = bpy.context.scene
    pre = [o for o in sc.objects if o.type == "MESH" and not o.hide_render]
    for o in pre:
        o.hide_render = True

    cam_d = bpy.data.cameras.new("_c")
    cam_d.type = "ORTHO"
    cam = bpy.data.objects.new("_c", cam_d)
    sc.collection.objects.link(cam)
    sc.camera = cam

    placed = []
    cursor, tall, gap = 0.0, 0.0, 0.12
    for slot, ob in items:
        inst = bpy.data.objects.new(ob.name + "_sh", ob.data)
        sc.collection.objects.link(inst)
        placed.append(inst)
        rot = Matrix.Rotation(math.radians(yaw_deg), 4, "Z")
        lo, hi = compute_bounds(ob)
        pts = [rot @ Vector((x, y, z)) for x in (lo.x, hi.x) for y in (lo.y, hi.y) for z in (lo.z, hi.z)]
        xs, zs = [p.x for p in pts], [p.z for p in pts]
        w, h = max(xs) - min(xs), max(zs) - min(zs)
        z_sh = -min(zs) + (0.22 if (slot == "bottle" and len(items) > 1) else 0.0)
        inst.matrix_world = Matrix.Translation((cursor - min(xs), 0.0, z_sh)) @ rot
        cursor += w + gap
        tall = max(tall, h)

    total = cursor - gap
    cam_d.ortho_scale = max(total, tall * (16.0 / 9.0)) * 1.12
    cam.matrix_world = Matrix.Translation((total * 0.5, -2.5, tall * 0.5)) @ Matrix.Rotation(math.radians(90), 4, "X")

    world = bpy.data.worlds.new("_w")
    world.use_nodes = True
    world.node_tree.nodes["Background"].inputs[0].default_value = hex_linear(bg_hex)
    sc.world = world
    sc.render.film_transparent = False
    sc.render.image_settings.color_mode = "RGB"
    sc.render.resolution_x, sc.render.resolution_y = 1600, 900
    sc.render.image_settings.file_format = "PNG"
    sc.render.filepath = out_path
    sc.cycles.samples = samples
    bpy.ops.render.render(write_still=True)

    for p in placed:
        bpy.data.objects.remove(p)
    bpy.data.objects.remove(cam)
    bpy.data.cameras.remove(cam_d)
    bpy.data.worlds.remove(world)
    for o in pre:
        o.hide_render = False


def render_closeup(pool_ob, bottle_ob, out_path, bg_hex="#13141c", samples=28):
    sc = bpy.context.scene
    pre = [o for o in sc.objects if o.type == "MESH" and not o.hide_render]
    for o in pre:
        o.hide_render = True

    cam_d = bpy.data.cameras.new("_cl")
    cam_d.type = "ORTHO"
    cam_d.ortho_scale = 0.62
    cam = bpy.data.objects.new("_cl", cam_d)
    sc.collection.objects.link(cam)
    sc.camera = cam

    ip = bpy.data.objects.new("_clp", pool_ob.data)
    ib = bpy.data.objects.new("_clb", bottle_ob.data)
    sc.collection.objects.link(ip)
    sc.collection.objects.link(ib)
    # Show Poolcue collar medallion + graphic mid-barrel (Z: 0.05..0.38) alongside full Knife!
    ip.matrix_world = Matrix.Translation((-0.135, 0.0, -0.215)) @ Matrix.Rotation(math.radians(24), 4, "Z")
    ib.matrix_world = Matrix.Translation((+0.120, 0.0, -0.112)) @ Matrix.Rotation(math.radians(-20), 4, "Z")
    cam.matrix_world = Matrix.Translation((0.0, -2.0, 0.0)) @ Matrix.Rotation(math.radians(90), 4, "X")

    world = bpy.data.worlds.new("_clw")
    world.use_nodes = True
    world.node_tree.nodes["Background"].inputs[0].default_value = hex_linear(bg_hex)
    sc.world = world
    sc.render.film_transparent = False
    sc.render.image_settings.color_mode = "RGB"
    sc.render.resolution_x, sc.render.resolution_y = 1600, 900
    sc.render.image_settings.file_format = "PNG"
    sc.render.filepath = out_path
    sc.cycles.samples = samples
    bpy.ops.render.render(write_still=True)

    for x in (ip, ib, cam):
        bpy.data.objects.remove(x)
    bpy.data.cameras.remove(cam_d)
    bpy.data.worlds.remove(world)
    for o in pre:
        o.hide_render = False


def render_dual_icons(slot, ob, comp_path, card_path, accent_hex="#ff3a98", sec_hex="#ffd43b", samples=28):
    sc = bpy.context.scene
    pre = [o for o in sc.objects if o.type == "MESH" and not o.hide_render]
    for o in pre:
        o.hide_render = True

    inst = bpy.data.objects.new(ob.name + "_ic", ob.data)
    sc.collection.objects.link(inst)
    cam_d = bpy.data.cameras.new("_icc")
    cam_d.type = "ORTHO"
    cam = bpy.data.objects.new("_icc", cam_d)
    sc.collection.objects.link(cam)
    sc.camera = cam

    lo, hi = compute_bounds(ob)

    def render_96(rot_m, pad, z_bias=0.0):
        inst.matrix_world = rot_m
        pts = [rot_m @ Vector((x, y, z)) for x in (lo.x, hi.x) for y in (lo.y, hi.y) for z in (lo.z, hi.z)]
        xs, zs = [p.x for p in pts], [p.z for p in pts]
        sp = max(max(xs) - min(xs), max(zs) - min(zs)) * pad
        cam_d.ortho_scale = sp
        cam.matrix_world = Matrix.Translation((0.5 * (min(xs) + max(xs)), -2.0, 0.5 * (min(zs) + max(zs)) + sp * z_bias)) @ Matrix.Rotation(math.radians(90), 4, "X")
        tmp = comp_path + ".tmp.png"
        sc.render.film_transparent = True
        sc.render.resolution_x, sc.render.resolution_y = 192, 192
        sc.render.image_settings.file_format = "PNG"
        sc.render.image_settings.color_mode = "RGBA"
        sc.render.filepath = tmp
        sc.cycles.samples = samples
        bpy.ops.render.render(write_still=True)
        img = bpy.data.images.load(tmp, check_existing=False)
        buf = np.empty(192 * 192 * 4, dtype=np.float32)
        img.pixels.foreach_get(buf)
        bpy.data.images.remove(img)
        try:
            os.remove(tmp)
        except OSError:
            pass
        h_arr = buf.reshape((192, 192, 4))[::-1, :, :]
        return 0.25 * (h_arr[0::2, 0::2] + h_arr[1::2, 0::2] + h_arr[0::2, 1::2] + h_arr[1::2, 1::2])

    # 1. COMPONENT_SKIN_<SLOT>_<ID>.png (tilted +40° CW with soft drop shadow)
    wep = render_96(Matrix.Rotation(math.radians(40.0), 4, "Y") @ Matrix.Rotation(math.radians(14.0), 4, "Z"), pad=1.14)
    sh = np.roll(np.roll(wep[..., 3], 3, axis=0), 3, axis=1)
    sh[:3, :] = 0.0
    sh[:, :3] = 0.0
    for _ in range(3):
        sh = (np.pad(sh, 1)[:-2, 1:-1] + np.pad(sh, 1)[2:, 1:-1] + np.pad(sh, 1)[1:-1, :-2] + np.pad(sh, 1)[1:-1, 2:] + sh * 2.0) / 6.0
    sha = np.clip(sh * 0.62, 0.0, 1.0)
    fga = wep[..., 3]
    oa = fga + sha * (1.0 - fga)
    orgb = np.where(oa[..., None] > 1e-4, (wep[..., :3] * fga[..., None]) / np.maximum(oa[..., None], 1e-4), 0.0)
    save_rgba_png(comp_path, np.clip(np.round(np.concatenate([orgb, oa[..., None]], axis=-1) * 255.0), 0, 255).astype(np.uint8))

    # 2. skin_<prefix>_<id>.png (angled 16° CW CARD SKIN blister pack, cleanly centered inside bubble!)
    wep_c = render_96(Matrix.Rotation(math.radians(16.0), 4, "Y") @ Matrix.Rotation(math.radians(16.0), 4, "Z"), pad=2.18, z_bias=-0.02)
    yy, xx = np.mgrid[0:96, 0:96].astype(np.float32)
    ang = math.radians(-16.0)
    ca, sa = math.cos(ang), math.sin(ang)
    ux = (xx - 48.0) * ca - (yy - 48.0) * sa
    uy = (xx - 48.0) * sa + (yy - 48.0) * ca

    hw, hh, cr = 26.0, 37.5, 4.5
    sdf = np.hypot(np.maximum(np.abs(ux) - (hw - cr), 0.0), np.maximum(np.abs(uy) - (hh - cr), 0.0)) - cr
    cm = np.clip(0.5 - sdf, 0.0, 1.0)
    hang = np.clip(0.5 - (np.hypot(np.maximum(np.abs(ux) - 4.2, 0.0), np.maximum(np.abs(uy + 31.2) - 0.8, 0.0)) - 1.1), 0.0, 1.0)
    card_a = cm * (1.0 - hang)

    gt = np.clip((uy + hh) / (2.0 * hh), 0.0, 1.0)
    ac = np.array(hex_srgb(accent_hex), dtype=np.float32)
    sc_col = np.array(hex_srgb(sec_hex), dtype=np.float32)
    rgb = np.zeros((96, 96, 3), dtype=np.float32)
    rgb[..., 0] = 0.09 + 0.08 * (1.0 - gt)
    rgb[..., 1] = 0.07 + 0.04 * gt
    rgb[..., 2] = 0.12 + 0.08 * gt
    rim = np.clip(1.0 - np.abs(sdf + 2.2) / 1.3, 0.0, 1.0) * card_a
    rgb += rim[..., None] * (ac * (1.0 - gt[..., None]) + sc_col * gt[..., None]) * 0.92

    sdf_bl = np.hypot(np.maximum(np.abs(ux) - 15.5, 0.0), np.maximum(np.abs(uy + 1.5) - 21.5, 0.0)) - 3.5
    bl_in = np.clip(0.5 - sdf_bl, 0.0, 1.0)
    bl_ed = np.clip(1.0 - np.abs(sdf_bl) / 1.3, 0.0, 1.0)
    sheen = np.exp(-(((ux * 0.7 + uy * 0.45 + 6.0) / 7.5) ** 2)) * 0.20 * bl_in
    rgb += bl_in[..., None] * 0.09 + bl_ed[..., None] * np.array([0.85, 0.65, 0.75], dtype=np.float32) * 0.42
    footer = ((np.abs(ux) < 16.0) & (np.abs(uy - 29.8) < 1.6)).astype(np.float32) * card_a
    rgb += footer[..., None] * ac * 0.68

    wa = wep_c[..., 3:4]
    comp = np.clip(rgb * (1.0 - wa) + wep_c[..., :3] * wa + sheen[..., None], 0.0, 1.0)
    fa = np.maximum(card_a, wep_c[..., 3])
    save_rgba_png(card_path, np.clip(np.round(np.concatenate([comp, fa[..., None]], axis=-1) * 255.0), 0, 255).astype(np.uint8))

    sc.render.film_transparent = False
    sc.render.image_settings.color_mode = "RGB"
    bpy.data.objects.remove(inst)
    bpy.data.objects.remove(cam)
    bpy.data.cameras.remove(cam_d)
    for o in pre:
        o.hide_render = False


def main():
    argv = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []
    ap = argparse.ArgumentParser()
    ap.add_argument("--spec", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--preview", action="store_true")
    ap.add_argument("--bake", type=int, default=0)
    ap.add_argument("--icons", action="store_true")
    ap.add_argument("--ydr", default="")
    ap.add_argument("--samples", type=int, default=28)
    args = ap.parse_args(argv)

    with open(args.spec, "r", encoding="utf-8-sig") as fh:
        spec = json.load(fh)
    sid = spec["id"]
    upper = sid.upper()
    weapons = spec.get("weapons", ["poolcue", "bottle"])

    out_dir = os.path.abspath(args.out)
    os.makedirs(out_dir, exist_ok=True)
    res_dir = os.path.dirname(out_dir)

    for ob in list(bpy.data.objects):
        bpy.data.objects.remove(ob)
    setup_cycles(args.samples)

    pool_atlas_path, blade_atlas_path, fade_path = build_street_arcade_atlas(out_dir, spec)

    items = []
    report = {}
    pool_ob = None
    bottle_ob = None

    style = spec.get("style", {})

    if "poolcue" in weapons:
        pmats = build_clean_materials(spec, pool_atlas_path, fade_path, 0.122, 0.642, 0.0, 1.0, is_cylinder_decal=True)
        pool_ob, ptris = finalize_mesh(build_clean_poolcue(style), f"w_me_{sid}_poolcue", pmats)
        plo, phi = compute_bounds(pool_ob)
        items.append(("poolcue", pool_ob))
        report[pool_ob.name] = {
            "slot": "poolcue",
            "tris": ptris,
            "bbox_min": [round(v, 4) for v in plo],
            "bbox_max": [round(v, 4) for v in phi],
            "length_z": round(phi.z - plo.z, 4),
            "max_radius_xy": round(max(abs(plo.x), abs(phi.x), abs(plo.y), abs(phi.y)), 4),
        }

    if "bottle" in weapons:
        bmats = build_clean_materials(spec, blade_atlas_path, fade_path, 0.080, 0.228, 0.072, 0.282, is_cylinder_decal=False)
        bottle_ob, btris = finalize_mesh(build_clean_bottle_knife(style), f"w_me_{sid}_bottle", bmats)
        blo, bhi = compute_bounds(bottle_ob)
        items.append(("bottle", bottle_ob))
        report[bottle_ob.name] = {
            "slot": "bottle",
            "tris": btris,
            "bbox_min": [round(v, 4) for v in blo],
            "bbox_max": [round(v, 4) for v in bhi],
            "length_z": round(bhi.z - blo.z, 4),
        }

    if args.preview:
        render_showcase(items, os.path.join(out_dir, f"{sid}_sheet_front.png"), yaw_deg=0.0, samples=args.samples)
        render_showcase(items, os.path.join(out_dir, f"{sid}_sheet_3q.png"), yaw_deg=36.0, samples=args.samples)
        if pool_ob and bottle_ob:
            render_closeup(pool_ob, bottle_ob, os.path.join(out_dir, f"{sid}_closeup.png"), samples=args.samples)

    if args.bake:
        import export_ydr

        assets_items = os.path.join(res_dir, "assets", "items")
        os.makedirs(assets_items, exist_ok=True)
        ydr_dir = os.path.abspath(args.ydr) if args.ydr else ""
        if ydr_dir:
            os.makedirs(ydr_dir, exist_ok=True)

        baked_items = []
        pal = spec.get("palette", {})
        for slot, ob in items:
            mname = ob.name
            png_p, dds_p = bake_texture(ob, args.bake, out_dir, samples=args.samples)
            report[mname]["diffuse_png"] = png_p
            report[mname]["diffuse_dds"] = dds_p
            if args.icons:
                pref = "p" if slot == "poolcue" else "b"
                comp_ic = os.path.join(assets_items, f"COMPONENT_SKIN_{slot.upper()}_{upper}.png")
                card_ic = os.path.join(assets_items, f"skin_{pref}_{sid}.png")
                render_dual_icons(slot, ob, comp_ic, card_ic, accent_hex=pal.get("accent", "#ff3a98"), sec_hex=pal.get("glow", "#29e8ff"), samples=args.samples)
                report[mname]["component_icon"] = comp_ic
                report[mname]["card_icon"] = card_ic

            rig = add_skeleton(ob, mname, slot)
            blend_p = os.path.join(out_dir, f"{mname}.blend")
            save_clean_blend(rig, ob, slot, blend_p, dds_path=dds_p)
            report[mname]["blend"] = blend_p
            if ydr_dir:
                report[mname]["ydr_export"] = export_ydr.export_ydr_from_objects(rig, ob, slot, ydr_dir, make_hi=True, dds_out_dir=out_dir)
            baked_items.append((slot, ob))

        render_showcase(baked_items, os.path.join(out_dir, f"{sid}_sheet.png"), yaw_deg=0.0, samples=args.samples)
        render_showcase(baked_items, os.path.join(out_dir, f"{sid}_sheet_baked_3q.png"), yaw_deg=36.0, samples=args.samples)
        if pool_ob and bottle_ob:
            render_closeup(pool_ob, bottle_ob, os.path.join(out_dir, f"{sid}_closeup_baked.png"), samples=args.samples)
        purge_orphans()

    with open(os.path.join(out_dir, f"{sid}_report.json"), "w", encoding="utf-8") as fh:
        json.dump(report, fh, indent=2)
    print("@@CLEAN_FORGE done", json.dumps(report))


if __name__ == "__main__":
    main()
