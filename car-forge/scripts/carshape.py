"""procedural car body cage for GTA V vehicles (pure Python + bmesh, used inside Blender).

The body is a low-poly control cage (like a modeller's subdivision cage): 21 stations along Y (front +Y), each a
closed cross-section of 11 control points per side, closed by gridded caps front and rear. Every cage face carries
integer attributes `part` (index into PARTS), `trim` (1 = dark trim material instead of paint) so the subdivision
surface keeps them, and the part split is identical at every LOD. Panel edges sit on cage edge loops, so doors,
bonnet, boot and bumpers have clean borders.

Coordinates are the game's: metres, +Y forward, +X right (passenger side), +Z up, origin = car origin (centre of
mass reference), ground at z = wheel_z - wheel_radius.
"""
import math

PARTS = ["bodyshell", "bonnet", "boot", "bumper_f", "bumper_r", "door_dside_f", "door_pside_f",
         "window_lf", "window_rf", "windscreen", "windscreen_r",
         "headlight_l", "headlight_r", "taillight_l", "taillight_r", "brakelight_l", "brakelight_r",
         "indicator_lf", "indicator_rf", "indicator_lr", "indicator_rr", "reversinglight_l", "reversinglight_r"]
PID = {n: i for i, n in enumerate(PARTS)}

# Default coupe profile: (y, value) control points, Catmull-Rom interpolated.
DEFAULT_PROFILE = {
    "w": [(-2.20, 0.80), (-2.12, 0.90), (-1.95, 0.95), (-1.20, 0.99), (-0.60, 0.95), (0.30, 0.925),
          (1.15, 0.94), (1.75, 0.905), (2.02, 0.84), (2.10, 0.76), (2.15, 0.70)],
    "zb": [(-2.20, -0.25), (-2.05, -0.35), (-1.80, -0.40), (1.75, -0.40), (2.00, -0.36), (2.15, -0.29)],
    "zbelt": [(-2.20, 0.19), (-1.90, 0.27), (-1.20, 0.30), (-0.40, 0.25), (0.70, 0.215), (1.00, 0.21),
              (1.20, 0.215), (1.50, 0.175), (1.85, 0.11), (2.00, 0.07), (2.15, 0.02)],
    "ztop": [(-2.20, 0.23), (-2.05, 0.31), (-1.75, 0.33), (-1.50, 0.37), (-1.05, 0.55), (-0.60, 0.665),
             (-0.20, 0.685), (0.15, 0.67), (0.45, 0.50), (0.72, 0.29), (0.90, 0.235), (1.20, 0.205),
             (1.50, 0.175), (1.80, 0.125), (2.02, 0.09), (2.10, 0.06), (2.15, 0.03)],
    "wtop": [(-2.20, 0.55), (-1.60, 0.63), (-1.10, 0.59), (-0.50, 0.56), (0.20, 0.56), (0.72, 0.63),
             (1.50, 0.62), (2.15, 0.52)],
}
STATIONS = [2.15, 2.10, 2.02, 1.80, 1.55, 1.30, 1.05, 0.86, 0.74, 0.45, 0.15, -0.15, -0.45, -0.75, -1.05,
            -1.30, -1.50, -1.75, -1.98, -2.12, -2.20]
# layout 2 (spec "detail_set": 2): lamps, grille and diffuser are cut in by cardetail.py, so the cage only
# splits panels: narrow bonnet and boot lids between fixed fenders, one-piece nose, tail panel, dark rear quarter glass
STATIONS2 = [2.15, 2.10, 2.02, 1.80, 1.55, 1.30, 1.05, 0.86, 0.74, 0.45, 0.15, -0.15, -0.45, -0.52, -0.80, -1.05,
             -1.30, -1.50, -1.75, -1.98, -2.12, -2.20]
SLANT2 = {15: {5: -0.16, 6: -0.06, 7: 0.05}}   # station index -> section point -> y shift: slanted rear edge of the quarter glass
NPTS = 11  # S0 S1 S2 S3 S4 S5 S6 S7 S7b S8 S9
CREASE_POINTS = (4,)  # shoulder line S4
CAP_COLS = 6


