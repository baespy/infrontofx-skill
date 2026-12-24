import argparse
import json
import math
import os
import sys

import bpy
from mathutils import Matrix

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts", "blender"))

from hardware_kit import HardwareKit


class ZeroNineSet:
    def __init__(self, out):
        self.out = out
        self.kit = HardwareKit(os.path.join(out, "decals"))
        fonts = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "poster-forge", "engine", "fonts")
        self.big = os.path.join(fonts, "BebasNeue-Regular.ttf")
        self.small = os.path.join(fonts, "Michroma-Regular.ttf")

    def label(self, name, size, number, number_at, x, y, k, kind, spec):
        ink = "#eceef0"
        items = [
            {"text": "09", "font": self.big, "size": number, "at": number_at, "color": ink},
            {"box": (x - 50 * k, y - 160 * k, x - 34 * k, y + 50 * k), "color": "#ff580a"},
            {"text": "ZERO-NINE", "font": self.small, "size": 78 * k, "at": (x, y), "color": ink},
            {"text": kind, "font": self.small, "size": 35 * k, "at": (x + 2, y - 54 * k), "color": ink},
            {"text": spec, "font": self.small, "size": 27 * k, "at": (x + 2, y - 90 * k), "color": "#aaaeb4"},
        ]
        at = x + 2
        for width in (6, 3, 9, 3, 3, 6, 12, 3, 6, 3, 9, 6, 3, 3, 12, 6, 3, 9, 3, 6):
            items.append({"box": (at, y - 160 * k, at + width * k, y - 112 * k), "color": ink})
            at += (width + 6) * k
        return self.kit.decal(name, size, items)

    def materials(self, plate):
        k = self.kit
        k.material("plate", "#1a1c1f", 0.75, 0.42, grain=0.35, decal=plate)
        k.material("satin", "#dfe2e6", 1, 0.24, brush=0.22)
        k.material("grip", "#e9e7e2", 0, 0.55, grain=0.5)
        k.material("accent", "#ff4e08", 0, 0.42, coat=0.3)
        k.material("steel", "#8d9197", 1, 0.3, grain=0.2)
        k.material("white", "#e9e7e2", 0, 0.36, coat=0.25)
        k.material("frame", "#121316", 0.2, 0.6, grain=0.4)

    def knife(self):
        self.label("knife", (2000, 700), 250, (655, 270), 905, 370, 0.40, "UTILITY KNIFE", "8CR / 160 MM")
        self.materials(("knife", 30, 200, 30, -40))
        self.kit.blade(
            [(-11, 42), (-15, 64), (-15, 150), (13.5, 222), (17.29, 218), (16.5, 60), (12, 54), (12, 42)], 2.5,
            [((3.5, 42), (5.5, 215), (16.5, 60), (17.2, 200)), ((-12.6, 146), (16.2, 217), (-15, 150), (13.5, 222))],
            "plate", "satin", [(-7.2, 79, 26, 5)], [(-11.9 - i * 0.4, 49 + i * 3.2) for i in range(6)])
        self.kit.handle(
            2.5,
            [(-12.6, 46), (-10.5, 30), (-12, 10), (-10.8, -12), (-12.5, -30), (-10.5, -46), (8, -50), (16, -42), (11, -29), (10, -10), (12.2, 9), (10.5, 25), (13.5, 34), (20, 38.5), (19, 46)],
            [1, 10, 14, 14, 10, 5, 5, 5, 10, 12, 12, 9, 6, 2, 1],
            [(-9.8, 38), (-9, 28), (-10.2, 10), (-9.1, -11), (-10.4, -28), (-8.6, -33.5), (7, -33.5), (9, -28), (8.3, -9.5), (10.5, 9), (8.8, 25), (8.6, 32), (2.4, 39.5)],
            [2, 10, 14, 14, 6, 3, 3, 7, 12, 12, 9, 4, 3],
            (-2, -41, 3.4), [(-0.4, -21), (0.2, 26)], [-9.5 + i * 7 for i in range(4)], 6.6, 3.2, "frame", "accent", "grip", "steel")
        self.kit.loop(-2, -39.4, -52.4, 5.4, 1.3, "accent")

    def radius(self, z):
        return 17.4 - (z + 130) * 0.0052 if z < 340 else 14.95 - (z - 340) * 0.0112

    def shaft(self, low, high, *materials, step=30, **options):
        count = max(1, round((high - low) / step))
        heights = [low + (high - low) * i / count for i in range(count + 1)]
        return self.kit.lathe([(self.radius(z), z) for z in heights], *materials, **options)

    def poolcue(self):
        self.label("poolcue", (2000, 700), 330, (70, 235), 480, 390, 0.88, "BREAK CUE", "MAPLE / 840 MM")
        self.materials(("poolcue", 172, 200, 35, -35))
        k = self.kit
        k.lathe([(10, -142), (14.6, -142), (16.4, -139.5), (16.4, -134)], "frame", bevel=0.8)
        k.lathe([(17.5, -133.6), (17.5, -112)], "satin", bevel=0.6, cuts=[k.groove(-117, 1.2, 16.5, 30, 0, "satin")])
        k.lathe([(17.9, -111.8), (17.9, -108.6)], "accent", bevel=0.6)
        self.shaft(-108.4, 150, "grip", bevel=0.4, segments=1, cuts=[k.groove(z, 1.8, 15.2, 26, -0.5, "grip") for z in range(-92, 142, 18)])
        k.lathe([(16.6, 150.2), (16.6, 153.6)], "accent", bevel=0.6)
        self.shaft(153.8, 560, "plate", "white", step=17, bevel=0.3, segments=1, split=(505, 1.7), cuts=[k.groove(505, 1.5, 12, 50, math.atan(-1.7), "plate")])
        k.lathe([(12.8, 560.2), (12.8, 580)], "satin", bevel=0.45, cuts=[k.groove(z, 1, 11.8, 26, 0, "satin") for z in (565, 575)])
        self.shaft(580.2, 672, "white", bevel=0.3)
        k.lathe([(11.7, 672.2), (11.7, 675)], "accent", bevel=0.5)
        k.lathe([(11.1, 675.2), (10.9, 687)], "satin", bevel=0.4)
        k.lathe([(10.7, 687.2), (10.6, 691), (8.6, 694), (4.5, 695.4)], "frame", bevel=0.4)

    def run(self, args):
        bpy.ops.wm.read_factory_settings(use_empty=True)
        getattr(self, args.piece)()
        item = self.kit.join(args.piece)
        print("SET_TRIS", args.piece, self.kit.tris(item))
        if args.game:
            _, info = self.kit.game(item, "zeronine", args.piece, args.out, os.path.join(args.out, "stream"), bake=args.bake)
            print("SET_DONE", json.dumps(info, default=str))
            return
        item.matrix_world = Matrix.Rotation(math.radians(68), 4, "Y")
        self.kit.shop(os.path.join(args.out, args.piece + ".png"), [item], samples=args.samples)


if __name__ == "__main__":
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    parser = argparse.ArgumentParser(prog="hardware_set.example.py")
    parser.add_argument("--piece", required=True, choices=["knife", "poolcue"])
    parser.add_argument("--out", required=True)
    parser.add_argument("--game", action="store_true")
    parser.add_argument("--bake", type=int, default=1024)
    parser.add_argument("--samples", type=int, default=24)
    arguments = parser.parse_args(argv)
    arguments.out = os.path.abspath(arguments.out)
    ZeroNineSet(arguments.out).run(arguments)
