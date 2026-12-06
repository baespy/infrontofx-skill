"""weapon-forge: Pure-NumPy Anti-Aliased SDF 1920x1080 Clean Commercial Screen Overlay Generator.

Generates sale-grade, strictly non-occluding Hit (<id>.png) & Kill (<id>_kill.png) RGBA screen
overlays in 7 proven commercial styles while HARD-ASSERTING center 60% alpha == 0
(x in [384..1536], y in [216..864]) so the player's crosshair is NEVER obstructed.

Presets:
  1. street_arcade   - Molded cream/charcoal corner armor + hazard stripes + puffy 3D corner star medallions + halftone strip
  2. motorsport      - Asymmetric diagonal 2x2 checkered racing flag corners (2 corners Hit / 4 corners Kill) + neon speed slashes
  3. mono_editorial  - High-contrast monochrome hairline shattered-glass corner crack + diagonal tape strip + corner hangtag badge
  4. mecha_hud       - Riveted metallic cockpit HUD corner frames + side telemetry ticks + top timer bar + bottom unit pill
  5. starburst_clean - Razor-sharp 4/8-point luminous white starburst glint flares + sparkling border motes (cute/lux/celestial)
  6. cloud_lace      - Scalloped pastel cloud-and-lace perimeter frame + glossy 3D corner cloud puffs + floating stars/hearts (kawaii/plush/sweet)
  7. gothic_filigree - Top-edge & corner metallic silver/gold gothic cathedral crest & thorny filigree + subtle dark rim vignette (gothic/demon/luxury)

Usage (Blender 4.2.3 headless Python, zero extra dependencies):
  blender -t 10 -b --factory-startup --python-exit-code 1 -P render_clean_screens.py -- \
      --preset street_arcade --id popcore --out "<effect_dir>" \
      [--primary "#f3ddc1"] [--accent "#ff3a98"] [--glow "#29e8ff"] [--secondary "#ffd43b"] [--dark "#181a22"]
"""
import argparse
import math
import os
import struct
import sys
import zlib
import numpy as np


def hex_srgb(h):
    s = h.strip().lstrip("#")
    if len(s) == 3:
        s = "".join(c * 2 for c in s)
    return np.array([int(s[0:2], 16) / 255.0, int(s[2:4], 16) / 255.0, int(s[4:6], 16) / 255.0], dtype=np.float32)


def save_rgba_png(path, rgba_u8):
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    h, w, _ = rgba_u8.shape
    raw = b"".join(b"\x00" + rgba_u8[y].tobytes() for y in range(h))
    comp = zlib.compress(raw, level=6)

    def chunk(tag, data):
        crc = zlib.crc32(tag + data) & 0xFFFFFFFF
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", crc)

    ihdr = struct.pack(">IIBBBBB", w, h, 8, 6, 0, 0, 0)
    with open(path, "wb") as f:
        f.write(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) + chunk(b"IDAT", comp) + chunk(b"IEND", b""))


def sd_rounded_box(px, py, cx, cy, hw, hh, r):
    dx = np.abs(px - cx) - max(0.0, hw - r)
    dy = np.abs(py - cy) - max(0.0, hh - r)
    return np.hypot(np.maximum(dx, 0.0), np.maximum(dy, 0.0)) + np.minimum(np.maximum(dx, dy), 0.0) - r


def sd_segment(px, py, ax, ay, bx, by):
    pax, pay = px - ax, py - ay
    bax, bay = bx - ax, by - ay
    h = np.clip((pax * bax + pay * bay) / max(1e-6, bax * bax + bay * bay), 0.0, 1.0)
    return np.hypot(pax - bax * h, pay - bay * h)


def sd_star_poly(px, py, cx, cy, r_out, r_in, points=5, rot_deg=0.0):
    dx = px - cx
    dy = py - cy
    a = math.radians(rot_deg)
    ca, sa = math.cos(a), math.sin(a)
    rx = dx * ca + dy * sa
    ry = -dx * sa + dy * ca
    ang = np.arctan2(ry, rx)
    rad = np.hypot(rx, ry)
    sec = 2.0 * math.pi / float(points)
    ang_mod = np.abs(((ang + math.pi * 0.5) % sec) - sec * 0.5)
    p0x, p0y = r_out, 0.0
    p1x, p1y = r_in * math.cos(sec * 0.5), r_in * math.sin(sec * 0.5)
    wx = rad * np.cos(ang_mod)
    wy = rad * np.sin(ang_mod)
    ex, ey = p1x - p0x, p1y - p0y
    proj = np.clip(((wx - p0x) * ex + (wy - p0y) * ey) / (ex * ex + ey * ey), 0.0, 1.0)
    qx, qy = p0x + proj * ex, p0y + proj * ey
    dist = np.hypot(wx - qx, wy - qy)
    cross = ex * (wy - p0y) - ey * (wx - p0x)
    return np.where(cross >= 0.0, -dist, dist)


def alpha_over(dst_rgb, dst_a, src_rgb, src_a):
    src_a = np.clip(src_a, 0.0, 1.0)
    out_a = src_a + dst_a * (1.0 - src_a)
    safe = np.maximum(out_a, 1e-6)
    out_rgb = (src_rgb * src_a[..., None] + dst_rgb * dst_a[..., None] * (1.0 - src_a[..., None])) / safe[..., None]
    return np.clip(out_rgb, 0.0, 1.0), np.clip(out_a, 0.0, 1.0)


def draw_starburst_flare(rgb, a, xx, yy, cx, cy, arm_len, core_r, col, white, diag_scale=0.55):
    dx = xx - cx
    dy = yy - cy
    r = np.hypot(dx, dy)
    # Razor 4-point cross spikes + optional 45-deg diagonal spikes
    spike_h = np.exp(-np.abs(dy) / max(1.5, core_r * 0.24)) * np.exp(-np.abs(dx) / max(8.0, arm_len))
    spike_v = np.exp(-np.abs(dx) / max(1.5, core_r * 0.24)) * np.exp(-np.abs(dy) / max(8.0, arm_len))
    u1 = (dx + dy) * 0.7071
    v1 = (dx - dy) * 0.7071
    spike_d1 = np.exp(-np.abs(v1) / max(1.2, core_r * 0.18)) * np.exp(-np.abs(u1) / max(6.0, arm_len * diag_scale))
    spike_d2 = np.exp(-np.abs(u1) / max(1.2, core_r * 0.18)) * np.exp(-np.abs(v1) / max(6.0, arm_len * diag_scale))
    glow = np.exp(-r / max(6.0, core_r * 2.2)) * 0.70
    core = np.clip(0.5 - (r - core_r * 0.45) / 2.0, 0.0, 1.0)
    val = np.clip(np.maximum(np.maximum(spike_h, spike_v), np.maximum(spike_d1, spike_d2) * 0.8) + glow, 0.0, 1.0)
    rgb, a = alpha_over(rgb, a, np.broadcast_to(col, rgb.shape), val * 0.85)
    rgb, a = alpha_over(rgb, a, np.broadcast_to(white, rgb.shape), np.clip(core + val * val * 0.85, 0.0, 1.0))
    return rgb, a