def catmull(points, y):
    pts = sorted(points)
    if y <= pts[0][0]:
        return pts[0][1]
    if y >= pts[-1][0]:
        return pts[-1][1]
    for i in range(len(pts) - 1):
        if pts[i][0] <= y <= pts[i + 1][0]:
            break
    p0 = pts[max(i - 1, 0)]
    p1, p2 = pts[i], pts[i + 1]
    p3 = pts[min(i + 2, len(pts) - 1)]
    t = (y - p1[0]) / (p2[0] - p1[0])
    # centripetal-ish: plain uniform Catmull-Rom on values, clamped slopes at the ends
    m1 = (p2[1] - p0[1]) / (p2[0] - p0[0]) * (p2[0] - p1[0])
    m2 = (p3[1] - p1[1]) / (p3[0] - p1[0]) * (p2[0] - p1[0])
    t2, t3 = t * t, t * t * t
    return (2 * t3 - 3 * t2 + 1) * p1[1] + (t3 - 2 * t2 + t) * m1 + (-2 * t3 + 3 * t2) * p2[1] + (t3 - t2) * m2


def section(y, prof):
    w, zb, zbelt = catmull(prof["w"], y), catmull(prof["zb"], y), catmull(prof["zbelt"], y)
    ztop, wtop = catmull(prof["ztop"], y), catmull(prof["wtop"], y)
    sh = catmull(prof["sh"], y) if "sh" in prof else 0.07          # shoulder width between body side and glass
    tuck = catmull(prof["tuck"], y) if "tuck" in prof else 0.0     # body side pushed in (-) or out (+) at mid height
    wtop = min(wtop, w - sh - 0.02)
    h = ztop - zbelt            # negative over the hood where the fenders stand above the hood centre
    hp = max(h, 0.0)
    pts = [
        (0.0, zb),
        (w - 0.08, zb),
        (w - 0.012, zb + 0.06),
        (w + tuck, zb + 0.58 * (zbelt - zb)),
        (w - 0.02, zbelt),
        (w - sh, zbelt + 0.012 + 0.03 * hp),
        ((w - sh) * 0.45 + wtop * 0.55, zbelt + 0.012 + 0.50 * (h - 0.012)),
        (wtop, zbelt + 0.93 * h if h > 0 else ztop - 0.25 * h),
        (wtop - 0.08, zbelt + 0.985 * h if h > 0 else ztop - 0.06 * h),
        (wtop * 0.5, ztop),
        (0.0, ztop + 0.004),
    ]
    return pts, {"w": w, "zb": zb, "zbelt": zbelt, "ztop": ztop, "wtop": wtop, "sh": sh}


def side_part(k, b, right):
    """Part name and trim flag for a side face in station gap k (0 = nose) and band b (0 = floor .. 9 = roof centre)."""
    s = "r" if right else "l"
    door = "door_pside_f" if right else "door_dside_f"
    if b <= 1 and k not in (0, 1, 18, 19):
        return "bodyshell", 1                      # floor pan and sill underside: dark
    if k in (0, 1):
        if b == 4:
            return "headlight_" + s, 0
        if b >= 5:
            return "bonnet", 0
        return "bumper_f", 1 if b <= 1 else 0
    if k == 2:
        if b == 4:
            return "headlight_" + s, 0
        if b == 3:
            return "indicator_%sf" % s, 0
        if b <= 2:
            return "bumper_f", 0
    if 2 <= k <= 6 and b >= 5:
        return "bonnet", 0
    if 8 <= k <= 11:
        if 2 <= b <= 4:
            return door, 0
        if b in (5, 6):
            return "window_%sf" % s, 0
        if k <= 9 and b >= 8:
            return "windscreen", 0
    if 13 <= k <= 15 and b >= 8:
        return "windscreen_r", 0
    if 16 <= k <= 19 and b >= 5:
        return "boot", 0
    if k == 18:
        if b == 4:
            return "taillight_" + s, 0
        if b == 3:
            return "brakelight_" + s, 0
    if k == 19:
        if b == 4:
            return "indicator_%sr" % s, 0
        if b == 3:
            return "reversinglight_" + s, 0
    if k in (18, 19) and b <= 2:
        return "bumper_r", 1 if b <= 1 else 0
    return "bodyshell", 0


