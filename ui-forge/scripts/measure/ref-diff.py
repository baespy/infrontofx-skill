"""Where does a render differ from its reference picture? Numbers to look at, not a pass mark.

  python ref-diff.py ref.png out.png [--box x,y,w,h ...] [--skip x,y,w,h ...] [--blur 2] [--grid 6x8] [--png diff.png]
  python ref-diff.py --selftest

--box   compare only inside these boxes (the card, not the game behind it); --skip leaves boxes out (logos, photos, live numbers).
--blur  blur both pictures first: 0 for a sharp screenshot, 2 for a frame of a video or an enlarged picture.
Prints the mean error (0 to 255) and the worst cells with the average colour of each side, so a wrong fill or a shifted
block can be read off. It cannot judge a font: in one trial the render with the lower number had the wrong letter shapes.
Needs numpy and Pillow. Writes only the --png file.
"""
import argparse
import sys

import numpy as np
from PIL import Image, ImageFilter


def compare(ref, out, boxes=(), skips=(), blur=2.0, grid=(6, 8)):
    if ref.size != out.size:
        raise ValueError(f"size differs: reference {ref.size[0]}x{ref.size[1]}, render {out.size[0]}x{out.size[1]}: set the viewport to the reference size first")
    w, h = ref.size
    keep = np.zeros((h, w), bool) if boxes else np.ones((h, w), bool)
    for x, y, bw, bh in boxes:
        keep[y:y + bh, x:x + bw] = True
    for x, y, bw, bh in skips:
        keep[y:y + bh, x:x + bw] = False
    if not keep.any():
        raise ValueError("nothing left to compare: check --box and --skip")
    soft = (lambda i: i.filter(ImageFilter.GaussianBlur(blur))) if blur else (lambda i: i)
    r = np.asarray(soft(ref), np.float32)
    o = np.asarray(soft(out), np.float32)
    err = np.abs(r - o).mean(2)
    ys, xs = np.where(keep)
    x0, x1, y0, y1 = xs.min(), xs.max() + 1, ys.min(), ys.max() + 1
    cells = []
    for i in range(grid[0]):
        for j in range(grid[1]):
            a, b = y0 + (y1 - y0) * i // grid[0], y0 + (y1 - y0) * (i + 1) // grid[0]
            c, d = x0 + (x1 - x0) * j // grid[1], x0 + (x1 - x0) * (j + 1) // grid[1]
            k = keep[a:b, c:d]
            if k.any():
                cells.append((float(err[a:b, c:d][k].mean()), int(c), int(a), int(d - c), int(b - a), r[a:b, c:d][k].mean(0), o[a:b, c:d][k].mean(0)))
    return float(err[keep].mean()), sorted(cells, key=lambda t: -t[0]), err, keep


def picture(ref, err, keep, path):
    base = np.asarray(ref, np.float32) * 0.35 + 255 * 0.65
    a = np.clip(err / 60, 0, 1)[..., None] * keep[..., None]
    Image.fromarray((base * (1 - a) + np.array([255, 0, 0]) * a).astype(np.uint8)).save(path)


def selftest():
    ref = Image.new("RGB", (80, 60), (10, 20, 30))
    assert compare(ref, ref.copy())[0] == 0
    out = ref.copy()
    out.paste((110, 120, 130), (40, 30, 50, 40))
    mean, cells, _, _ = compare(ref, out, blur=0)
    assert abs(mean - 100 * 100 / 4800) < 0.01, mean
    assert cells[0][1:5] == (40, 30, 10, 10) and cells[0][0] == 100, cells[0]
    assert compare(ref, out, skips=[(40, 30, 10, 10)], blur=0)[0] == 0
    assert compare(ref, out, boxes=[(0, 0, 30, 60)], blur=0)[0] == 0
    for bad in (lambda: compare(ref, Image.new("RGB", (81, 60))), lambda: compare(ref, out, boxes=[(0, 0, 5, 5)], skips=[(0, 0, 9, 9)])):
        try:
            bad()
        except ValueError:
            continue
        raise AssertionError("accepted a comparison that cannot be made")
    print("ref-diff selftest ok")


def main():
    box = lambda s: tuple(max(0, int(v)) for v in s.split(","))
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("ref", nargs="?")
    p.add_argument("out", nargs="?")
    p.add_argument("--box", type=box, action="append", default=[])
    p.add_argument("--skip", type=box, action="append", default=[])
    p.add_argument("--blur", type=float, default=2.0)
    p.add_argument("--grid", default="6x8")
    p.add_argument("--png")
    p.add_argument("--selftest", action="store_true")
    a = p.parse_args()
    if a.selftest:
        return selftest()
    if not a.ref or not a.out or any(len(b) != 4 for b in a.box + a.skip):
        p.error("need ref.png out.png, and boxes as x,y,w,h")
    ref, out = Image.open(a.ref).convert("RGB"), Image.open(a.out).convert("RGB")
    try:
        mean, cells, err, keep = compare(ref, out, a.box, a.skip, a.blur, tuple(int(v) for v in a.grid.split("x")))
    except ValueError as e:
        sys.exit(str(e))
    print(f"mean error {mean:.2f}/255 over {keep.mean() * 100:.0f}% of the picture (blur {a.blur:g})")
    hexa = lambda c: "#" + "".join(f"{int(round(v)):02x}" for v in c)
    for e, x, y, w, h, rc, oc in cells[:8]:
        print(f"  {e:6.2f}  x={x} y={y} w={w} h={h}  reference {hexa(rc)}  render {hexa(oc)}")
    if a.png:
        picture(ref, err, keep, a.png)
        print(f"red = different: {a.png}")


if __name__ == "__main__":
    main()