def smin(a, b, k=16.0):
    h = np.clip(0.5 + 0.5 * (b - a) / k, 0.0, 1.0)
    return b * (1.0 - h) + a * h - k * h * (1.0 - h)


def sd_heart(px, py, cx, cy, size, rot_deg=0.0):
    dx = (px - cx) / max(1e-4, float(size))
    dy = -(py - cy) / max(1e-4, float(size))
    a = math.radians(rot_deg)
    ca, sa = math.cos(a), math.sin(a)
    rx = dx * ca + dy * sa
    ry = -dx * sa + dy * ca
    x = np.abs(rx)
    y = ry + 0.55
    cond = (y + x) > 1.0
    d1 = np.hypot(x - 0.25, y - 0.75) - (math.sqrt(2.0) * 0.25)
    t = 0.5 * np.maximum(x + y, 0.0)
    d2 = np.minimum(np.hypot(x, y - 1.0), np.hypot(x - t, y - t)) * np.where(x >= y, 1.0, -1.0)
    return np.where(cond, d1, d2) * float(size)


def sd_tapered_segment(px, py, ax, ay, bx, by, r0, r1):
    pax, pay = px - ax, py - ay
    bax, bay = bx - ax, by - ay
    h = np.clip((pax * bax + pay * bay) / max(1e-6, bax * bax + bay * bay), 0.0, 1.0)
    r = r0 * (1.0 - h) + r1 * h
    return np.hypot(pax - bax * h, pay - bay * h) - r


def sd_arc(px, py, cx, cy, rad, a0_deg, a1_deg, thick, taper=0.0):
    dx = px - cx
    dy = py - cy
    mid = math.radians(0.5 * (a0_deg + a1_deg))
    ap = max(1e-4, math.radians(0.5 * abs(a1_deg - a0_deg)))
    cm, sm = math.cos(mid), math.sin(mid)
    rx = dx * cm + dy * sm
    ry = np.abs(-dx * sm + dy * cm)
    ang = np.arctan2(ry, rx)
    ca, sa = math.cos(ap), math.sin(ap)
    in_sec = ang <= ap
    d_arc = np.abs(np.hypot(rx, ry) - rad)
    d_end = np.hypot(rx - rad * ca, ry - rad * sa)
    th = thick * (1.0 - taper * (np.clip(ang / ap, 0.0, 1.0) ** 1.5))
    return np.where(in_sec, d_arc - th, d_end - thick * (1.0 - taper))


def shade_metallic(rgb, a, sdf, xx, yy, metal_col, dark, white, glow_col, bevel_w=7.0, outline_w=2.4, glow_amt=0.22):
    if glow_amt > 0.0:
        rgb, a = alpha_over(rgb, a, np.broadcast_to(glow_col, rgb.shape), np.exp(-np.maximum(sdf, 0.0) / 14.0) * glow_amt)
    out_m = np.clip(0.5 - (sdf - outline_w) / 1.4, 0.0, 1.0)
    rgb, a = alpha_over(rgb, a, np.broadcast_to(dark, rgb.shape), out_m * 0.96)
    fill_m = np.clip(0.5 - sdf / 1.3, 0.0, 1.0)
    ridge = np.clip(-sdf / max(1.5, bevel_w), 0.0, 1.0)
    sheen = 0.5 + 0.5 * np.sin((xx * 0.011 + yy * 0.015) * math.pi)
    lit = 0.42 + 0.58 * (ridge ** 0.65)
    spec = (ridge ** 2.0) * (0.38 + 0.48 * sheen)
    col = np.clip(dark * (0.28 * (1.0 - ridge[..., None])) + metal_col * lit[..., None] + white * spec[..., None], 0.0, 1.0)
    rgb, a = alpha_over(rgb, a, col, fill_m * 0.98)
    return rgb, a