def cap_part(front, b, c):
    """Part for a cap face: row b (band), column c (0 = right outer .. CAP_COLS-1 = left outer)."""
    outer = c in (0, CAP_COLS - 1)
    second = c in (1, CAP_COLS - 2)
    s = "r" if c < CAP_COLS // 2 else "l"
    if front:
        if b >= 6:
            return "bonnet", 0
        if b == 4 and (outer or second):
            return "headlight_" + s, 0
        if b == 3 and outer:
            return "indicator_%sf" % s, 0
        if b in (1, 2) and not outer:
            return "bumper_f", 1                   # grille
        return "bumper_f", 1 if b == 0 else 0
    if b >= 5:
        return "boot", 0
    if b == 4 and outer:
        return "taillight_" + s, 0
    if b == 3 and outer:
        return "brakelight_" + s, 0
    if b == 4 and second:
        return "indicator_%sr" % s, 0
    if b == 3 and second:
        return "reversinglight_" + s, 0
    return "bumper_r", 1 if b <= 1 else 0


def side_part2(k, b, right):
    s = "r" if right else "l"
    if k <= 2:
        return ("bonnet", 0) if k == 2 and b >= 7 else ("bumper_f", 1 if b <= 1 else 0)
    if k >= 19 and b <= 2:
        return "bumper_r", 1 if b <= 1 else 0
    if b <= 1:
        return "bodyshell", 1
    if k <= 6 and b >= 7:
        return "bonnet", 0
    if 8 <= k <= 11:
        if b <= 4:
            return ("door_pside_f" if right else "door_dside_f"), 0
        if b <= 6:
            return "window_%sf" % s, 0
        if k <= 9 and b >= 8:
            return "windscreen", 0
    if 13 <= k <= 14 and b in (5, 6):              # gap 12 stays paint: the B-pillar
        return "bodyshell", 1                      # fixed rear quarter glass (gloss dark, no glass group)
    if 14 <= k <= 16 and b >= 8:
        return "windscreen_r", 0
    if k >= 17 and b >= 7:
        return "boot", 0
    return "bodyshell", 0


def cap_part2(front, b, c):
    if front:
        return "bumper_f", 1 if b <= 1 else 0
    if b >= 7:
        return "boot", 0
    return ("bodyshell", 0) if b >= 3 else ("bumper_r", 1 if b <= 1 else 0)