def render_preset(preset, mode, pal, w=1920, h=1080):
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    cx, cy = w * 0.5, h * 0.5
    ax = np.abs(xx - cx)
    ay = np.abs(yy - cy)
    edge_y = cy - ay
    nx = (xx - cx) / cx
    ny = (yy - cy) / cy
    box_d = np.maximum(np.abs(nx) - 0.66, np.abs(ny) - 0.66)

    primary = hex_srgb(pal["primary"])
    accent = hex_srgb(pal["accent"])
    glow = hex_srgb(pal["glow"])
    secondary = hex_srgb(pal["secondary"])
    dark = hex_srgb(pal["dark"])
    white = hex_srgb("#ffffff")
    chrome = hex_srgb("#d8e0ec")

    rgb = np.zeros((h, w, 3), dtype=np.float32)
    a = np.zeros((h, w), dtype=np.float32)

    if preset == "street_arcade":
        if mode == "hit":
            vig = np.clip(box_d / 0.34, 0.0, 1.0) ** 2.2
            cw = np.clip((np.abs(nx) * np.abs(ny) - 0.25) / 0.55, 0.0, 1.0)[..., None]
            rgb, a = alpha_over(rgb, a, glow * (1.0 - cw) + accent * cw, vig * 0.36)
            bd = np.minimum(sd_rounded_box(ax, ay, 845.0, 494.0, 88.0, 11.0, 5.0), sd_rounded_box(ax, ay, 922.0, 434.0, 11.0, 72.0, 5.0))
            rgb, a = alpha_over(rgb, a, np.broadcast_to(glow, rgb.shape), np.exp(-np.maximum(bd, 0.0) / 14.0) * 0.42)
            rgb, a = alpha_over(rgb, a, np.broadcast_to(dark, rgb.shape), np.clip(0.5 - (bd - 3.5) / 1.5, 0.0, 1.0) * 0.94)
            bf = np.clip(0.5 - bd / 1.5, 0.0, 1.0)
            rgb, a = alpha_over(rgb, a, primary * (0.86 + 0.14 * np.clip(-bd / 10.0, 0.0, 1.0))[..., None], bf * 0.96)
            hz = (ax > 868.0) & (ay > 450.0) & (bf > 0.5)
            rgb, a = alpha_over(rgb, a, np.broadcast_to(accent, rgb.shape), ((((xx + yy) % 24.0) < 11.0).astype(np.float32) * hz) * 0.90)
            for sx, sy in [(890.0, 466.0), (745.0, 494.0), (922.0, 350.0)]:
                sd_s = sd_star_poly(ax, ay, sx, sy, 13.0, 5.5, 5, 12.0)
                rgb, a = alpha_over(rgb, a, np.broadcast_to(secondary, rgb.shape), np.exp(-np.maximum(sd_s, 0.0) / 8.0) * 0.55)
                rgb, a = alpha_over(rgb, a, np.broadcast_to(white, rgb.shape), np.clip(0.5 - sd_s / 1.4, 0.0, 1.0))
        else:
            vig = np.clip(box_d / 0.34, 0.0, 1.0) ** 1.85
            cw = np.clip((np.abs(nx) * np.abs(ny) - 0.18) / 0.55, 0.0, 1.0)[..., None]
            rgb, a = alpha_over(rgb, a, accent * cw + (glow * 0.65 + accent * 0.35) * (1.0 - cw), vig * 0.55)
            pitch = 22.0
            dot_r = np.hypot((xx % pitch) - pitch * 0.5, (yy % pitch) - pitch * 0.5)
            ef = np.clip((115.0 - edge_y) / 115.0, 0.0, 1.0) ** 1.6
            rgb, a = alpha_over(rgb, a, np.broadcast_to(accent, rgb.shape), np.clip(0.5 - (dot_r - ef * 7.2) / 1.5, 0.0, 1.0) * (ef > 0.05) * 0.48)
            fd = np.minimum(sd_rounded_box(ax, ay, 800.0, 502.0, 148.0, 22.0, 11.0), sd_rounded_box(ax, ay, 926.0, 434.0, 22.0, 90.0, 11.0))
            rgb, a = alpha_over(rgb, a, np.broadcast_to(accent, rgb.shape), np.exp(-np.maximum(fd, 0.0) / 22.0) * 0.55)
            rgb, a = alpha_over(rgb, a, np.broadcast_to(dark, rgb.shape), np.clip(0.5 - (fd - 5.5) / 1.5, 0.0, 1.0) * 0.98)
            rgb, a = alpha_over(rgb, a, primary * (0.82 + 0.18 * np.clip(-fd / 16.0, 0.0, 1.0)[..., None]), np.clip(0.5 - fd / 1.5, 0.0, 1.0))
            hzd = np.minimum(sd_rounded_box(ax, ay, 708.0, 502.0, 48.0, 14.0, 4.0), sd_rounded_box(ax, ay, 926.0, 382.0, 14.0, 34.0, 4.0))
            stp = ((((xx + yy) % 26.0) < 13.0).astype(np.float32))[..., None]
            rgb, a = alpha_over(rgb, a, dark * (1.0 - stp) + secondary * stp, np.clip(0.5 - hzd / 1.4, 0.0, 1.0))
            rd = sd_rounded_box(ax, ay, 300.0, 524.0, 295.0, 4.0, 2.0)
            rgb, a = alpha_over(rgb, a, np.broadcast_to(glow, rgb.shape), np.exp(-np.maximum(rd, 0.0) / 12.0) * 0.45)
            rgb, a = alpha_over(rgb, a, np.broadcast_to(white * 0.55 + glow * 0.45, rgb.shape), np.clip(0.5 - rd / 1.3, 0.0, 1.0) * 0.95)
            mcx, mcy = 898.0, 484.0
            md = np.hypot(ax - mcx, ay - mcy)
            rgb, a = alpha_over(rgb, a, np.broadcast_to(dark, rgb.shape), np.clip(0.5 - (md - 40.0) / 1.5, 0.0, 1.0))
            rgb, a = alpha_over(rgb, a, chrome * (0.85 + 0.15 * np.clip((40.0 - md) / 10.0, 0.0, 1.0))[..., None], np.clip(0.5 - (md - 35.0) / 1.5, 0.0, 1.0))
            ndx, ndy = (ax - mcx) / 30.0, (ay - mcy) / 30.0
            nz = np.sqrt(np.maximum(0.0, 1.0 - ndx * ndx - ndy * ndy))
            spec = np.clip((nz * 0.7 - ndx * 0.35 - ndy * 0.55), 0.0, 1.0) ** 6.0
            rgb, a = alpha_over(rgb, a, np.clip(accent * (0.68 + 0.38 * nz[..., None]) + white * spec[..., None] * 0.55, 0.0, 1.0), np.clip(0.5 - (md - 30.0) / 1.5, 0.0, 1.0))
            sd_st = sd_star_poly(ax, ay, mcx, mcy, 20.0, 9.2, 5, 0.0)
            rgb, a = alpha_over(rgb, a, primary * 0.72 + white * 0.28 * np.clip(-sd_st / 8.0, 0.0, 1.0)[..., None], np.clip(0.5 - sd_st / 1.4, 0.0, 1.0))

    elif preset == "motorsport":
        # Diagonal checkered racing corners (TL+BR on Hit; all 4 corners on Kill) + razor neon-lime/red speed slashes!
        vig = np.clip(box_d / 0.34, 0.0, 1.0) ** 2.0
        rgb, a = alpha_over(rgb, a, np.broadcast_to(accent, rgb.shape), vig * (0.28 if mode == "hit" else 0.45))
        # Diagonal corner mask via Manhattan distance from corners
        d_tl = xx + yy
        d_br = (w - xx) + (h - yy)
        d_tr = (w - xx) + yy
        d_bl = xx + (h - yy)
        c_rad = 330.0 if mode == "hit" else 390.0
        c_dist = np.minimum(d_tl, d_br) if mode == "hit" else np.minimum(np.minimum(d_tl, d_br), np.minimum(d_tr, d_bl))
        flag_m = np.clip((c_rad - c_dist) / 2.0, 0.0, 1.0)
        # 2x2 rotated checkered racing tiles inside corners
        ru = (xx * 0.866 + yy * 0.5) / 34.0
        rv = (-xx * 0.5 + yy * 0.866) / 34.0
        chk = (((np.floor(ru).astype(np.int32) + np.floor(rv).astype(np.int32)) & 1).astype(np.float32))[..., None]
        chk_col = dark * (1.0 - chk) + white * chk
        rgb, a = alpha_over(rgb, a, chk_col, flag_m * 0.94)
        # Razor neon-lime & crimson diagonal racing speed bars bounding the checkered corners
        bar1 = np.clip(1.0 - np.abs(c_dist - (c_rad + 14.0)) / 9.0, 0.0, 1.0)
        bar2 = np.clip(1.0 - np.abs(c_dist - (c_rad + 36.0)) / 5.0, 0.0, 1.0)
        rgb, a = alpha_over(rgb, a, np.broadcast_to(accent, rgb.shape), np.exp(-np.abs(c_dist - (c_rad + 14.0)) / 18.0) * 0.55)
        rgb, a = alpha_over(rgb, a, np.broadcast_to(accent, rgb.shape), bar1 * 0.98)
        rgb, a = alpha_over(rgb, a, np.broadcast_to(secondary, rgb.shape), bar2 * 0.95)
        # Side speed ticks on Kill
        if mode == "kill":
            for sy in (260.0, 300.0, 340.0):
                td = sd_rounded_box(ax, ay, 932.0, sy, 28.0, 4.0, 2.0)
                rgb, a = alpha_over(rgb, a, np.broadcast_to(accent, rgb.shape), np.clip(0.5 - td / 1.4, 0.0, 1.0))

    elif preset == "mono_editorial":
        # Pure Monochrome Streetwear Editorial: shattered-glass hairline crack top-left + diagonal tape + corner tag badge!
        vig = np.clip(box_d / 0.34, 0.0, 1.0) ** 2.2
        rgb, a = alpha_over(rgb, a, np.broadcast_to(dark, rgb.shape), vig * (0.45 if mode == "hit" else 0.68))
        # Shattered impact epicenter at top-left (175, 145) with radiating razor-thin white hairline cracks!
        icx, icy = 175.0, 145.0
        rays = [
            (175, 145, 20, 40), (175, 145, 390, 22), (175, 145, 340, 210), (175, 145, 220, 330),
            (175, 145, 45, 290), (175, 145, 10, 175), (175, 145, 280, 125), (175, 145, 130, 18),
        ]
        if mode == "kill":
            # Add opposing subtle hairline cracks at bottom-right corner too
            rays += [
                (1760, 940, 1900, 820), (1760, 940, 1550, 1060), (1760, 940, 1620, 860), (1760, 940, 1860, 1060),
            ]
        for x0, y0, x1, y1 in rays:
            sd = sd_segment(xx, yy, float(x0), float(y0), float(x1), float(y1))
            rgb, a = alpha_over(rgb, a, np.broadcast_to(white, rgb.shape), np.clip(0.5 - (sd - 1.4) / 1.2, 0.0, 1.0) * 0.88)
        # Concentric fractured glass spiderweb rings near epicenter
        er = np.hypot(xx - icx, yy - icy)
        for rr in (26.0, 56.0, 94.0):
            ang_wobble = 6.0 * np.sin(np.arctan2(yy - icy, xx - icx) * 7.0)
            rm = np.clip(1.0 - np.abs(er - (rr + ang_wobble)) / 1.8, 0.0, 1.0) * (er < 130.0)
            rgb, a = alpha_over(rgb, a, np.broadcast_to(white, rgb.shape), rm * 0.72)
        rgb, a = alpha_over(rgb, a, np.broadcast_to(white, rgb.shape), np.exp(-er / 16.0) * 0.75)

        # Diagonal streetwear hazard/editorial tape strip across top-right corner
        tape_d = np.abs((xx - 1785.0) * 0.42 + (yy - 85.0) * 0.90) - 20.0
        tape_clip = (xx > 1440.0) & (yy < 245.0)
        tm = np.clip(0.5 - tape_d / 1.5, 0.0, 1.0) * tape_clip
        rgb, a = alpha_over(rgb, a, np.broadcast_to(dark, rgb.shape), np.clip(0.5 - (tape_d - 3.0) / 1.5, 0.0, 1.0) * tape_clip * 0.95)
        rgb, a = alpha_over(rgb, a, np.broadcast_to(white, rgb.shape), tm * 0.94)
        # Crisp diagonal hash ticks on tape
        h_ticks = ((((xx - yy * 0.6) % 30.0) < 12.0) & (xx > 1520.0) & (xx < 1660.0)).astype(np.float32) * tm
        rgb, a = alpha_over(rgb, a, np.broadcast_to(dark, rgb.shape), h_ticks * 0.92)

        # Streetwear hangtag badge on Kill in upper-right safe margin (1815, 250)
        if mode == "kill":
            td = sd_rounded_box(xx, yy, 1815.0, 265.0, 48.0, 74.0, 8.0)
            rgb, a = alpha_over(rgb, a, np.broadcast_to(white, rgb.shape), np.clip(0.5 - (td - 4.0) / 1.5, 0.0, 1.0))
            rgb, a = alpha_over(rgb, a, np.broadcast_to(dark, rgb.shape), np.clip(0.5 - td / 1.5, 0.0, 1.0) * 0.95)
            # Clean minimal white bar & eyelet hole inside hangtag
            hole = np.clip(0.5 - (np.hypot(xx - 1815.0, yy - 212.0) - 9.0) / 1.4, 0.0, 1.0)
            bar = np.clip(0.5 - sd_rounded_box(xx, yy, 1815.0, 290.0, 30.0, 8.0, 2.0) / 1.4, 0.0, 1.0)
            bar2 = np.clip(0.5 - sd_rounded_box(xx, yy, 1815.0, 312.0, 20.0, 4.0, 1.5) / 1.4, 0.0, 1.0)
            rgb, a = alpha_over(rgb, a, np.broadcast_to(white, rgb.shape), np.clip(hole + bar + bar2, 0.0, 1.0))

    elif preset == "mecha_hud":
        # Metallic Riveted Mecha Cockpit Telemetry HUD Frame (outer 12% only, crisp center sightline!)
        vig = np.clip(box_d / 0.34, 0.0, 1.0) ** 2.1
        rgb, a = alpha_over(rgb, a, np.broadcast_to(glow, rgb.shape), vig * (0.24 if mode == "hit" else 0.40))
        # Metallic stepped corner armor plates (4 corners)
        arm_h = sd_rounded_box(ax, ay, 775.0, 505.0, 172.0, 20.0, 4.0)
        arm_v = sd_rounded_box(ax, ay, 926.0, 415.0, 20.0, 110.0, 4.0)
        fd = np.minimum(arm_h, arm_v)
        rgb, a = alpha_over(rgb, a, np.broadcast_to(dark, rgb.shape), np.clip(0.5 - (fd - 4.0) / 1.4, 0.0, 1.0) * 0.96)
        rgb, a = alpha_over(rgb, a, chrome * (0.76 + 0.24 * np.clip(-fd / 14.0, 0.0, 1.0)[..., None]), np.clip(0.5 - fd / 1.4, 0.0, 1.0))
        # Primary/Accent/Secondary tricolor mecha signal bars inside corners
        t1 = sd_rounded_box(ax, ay, 670.0, 505.0, 36.0, 7.0, 2.0)
        t2 = sd_rounded_box(ax, ay, 736.0, 505.0, 20.0, 7.0, 2.0)
        rgb, a = alpha_over(rgb, a, np.broadcast_to(accent, rgb.shape), np.clip(0.5 - t1 / 1.3, 0.0, 1.0))
        rgb, a = alpha_over(rgb, a, np.broadcast_to(secondary, rgb.shape), np.clip(0.5 - t2 / 1.3, 0.0, 1.0))
        # Thin HUD reticle corner lines + side telemetry ticks
        for sy in range(220, 360, 24):
            w_tick = 18.0 if sy % 48 == 0 else 10.0
            td = sd_rounded_box(ax, ay, 928.0 - w_tick * 0.5, float(sy), w_tick * 0.5, 2.0, 1.0)
            rgb, a = alpha_over(rgb, a, np.broadcast_to(glow, rgb.shape), np.clip(0.5 - td / 1.2, 0.0, 1.0) * 0.85)
        if mode == "kill":
            # Top-center & bottom-center compact cockpit telemetry header/footer pills (well outside center 60%!)
            top_p = sd_rounded_box(xx, yy, cx, 42.0, 155.0, 16.0, 4.0)
            bot_p = sd_rounded_box(xx, yy, cx, h - 42.0, 185.0, 18.0, 4.0)
            pp = np.minimum(top_p, bot_p)
            rgb, a = alpha_over(rgb, a, np.broadcast_to(glow, rgb.shape), np.exp(-np.maximum(pp, 0.0) / 14.0) * 0.45)
            rgb, a = alpha_over(rgb, a, np.broadcast_to(dark, rgb.shape), np.clip(0.5 - (pp - 3.5) / 1.4, 0.0, 1.0) * 0.94)
            rgb, a = alpha_over(rgb, a, np.broadcast_to(primary, rgb.shape), np.clip(0.5 - pp / 1.4, 0.0, 1.0) * 0.90)
            # Glowing cyan inner horizon bar on top & bottom pills
            in_b = np.minimum(sd_rounded_box(xx, yy, cx, 42.0, 110.0, 4.0, 2.0), sd_rounded_box(xx, yy, cx, h - 42.0, 130.0, 4.0, 2.0))
            rgb, a = alpha_over(rgb, a, np.broadcast_to(glow, rgb.shape), np.clip(0.5 - in_b / 1.2, 0.0, 1.0))

    elif preset == "starburst_clean":
        # Razor-sharp luminous 4/8-point starburst glint flares framing perimeter (clean luxury / cute / celestial!)
        vig = np.clip(box_d / 0.34, 0.0, 1.0) ** 2.3
        rgb, a = alpha_over(rgb, a, np.broadcast_to(accent, rgb.shape), vig * (0.25 if mode == "hit" else 0.46))
        flares = [
            (130.0, 110.0, 145.0, 20.0),
            (1790.0, 110.0, 145.0, 20.0),
            (130.0, 970.0, 145.0, 20.0),
            (1790.0, 970.0, 145.0, 20.0),
        ]
        if mode == "kill":
            flares += [
                (440.0, 75.0, 88.0, 12.0),
                (1480.0, 75.0, 88.0, 12.0),
                (440.0, 1005.0, 88.0, 12.0),
                (1480.0, 1005.0, 88.0, 12.0),
                (92.0, 410.0, 85.0, 11.0),
                (1828.0, 670.0, 85.0, 11.0),
                (960.0, 68.0, 95.0, 13.0),
                (960.0, 1012.0, 95.0, 13.0),
            ]
        for fx, fy, fl, cr in flares:
            rgb, a = draw_starburst_flare(rgb, a, xx, yy, fx, fy, fl, cr, glow, white)
        # Scattered soft sparkling pearl dots along outer 10%
        rng = np.random.RandomState(42)
        for _ in range(36 if mode == "hit" else 76):
            side = rng.randint(0, 4)
            if side == 0:
                px, py = rng.uniform(40, w - 40), rng.uniform(18, 125)
            elif side == 1:
                px, py = rng.uniform(40, w - 40), rng.uniform(h - 125, h - 18)
            elif side == 2:
                px, py = rng.uniform(18, 165), rng.uniform(120, h - 120)
            else:
                px, py = rng.uniform(w - 165, w - 18), rng.uniform(120, h - 120)
            pr = rng.uniform(2.5, 6.5)
            dm = np.clip(0.5 - (np.hypot(xx - px, yy - py) - pr) / 1.8, 0.0, 1.0)
            rgb, a = alpha_over(rgb, a, np.broadcast_to(white, rgb.shape), dm * 0.90)

    elif preset == "cloud_lace":
        # Scalloped pastel cloud-and-lace perimeter frame + glossy 3D corner clouds + floating stars/hearts (open oval center!)
        edge_x = cx - ax
        ov = np.hypot((xx - cx) / 760.0, (yy - cy) / 420.0)
        vig = np.clip((ov - 0.88) / 0.52, 0.0, 1.0) ** 1.85
        cw = np.clip(np.abs(nx) * 0.45 + np.abs(ny) * 0.55, 0.0, 1.0)[..., None]
        pastel_wash = (primary * 0.55 + white * 0.45) * (1.0 - cw) + (accent * 0.65 + white * 0.35) * cw
        rgb, a = alpha_over(rgb, a, pastel_wash, vig * (0.24 if mode == "hit" else 0.42))

        # Scalloped pastel lace frame arching deeper near corners to carve a clean open oval window
        tb_base = 30.0 if mode == "hit" else 48.0
        tb_curve = tb_base + ((ax / cx) ** 2) * (44.0 if mode == "hit" else 68.0)
        tb_amp = 12.0 if mode == "hit" else 17.0
        d_tb = edge_y - (tb_curve + tb_amp * np.abs(np.sin(xx * math.pi / 68.0)))

        lr_base = 34.0 if mode == "hit" else 54.0
        lr_curve = lr_base + ((ay / cy) ** 2) * (52.0 if mode == "hit" else 76.0)
        lr_amp = 12.0 if mode == "hit" else 17.0
        d_lr = edge_x - (lr_curve + lr_amp * np.abs(np.sin(yy * math.pi / 68.0)))

        lace_d = smin(d_tb, d_lr, k=26.0)
        lace_rim_col = accent * 0.55 + white * 0.45
        lace_fill_col = white * 0.88 + primary * 0.12
        rgb, a = alpha_over(rgb, a, np.broadcast_to(accent * 0.65 + primary * 0.35, rgb.shape), np.exp(-np.maximum(lace_d, 0.0) / 22.0) * (0.30 if mode == "hit" else 0.46))
        rgb, a = alpha_over(rgb, a, np.broadcast_to(lace_rim_col, rgb.shape), np.clip(0.5 - (lace_d - 4.5) / 1.6, 0.0, 1.0) * 0.90)
        lace_m = np.clip(0.5 - lace_d / 1.6, 0.0, 1.0)
        lace_shade = np.clip(-lace_d / 42.0, 0.0, 1.0)[..., None]
        rgb, a = alpha_over(rgb, a, lace_fill_col * (0.94 + 0.06 * lace_shade) + primary * 0.06 * (1.0 - lace_shade), lace_m * 0.94)

        # Delicate inner lace ribbon piping + stitched eyelet dots along each scallop arch
        piping = np.clip(0.5 - (np.abs(lace_d + 13.0) - 1.8) / 1.3, 0.0, 1.0) * lace_m
        rgb, a = alpha_over(rgb, a, np.broadcast_to(accent * 0.60 + white * 0.40, rgb.shape), piping * 0.72)
        ex_mod = ((xx + 34.0) % 68.0) - 34.0
        ey_mod = ((yy + 34.0) % 68.0) - 34.0
        eye_tb = np.hypot(ex_mod, edge_y - (tb_curve + 1.5)) - 4.2
        eye_lr = np.hypot(edge_x - (lr_curve + 1.5), ey_mod) - 4.2
        eye_m = np.clip(0.5 - np.minimum(eye_tb, eye_lr) / 1.3, 0.0, 1.0) * lace_m
        rgb, a = alpha_over(rgb, a, np.broadcast_to(accent * 0.45 + primary * 0.55, rgb.shape), eye_m * 0.78)

        # Glossy 3D plush corner cloud puffs (mirrored via ax, ay -> 4 corners well outside center 60%)
        if mode == "hit":
            lobes = [(930.0, 508.0, 72.0), (855.0, 518.0, 56.0), (938.0, 442.0, 54.0), (892.0, 468.0, 46.0)]
        else:
            lobes = [
                (925.0, 505.0, 92.0), (835.0, 514.0, 74.0), (750.0, 522.0, 54.0),
                (934.0, 422.0, 72.0), (870.0, 452.0, 62.0), (944.0, 352.0, 50.0),
            ]
        cd = np.full((h, w), 1e4, dtype=np.float32)
        spec_cloud = np.zeros((h, w), dtype=np.float32)
        for lx, ly, lr in lobes:
            ld = np.hypot(ax - lx, ay - ly) - lr
            cd = smin(cd, ld, k=16.0)
            dx_l = (ax - lx) / lr
            dy_l = (ay - ly) / lr
            r2 = dx_l * dx_l + dy_l * dy_l
            nz = np.sqrt(np.maximum(0.0, 1.0 - r2))
            sp = np.clip(nz * 0.72 - dx_l * 0.36 - dy_l * 0.48, 0.0, 1.0) ** 5.0
            spec_cloud = np.maximum(spec_cloud, sp * (r2 < 0.92))
        rgb, a = alpha_over(rgb, a, np.broadcast_to(accent * 0.55 + glow * 0.45, rgb.shape), np.exp(-np.maximum(cd, 0.0) / 24.0) * 0.44)
        rgb, a = alpha_over(rgb, a, np.broadcast_to(accent * 0.62 + white * 0.38, rgb.shape), np.clip(0.5 - (cd - 4.2) / 1.5, 0.0, 1.0) * 0.94)
        c_fill = np.clip(0.5 - cd / 1.5, 0.0, 1.0)
        c_depth = np.clip(-cd / 56.0, 0.0, 1.0)[..., None]
        c_col = np.clip((primary * 0.38 + white * 0.62) * (1.0 - c_depth) + white * c_depth + white * spec_cloud[..., None] * 0.55, 0.0, 1.0)
        rgb, a = alpha_over(rgb, a, c_col, c_fill * 0.98)

        # Floating pastel 5-point stars (ax, ay mirrored)
        stars = [(776.0, 456.0, 18.0, 14.0, secondary), (886.0, 344.0, 15.0, -18.0, glow), (650.0, 492.0, 14.0, 8.0, accent)]
        if mode == "kill":
            stars += [
                (708.0, 472.0, 22.0, -10.0, secondary),
                (906.0, 265.0, 17.0, 20.0, glow),
                (520.0, 496.0, 15.0, -14.0, secondary),
                (824.0, 396.0, 13.0, 24.0, white),
            ]
        for sx, sy, sr, srot, scol in stars:
            sd_s = sd_star_poly(ax, ay, sx, sy, sr, sr * 0.46, 5, srot)
            rgb, a = alpha_over(rgb, a, np.broadcast_to(scol, rgb.shape), np.exp(-np.maximum(sd_s, 0.0) / 10.0) * 0.48)
            rgb, a = alpha_over(rgb, a, np.broadcast_to(white, rgb.shape), np.clip(0.5 - (sd_s - 2.6) / 1.4, 0.0, 1.0) * 0.94)
            rgb, a = alpha_over(rgb, a, scol * 0.78 + white * 0.22 * np.clip(-sd_s / 8.0, 0.0, 1.0)[..., None], np.clip(0.5 - sd_s / 1.4, 0.0, 1.0) * 0.96)

        # Upright glossy pastel hearts around outer perimeter (never inverted on bottom edge!)
        heart_specs = [
            (158.0, 182.0, 20.0, -14.0, accent),
            (1762.0, 182.0, 20.0, 14.0, accent),
            (158.0, 896.0, 20.0, 12.0, primary * 0.4 + accent * 0.6),
            (1762.0, 896.0, 20.0, -12.0, primary * 0.4 + accent * 0.6),
        ]
        if mode == "kill":
            heart_specs += [
                (312.0, 88.0, 18.0, -10.0, accent),
                (1608.0, 88.0, 18.0, 10.0, accent),
                (312.0, 992.0, 18.0, 10.0, glow * 0.45 + accent * 0.55),
                (1608.0, 992.0, 18.0, -10.0, glow * 0.45 + accent * 0.55),
                (112.0, 415.0, 16.0, -16.0, accent),
                (1808.0, 665.0, 16.0, 16.0, accent),
                (960.0, 64.0, 22.0, 0.0, accent),
                (960.0, 1016.0, 22.0, 0.0, accent),
            ]
        for hx, hy, hsz, hrot, hcol in heart_specs:
            hd = sd_heart(xx, yy, hx, hy, hsz, hrot)
            rgb, a = alpha_over(rgb, a, np.broadcast_to(hcol, rgb.shape), np.exp(-np.maximum(hd, 0.0) / 10.0) * 0.44)
            rgb, a = alpha_over(rgb, a, np.broadcast_to(white, rgb.shape), np.clip(0.5 - (hd - 2.6) / 1.4, 0.0, 1.0) * 0.95)
            hf = np.clip(0.5 - hd / 1.4, 0.0, 1.0)
            glint = np.clip(0.5 - (np.hypot(xx - (hx - hsz * 0.24), yy - (hy - hsz * 0.20)) - hsz * 0.14) / 1.4, 0.0, 1.0) * hf
            rgb, a = alpha_over(rgb, a, np.clip(hcol * (0.86 + 0.14 * np.clip(-hd / (hsz * 0.5), 0.0, 1.0)[..., None]) + white * glint[..., None] * 0.72, 0.0, 1.0), hf * 0.96)

        if mode == "kill":
            for fx, fy, fl, cr in [
                (560.0, 66.0, 52.0, 8.0), (1360.0, 66.0, 52.0, 8.0),
                (560.0, 1014.0, 52.0, 8.0), (1360.0, 1014.0, 52.0, 8.0),
                (96.0, 540.0, 56.0, 8.5), (1824.0, 540.0, 56.0, 8.5),
            ]:
                rgb, a = draw_starburst_flare(rgb, a, xx, yy, fx, fy, fl, cr, glow, white, diag_scale=0.45)

    elif preset == "gothic_filigree":
        # Top-edge & corner metallic silver/gold gothic cathedral crest & thorny filigree + subtle dark rim vignette
        vig = np.clip(box_d / 0.34, 0.0, 1.0) ** 2.1
        rgb, a = alpha_over(rgb, a, np.broadcast_to(dark, rgb.shape), vig * (0.34 if mode == "hit" else 0.56))
        rgb, a = alpha_over(rgb, a, np.broadcast_to(accent, rgb.shape), (vig ** 1.6) * (0.08 if mode == "hit" else 0.14))

        metal_col = primary * 0.74 + chrome * 0.26
        trim_col = secondary * 0.68 + chrome * 0.32
        gd = np.full((h, w), 1e4, dtype=np.float32)
        hd = np.full((h, w), 1e4, dtype=np.float32)

        # 1. Four-corner tapered gothic brackets + inner hairline rails (ax, ay mirrored)
        h_end = 645.0 if mode == "hit" else 588.0
        v_end = 310.0 if mode == "hit" else 236.0
        gd = np.minimum(gd, sd_tapered_segment(ax, ay, 936.0, 514.0, h_end, 514.0, 6.8, 1.5))
        gd = np.minimum(gd, sd_tapered_segment(ax, ay, 936.0, 514.0, 936.0, v_end, 6.8, 1.5))
        hd = np.minimum(hd, sd_tapered_segment(ax, ay, 918.0, 496.0, h_end + 36.0, 496.0, 2.4, 0.8))
        hd = np.minimum(hd, sd_tapered_segment(ax, ay, 918.0, 496.0, 918.0, v_end + 32.0, 2.4, 0.8))

        # Corner inward gothic spearhead + flanking barbs
        sp_x = 808.0 if mode == "hit" else 776.0
        sp_y = 424.0 if mode == "hit" else 400.0
        gd = np.minimum(gd, sd_tapered_segment(ax, ay, 934.0, 512.0, sp_x, sp_y, 7.2, 1.1))
        gd = np.minimum(gd, sd_tapered_segment(ax, ay, 862.0, 460.0, 818.0, 468.0, 4.6, 0.8))
        gd = np.minimum(gd, sd_tapered_segment(ax, ay, 862.0, 460.0, 870.0, 422.0, 4.6, 0.8))

        # Corner curved gothic C-scrolls
        gd = np.minimum(gd, sd_arc(ax, ay, 876.0, 468.0, 46.0, 15.0, 235.0, 5.6, taper=0.70))
        gd = np.minimum(gd, sd_arc(ax, ay, 768.0, 488.0, 34.0, -170.0, 22.0, 4.5, taper=0.72))
        gd = np.minimum(gd, sd_arc(ax, ay, 902.0, 378.0, 34.0, 65.0, 260.0, 4.5, taper=0.72))
        if mode == "kill":
            hd = np.minimum(hd, sd_arc(ax, ay, 830.0, 476.0, 22.0, -25.0, 195.0, 3.0, taper=0.75))
            hd = np.minimum(hd, sd_arc(ax, ay, 900.0, 424.0, 22.0, 115.0, 330.0, 3.0, taper=0.75))
            gd = np.minimum(gd, sd_arc(ax, ay, 678.0, 496.0, 26.0, -165.0, 18.0, 3.6, taper=0.75))
            gd = np.minimum(gd, sd_arc(ax, ay, 912.0, 294.0, 26.0, 72.0, 255.0, 3.6, taper=0.75))

        # Sharp briar thorns along corner brackets
        thorns = [
            (858.0, 514.0, 838.0, 484.0), (792.0, 514.0, 774.0, 486.0), (722.0, 514.0, 706.0, 491.0),
            (936.0, 446.0, 906.0, 428.0), (936.0, 386.0, 908.0, 370.0), (936.0, 330.0, 913.0, 318.0),
        ]
        if mode == "kill":
            thorns += [(650.0, 514.0, 636.0, 494.0), (936.0, 272.0, 914.0, 260.0)]
        for x0, y0, x1, y1 in thorns:
            gd = np.minimum(gd, sd_tapered_segment(ax, ay, x0, y0, x1, y1, 4.8, 0.7))

        # 2. Top-edge Gothic Cathedral Crest (symmetrical around cx, well above y=216!)
        tx = np.abs(xx - cx)
        c_span = 270.0 if mode == "hit" else 420.0
        gd = np.minimum(gd, sd_tapered_segment(tx, yy, 18.0, 30.0, c_span, 30.0, 5.2, 1.1))
        hd = np.minimum(hd, sd_tapered_segment(tx, yy, 32.0, 44.0, c_span * 0.72, 44.0, 2.2, 0.8))
        # Central cathedral spire & flared gothic cross
        gd = np.minimum(gd, sd_tapered_segment(tx, yy, 0.0, 54.0, 0.0, 12.0, 7.6, 1.2))
        gd = np.minimum(gd, sd_tapered_segment(tx, yy, 0.0, 54.0, 0.0, 102.0 if mode == "hit" else 144.0, 8.2, 1.1))
        gd = np.minimum(gd, sd_tapered_segment(tx, yy, 0.0, 54.0, 32.0 if mode == "hit" else 50.0, 54.0, 6.2, 1.4))
        gd = np.minimum(gd, sd_arc(tx, yy, 68.0, 66.0, 52.0, -155.0, -15.0, 5.2, taper=0.72))
        if mode == "kill":
            gd = np.minimum(gd, sd_arc(tx, yy, 156.0, 56.0, 44.0, -165.0, 12.0, 4.4, taper=0.75))
            gd = np.minimum(gd, sd_arc(tx, yy, 248.0, 46.0, 34.0, -160.0, 10.0, 3.4, taper=0.78))
            for bx0, by0, bx1, by1 in [
                (108.0, 30.0, 124.0, 58.0), (196.0, 30.0, 212.0, 54.0), (294.0, 30.0, 308.0, 50.0),
                (38.0, 86.0, 62.0, 112.0),
            ]:
                gd = np.minimum(gd, sd_tapered_segment(tx, yy, bx0, by0, bx1, by1, 4.4, 0.7))

            # Matching compact bottom-center gothic counter-finial (yy in [988..1068], well outside center 60%)
            by = h - yy
            gd = np.minimum(gd, sd_tapered_segment(tx, by, 14.0, 28.0, 265.0, 28.0, 4.8, 1.0))
            gd = np.minimum(gd, sd_tapered_segment(tx, by, 0.0, 44.0, 0.0, 12.0, 6.4, 1.1))
            gd = np.minimum(gd, sd_tapered_segment(tx, by, 0.0, 44.0, 0.0, 88.0, 6.8, 1.0))
            gd = np.minimum(gd, sd_tapered_segment(tx, by, 0.0, 44.0, 34.0, 44.0, 5.0, 1.2))
            gd = np.minimum(gd, sd_arc(tx, by, 62.0, 52.0, 42.0, -152.0, -18.0, 4.2, taper=0.74))

        # Shade fine hairline trim underneath, then main beveled chrome/gold metalwork on top
        rgb, a = shade_metallic(rgb, a, hd, xx, yy, trim_col, dark, white, glow, bevel_w=4.0, outline_w=1.8, glow_amt=0.14)
        rgb, a = shade_metallic(rgb, a, gd, xx, yy, metal_col, dark, white, glow, bevel_w=7.5, outline_w=2.5, glow_amt=0.22)

        # Inset faceted gothic diamond gems (top crest + 4 corner studs + bottom counter-crest on Kill)
        gems = [(cx, 54.0, 11.0, 17.0)]
        for gx, gy in [(cx - 912.0, cy - 492.0), (cx + 912.0, cy - 492.0), (cx - 912.0, cy + 492.0), (cx + 912.0, cy + 492.0)]:
            gems.append((gx, gy, 9.0, 12.0))
        if mode == "kill":
            gems.append((cx, h - 44.0, 9.0, 13.0))
        for gx, gy, gw, gh in gems:
            dd = (np.abs(xx - gx) / gw + np.abs(yy - gy) / gh - 1.0) * min(gw, gh)
            rgb, a = alpha_over(rgb, a, np.broadcast_to(accent, rgb.shape), np.exp(-np.maximum(dd, 0.0) / 10.0) * 0.45)
            rgb, a = alpha_over(rgb, a, np.broadcast_to(dark, rgb.shape), np.clip(0.5 - (dd - 2.4) / 1.3, 0.0, 1.0) * 0.96)
            gf = np.clip(0.5 - dd / 1.3, 0.0, 1.0)
            facet = np.where((xx < gx) ^ (yy < gy), 0.74, 1.08)[..., None]
            gl = np.clip(1.0 - np.hypot(xx - (gx - gw * 0.25), yy - (gy - gh * 0.25)) / (gw * 0.55), 0.0, 1.0)[..., None]
            rgb, a = alpha_over(rgb, a, np.clip(accent * facet + white * gl * 0.65, 0.0, 1.0), gf * 0.98)

        if mode == "kill":
            for fx, fy, fl, cr in [
                (cx, 54.0, 74.0, 9.0),
                (cx - sp_x, cy - sp_y, 50.0, 7.0), (cx + sp_x, cy - sp_y, 50.0, 7.0),
                (cx - sp_x, cy + sp_y, 50.0, 7.0), (cx + sp_x, cy + sp_y, 50.0, 7.0),
            ]:
                rgb, a = draw_starburst_flare(rgb, a, xx, yy, fx, fy, fl, cr, glow, white, diag_scale=0.42)
    else:
        raise ValueError(f"Unknown preset: {preset}")

    # MANDATORY HARD SAFETY GUARD: guarantee center 60% (x in [384..1536], y in [216..864]) has alpha == 0!
    safe_margin = np.maximum(np.abs(xx - cx) - 576.0, np.abs(yy - cy) - 324.0)
    a *= np.clip(safe_margin / 40.0, 0.0, 1.0)

    rgba = np.empty((h, w, 4), dtype=np.uint8)
    rgba[..., :3] = np.clip(np.round(rgb * 255.0), 0, 255).astype(np.uint8)
    rgba[..., 3] = np.clip(np.round(a * 255.0), 0, 255).astype(np.uint8)
    c60 = rgba[216:864, 384:1536, 3]
    assert int(c60.max()) == 0, f"Center 60% not clear! max={c60.max()}"
    return rgba, int(c60.max()), float((rgba[..., 3] > 8).mean() * 100.0)


def main():
    argv = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else sys.argv[1:]
    ap = argparse.ArgumentParser()
    ap.add_argument(
        "--preset",
        required=True,
        choices=["street_arcade", "motorsport", "mono_editorial", "mecha_hud", "starburst_clean", "cloud_lace", "gothic_filigree"],
    )
    ap.add_argument("--id", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--primary", default="#f3ddc1")
    ap.add_argument("--accent", default="#ff3a98")
    ap.add_argument("--glow", default="#29e8ff")
    ap.add_argument("--secondary", default="#ffd43b")
    ap.add_argument("--dark", default="#181a22")
    args = ap.parse_args(argv)

    pal = {
        "primary": args.primary,
        "accent": args.accent,
        "glow": args.glow,
        "secondary": args.secondary,
        "dark": args.dark,
    }
    for mode, fname in [("hit", f"{args.id}.png"), ("kill", f"{args.id}_kill.png")]:
        rgba, c60_max, cov = render_preset(args.preset, mode, pal)
        out_p = os.path.join(args.out, fname)
        save_rgba_png(out_p, rgba)
        print(f"@@CLEAN_SCREEN preset={args.preset} mode={mode} path={out_p} center60_max_alpha={c60_max} coverage={cov:.1f}%")


if __name__ == "__main__":
    main()