def build_cage(bm, prof=None, stations=None, layout=1):
    """Fill an empty bmesh with the body cage. Returns info dict (sections per station)."""
    prof = prof or DEFAULT_PROFILE
    stations = stations or (STATIONS2 if layout == 2 else STATIONS)
    side_fn, cap_fn = (side_part2, cap_part2) if layout == 2 else (side_part, cap_part)
    lay_part = bm.faces.layers.int.new("part")
    lay_trim = bm.faces.layers.int.new("trim")
    rings, infos = [], []
    for y in stations:
        pts, info = section(y, prof)
        infos.append(info)
        pts = [(x, y, z) for x, z in pts]
        for j, dy in (SLANT2.get(len(rings), {}) if layout == 2 else {}).items():
            x, z = section(y + dy, prof)[0][j]
            pts[j] = (x, y + dy, z)
        right = [bm.verts.new(p) for p in pts]
        left = [right[0]] + [bm.verts.new((-x, yy, z)) for x, yy, z in pts[1:-1]] + [right[-1]]
        rings.append((right, left))
    lay_part = bm.faces.layers.int.get("part")
    lay_trim = bm.faces.layers.int.get("trim")
    for k in range(len(stations) - 1):
        (r0, l0), (r1, l1) = rings[k], rings[k + 1]
        for b in range(NPTS - 1):
            for side, (a0, a1) in (("r", (r0, r1)), ("l", (l0, l1))):
                if side == "r":
                    vs = [a0[b], a0[b + 1], a1[b + 1], a1[b]]
                else:
                    vs = [a0[b], a1[b], a1[b + 1], a0[b + 1]]
                if len(set(vs)) < 3:
                    continue
                vs = list(dict.fromkeys(vs))
                f = bm.faces.new(vs)
                name, trim = side_fn(k, b, side == "r")
                f[lay_part] = PID[name]
                f[lay_trim] = trim
    # caps: grid rows between right S_j and left S_j for j = 1..NPTS-2, fans to S0 and S9
    for front, idx in ((True, 0), (False, len(stations) - 1)):
        right, left = rings[idx]
        y = stations[idx]
        bulge = 0.025 if front else 0.02
        grid = []
        for j in range(1, NPTS - 1):
            row = []
            for c in range(CAP_COLS + 1):
                t = c / CAP_COLS
                if c == 0:
                    row.append(right[j])
                elif c == CAP_COLS:
                    row.append(left[j])
                else:
                    p = right[j].co.lerp(left[j].co, t)
                    # layout 2 fades the bulge out towards the top and bottom rows: they meet the flat ring there and pinched
                    fade = (0.0, 0.3, 0.8, 1.0, 1.0, 0.7, 0.4, 0.2, 0.0)[j - 1] if layout == 2 else 1.0
                    p.y = y + (bulge if front else -bulge) * fade * (1 - (2 * t - 1) ** 2)
                    row.append(bm.verts.new(p))
            grid.append(row)
        bottom, top = right[0], right[-1]
        for c in range(CAP_COLS):
            # bottom fan (band 0) and top fan (band NPTS-2)
            for vs, b in (([bottom, grid[0][c + 1], grid[0][c]], 0), ([top, grid[-1][c], grid[-1][c + 1]], NPTS - 2)):
                if not front:
                    vs = vs[::-1]
                f = bm.faces.new(vs)
                name, trim = cap_fn(front, b, c)
                f[lay_part], f[lay_trim] = PID[name], trim
            for j in range(len(grid) - 1):
                vs = [grid[j][c], grid[j][c + 1], grid[j + 1][c + 1], grid[j + 1][c]]
                if not front:
                    vs = vs[::-1]
                f = bm.faces.new(vs)
                name, trim = cap_fn(front, j + 1, c)
                f[lay_part], f[lay_trim] = PID[name], trim
    import bmesh
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    # creases: shoulder line, and every border between glass/lights and the body (crisp outlines after subsurf)
    cl = bm.edges.layers.float.get("crease_edge") or bm.edges.layers.float.new("crease_edge")
    lay_part, lay_trim = bm.faces.layers.int.get("part"), bm.faces.layers.int.get("trim")
    sharp_parts = {PID[n] for n in PARTS if n.startswith(("window", "windscreen", "head", "tail", "brake",
                                                          "indicator", "reversing"))}
    s4 = set()
    for right, left in rings:
        s4.add(right[4])
        s4.add(left[4])
    s2 = {v for right, left in rings for v in (right[2], left[2])} if layout == 2 else set()
    for e in bm.edges:
        a, b = e.verts
        if a in s2 and b in s2 and abs(a.co.y - b.co.y) > 1e-6:
            e[cl] = 0.6                            # sill line
        elif a in s4 and b in s4 and abs(a.co.y - b.co.y) > 1e-6:
            e[cl] = 1.0
        elif len(e.link_faces) == 2:
            p0, p1 = e.link_faces[0][lay_part], e.link_faces[1][lay_part]
            if p0 != p1 and (p0 in sharp_parts or p1 in sharp_parts):
                e[cl] = 0.7
            elif layout == 2 and e.link_faces[0][lay_trim] != e.link_faces[1][lay_trim] and min(a.co.z, b.co.z) > 0.1:
                e[cl] = 0.7                        # outline of the quarter glass
    return {"stations": stations, "sections": infos}


def crease_edges(bm):
    """Edges along the shoulder line (both sides) get full subdivision crease for a crisp character line."""
    out = []
    for e in bm.edges:
        a, b = e.verts
        if abs(a.co.y - b.co.y) < 1e-6:
            continue
        out.append(e)
    return out
