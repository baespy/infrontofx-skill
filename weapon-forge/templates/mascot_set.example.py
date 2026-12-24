import argparse
import json
import math
import os
import sys

import bpy
from mathutils import Matrix, Vector

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts", "blender"))

from hardware_kit import HardwareKit


class CatAndMackerelSet:
    def __init__(self, out):
        self.out = out
        self.kit = HardwareKit(os.path.join(out, "decals"))
        k = self.kit
        k.material("fur", "#f08a24", 0, 0.62, skin=0.25)
        k.material("dark", "#c95f10", 0, 0.62, skin=0.2)
        k.material("cream", "#fff0d8", 0, 0.58, skin=0.25)
        k.material("eye", "#1d1410", 0, 0.08, coat=1)
        k.material("shine", "#ffffff", 0, 0.2, glow=0.6)
        k.material("nose", "#f0747e", 0, 0.4, skin=0.3)
        k.material("blue", "#2f8fd8", 0, 0.35, coat=0.6)
        k.material("gold", "#ffc93a", 0.75, 0.22)
        k.material("edge", "#e3ecf2", 0.55, 0.24)

    def ellipse(self, x, y, rx, ry, count=32):
        return [(x + rx * math.cos(i / count * math.tau), y + ry * math.sin(i / count * math.tau)) for i in range(count)]

    def place(self, centre, radius, turn=(0, 0)):
        spin = Matrix.Rotation(math.radians(turn[1]), 4, "Y") @ Matrix.Rotation(math.radians(turn[0]), 4, "X")
        return Matrix.Translation(Vector(centre) * 0.001) @ spin @ Matrix.Scale(radius / 15, 4)

    def ear(self, side):
        balls = []
        for i in range(7):
            t = i / 6
            balls.append(((side * (9.2 + 3.4 * t), 0.4 * t, 8 + 10.6 * t), (5.2 * (1 - t) ** 0.8 + 1.1, 2.6 * (1 - t) ** 0.7 + 1, 3)))
        return balls

    def head(self, centre, radius):
        k, move = self.kit, self.place(centre, radius)
        skull = [((0, 0, 0), (16.2, 12.6, 12.6)), ((0, -1.5, -3.5), (15.8, 11.6, 9.4))]
        k.soft("skull", skull + self.ear(1) + self.ear(-1), "fur", 0.7, 8, 3000, move)
        for x in (1, -1):
            inner = [((x * (9.6 + 0.5 * i), -2.8 + 0.1 * i, 9.5 + 1.4 * i), (3.1 * (1 - i / 4) ** 0.8 + 0.7, 1.2, 1.9)) for i in range(5)]
            k.soft("inner", inner, "nose", 0.45, 4, 260, move)
            k.soft("eye", [((x * 6.6, -11.1, 0.6), (2.9, 1.5, 3.6))], "eye", 0.4, 1, 340, move)
            k.soft("shine", [((x * 6.6 + 1, -12.5, 2), (1.05, 0.5, 1.2))], "shine", 0.22, 1, 90, move)
            k.soft("shine", [((x * 6.6 - 1, -12.45, -0.9), 0.55)], "shine", 0.18, 1, 50, move)
            k.soft("cheek", [((x * 14.2, -3.6, 1.6), (1.9, 3.6, 0.95))], "dark", 0.35, 2, 160, move)
            k.soft("cheek", [((x * 14, -3.4, -2), (1.9, 3.3, 0.9))], "dark", 0.35, 2, 160, move)
            k.soft("brow", [((x * 3.7, -6.6, 10), (1.05, 3, 2.3), x * 8, "Y")], "dark", 0.35, 2, 160, move)
        k.soft("brow", [((0, -6.8, 10.6), (1.2, 3.6, 2.6))], "dark", 0.35, 2, 180, move)
        muzzle = [((3, -10.6, -5), (4.4, 3, 3.7)), ((-3, -10.6, -5), (4.4, 3, 3.7)), ((0, -9.8, -7.6), (4.6, 2.8, 2.6))]
        k.soft("muzzle", muzzle, "cream", 0.4, 3, 700, move)
        k.soft("mouth", [((0, -12.9, -7.6), (1.7, 1.1, 1.3))], "nose", 0.25, 1, 90, move)
        k.soft("nose", [((0, -13.5, -2.6), (1.8, 1.2, 1.2))], "nose", 0.25, 1, 120, move)

    def fish(self, centre, radius, turn):
        k, move = self.kit, self.place(centre, radius, turn)
        body = [((0, 0, 0), (5, 3, 10)), ((0, 0, -11), (1.8, 1.4, 3.5)), ((3, 0, -15.5), (1.8, 1, 4.2), -38, "Y"), ((-3, 0, -15.5), (1.8, 1, 4.2), 38, "Y")]
        k.soft("fish", body, "blue", 0.5, 3, 700, move)
        k.soft("belly", [((2.6, 0, 1), (3.3, 2.75, 7.6))], "cream", 0.4, 2, 300, move)
        for y in (1, -1):
            k.soft("eye", [((0.4, y * 2.75, 5.6), (1.1, 0.55, 1.1))], "eye", 0.25, 1, 80, move)

    def back(self, t):
        return -8 - 10.5 * math.sin(math.pi * min(t * 1.04, 1) ** 0.92) ** 0.9 + 11 * t ** 5

    def edge(self, t):
        return 10.5 + 9 * math.sin(math.pi * min(t * 1.02, 1) ** 0.95) ** 0.9 - 7 * t ** 6

    def fish_blade(self, z0, z1):
        at = lambda points: [((z - z0) * 10, (x + 24) * 20) for z, x in points]
        navy, items = "#1d5f9e", []
        for i in range(13):
            root = 58 + i * 10.2
            t = (root - z0) / (z1 - z0)
            start, length = self.back(t) - 1, (self.edge(t) - self.back(t)) * (0.44 if i % 2 else 0.34)
            wave = [(root + 3 * math.sin(q * 5.2) + q * 4, start + length * q, 2.1 * (1 - q) ** 0.6 + 0.25) for q in (n / 12 for n in range(13))]
            items.append({"poly": at([(z + w, x) for z, x, w in wave] + [(z - w, x) for z, x, w in wave[::-1]]), "color": navy, "over": 0.1})
        gill = [(196 - 5.5 * math.cos(q), -1 + 11 * math.sin(q)) for q in (i / 16 * math.pi - math.pi / 2 for i in range(17))]
        items.append({"poly": at(gill + [(z + 1.1, x) for z, x in gill[::-1]]), "color": navy, "over": 0.15})
        for z, x, rx, ry, colour, over in ((202.5, 6.2, 2.6, 1.9, "#f59aa0", 0.2), (211, -0.5, 4.6, 4.6, "#ffffff", 0.2), (211, -0.5, 3.1, 3.1, "#1d1410", 0.3), (212.2, -1.7, 1.05, 1.05, "#ffffff", 0.4)):
            items.append({"poly": at(self.ellipse(z, x, rx, ry)), "color": colour, "over": over})
        self.kit.decal("fish", ((z1 - z0) * 10, 960), items)
        tones = ((0, "#3f9be0"), (0.38, "#7cc4ee"), (0.6, "#e8f6fd"), (1, "#ffffff"))
        self.kit.material("blade", "#dff1fb", 0.05, 0.45, coat=0.12, decal=("fish", z0, z1 - z0, -24, 24), ramp=("X", -18, 15, tones))
        self.kit.curved_blade(z0, z1, self.back, self.edge, 2.5, "blade", "edge", shoulder=0.74)

    def knife(self):
        k = self.kit
        self.fish_blade(40, 232)
        k.soft("grip", [((0.6 * math.sin(z * 0.12), 0, z), (11.2 + 1.3 * math.cos(z * 0.2), 8.6, 8)) for z in range(-36, 34, 5)], "fur", 0.9, 10, 3600)
        for z in (-26, -14, -2, 10):
            for x in (1, -1):
                line = [(x * 2.8, 8.5, z - 1.4), (x * 8, 6.9, z + 0.4), (x * 11.9, 2.4, z + 1.6), (x * 11.9, -2.4, z + 1.6), (x * 8, -6.9, z + 0.4), (x * 2.8, -8.5, z - 1.4)]
                k.tube(line, 1.6, "dark", 8, 4, lambda t: 0.3 + 0.8 * math.sin(math.pi * t) ** 0.6)
        k.lathe([(11.2, 22.5), (12.4, 24), (12.4, 28), (11.2, 29.5)], "blue", bevel=0.8)
        k.soft("bell", [((0, -12.6, 24.6), 4.2)], "gold", 0.4, 1, 420)
        self.head((1, -0.7, 44), 17.6)
        for x in (6.2, -6.2):
            toes = [((x + q, -6, 69.8 - abs(q) * 0.35), (1.55, 1.7, 1.9)) for q in (-2.5, 0, 2.5)]
            k.soft("paw", [((x, -5, 66), (4, 3.2, 4.6))] + toes, "cream", 0.45, 3, 520)
            k.soft("paw", [((x, 5, 66), (4, 3.2, 4.6))], "cream", 0.45, 3, 260)
        k.soft("butt", [((0, 0, -39), (11.4, 9.4, 8.2))], "cream", 0.7, 3, 700)
        k.tube([(2, 0, -42), (10, 0, -51), (20, 0, -53), (27.5, 0, -46), (24.5, 0, -38), (18.5, 0, -39.5)], 3.5, "fur", 12, 7, lambda t: 1 - 0.12 * t)
        k.soft("tail", [((18.2, 0, -39.8), (4.1, 3.8, 3.8))], "cream", 0.5, 2, 260)

    def radius(self, z):
        return 16.6 - (z + 130) * 0.005 if z < 340 else 14.25 - (z - 340) * 0.008

    def shaft(self, low, high, material, step=24):
        count = max(1, round((high - low) / step))
        heights = [low + (high - low) * i / count for i in range(count + 1)]
        return self.kit.lathe([(self.radius(z), z) for z in heights], material, bevel=0.5)

    def small_fish(self, x, y, size, colour, turn):
        body = [(1.9 * math.cos(q), 0.82 * math.sin(q) * (1 - 0.12 * math.cos(q))) for q in (i / 28 * math.tau for i in range(28))]
        tail = [(-1.6, 0), (-2.75, 0.85), (-2.35, 0), (-2.75, -0.85)]
        c, s = math.cos(turn), math.sin(turn)
        at = lambda points: [(x + (u * c - v * s) * size, y + (u * s + v * c) * size) for u, v in points]
        eye = self.ellipse(1.15, 0.18, 0.17, 0.17, 14)
        return [{"poly": at(body), "color": colour, "over": 0.1}, {"poly": at(tail), "color": colour, "over": 0.1}, {"poly": at(eye), "color": "#ffffff", "over": 0.2}]

    def poolcue(self):
        k, items = self.kit, []
        for i in range(8):
            items += self.small_fish(230 + i * 430, 410 if i % 2 else 290, 62, "#2f8fd8" if i % 2 else "#f08a24", 0.25 if i % 2 else -0.25)
        k.decal("cue", (3700, 700), items)
        k.material("print", "#fff3df", 0, 0.5, coat=0.12, decal=("cue", 168, 370, -35, 35))
        toes = [((q, -10.5, -141.5 + abs(q) * 0.12), (4.3, 6.4, 5.2)) for q in (-8.6, 0, 8.6)]
        k.soft("foot", [((0, 0, -130), (16.6, 16.6, 12)), ((0, -1, -137), (16.8, 16.4, 7))] + toes, "cream", 0.9, 4, 1500)
        for q in (-8.6, 0, 8.6):
            k.soft("bean", [((q, -17, -140.5 + abs(q) * 0.12), (2.1, 1.3, 2.5))], "nose", 0.35, 1, 130)
        k.soft("bean", [((0, -16.6, -130.5), (4.2, 1.7, 3.2)), ((3, -16.2, -132), (2.4, 1.2, 2.2)), ((-3, -16.2, -132), (2.4, 1.2, 2.2))], "nose", 0.4, 2, 220)
        self.shaft(-121, 150, "fur")
        for i in range(9):
            z = -98 + i * 28
            r = self.radius(z)
            if i % 2:
                k.lathe([(r - 1.6, z - 4.4), (r + 1.2, z - 3), (r + 1.2, z + 3), (r - 1.6, z + 4.4)], "dark", bevel=0.4)
                continue
            for x in (1, -1):
                line = [((r + 0.1) * math.cos(q) * x, (r + 0.1) * math.sin(q), z + 3 * math.cos((q + 1) * 1.4)) for q in (-1.15 + 2.3 * n / 8 for n in range(9))]
                k.tube(line, 2.3, "dark", 8, 3, lambda t: 0.25 + 0.85 * math.sin(math.pi * t) ** 0.7)
        k.lathe([(17.2, 150.2), (18, 152), (18, 160), (17.2, 161.8)], "blue", bevel=0.8)
        k.soft("bell", [((0, -18.6, 154.5), 4.6)], "gold", 0.45, 1, 420)
        self.shaft(162, 566, "print")
        k.lathe([(14.6, 566.2), (15.4, 568), (15.4, 574), (14.6, 575.8)], "blue", bevel=0.8)
        k.soft("neck", [((0, 0, z), (13.5, 12.5, 10)) for z in (584, 594)], "fur", 0.9, 3, 500)
        self.head((0, 0, 620), 32)
        self.fish((0, -4, 657), 30, (0, 90))

    def run(self, args):
        getattr(self, args.piece)()
        item = self.kit.join(args.piece)
        print("SET_TRIS", args.piece, self.kit.tris(item))
        if args.game:
            _, info = self.kit.game(item, "catfish", args.piece, args.out, os.path.join(args.out, "stream"), bake=args.bake)
            print("SET_DONE", json.dumps(info, default=str))
            return
        cue = args.piece == "poolcue"
        item.matrix_world = Matrix.Rotation(math.radians(58 if cue else 40), 4, "Y")
        self.kit.shop(os.path.join(args.out, args.piece + ".png"), [item], floor="#b9dcf0", size=(1600, 1100) if cue else (1200, 1100), samples=args.samples, view=(0.04, -1, -0.12), contrast=False, power=0.7)


if __name__ == "__main__":
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    parser = argparse.ArgumentParser(prog="mascot_set.example.py")
    parser.add_argument("--piece", required=True, choices=["knife", "poolcue"])
    parser.add_argument("--out", required=True)
    parser.add_argument("--game", action="store_true")
    parser.add_argument("--bake", type=int, default=1024)
    parser.add_argument("--samples", type=int, default=24)
    arguments = parser.parse_args(argv)
    arguments.out = os.path.abspath(arguments.out)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    CatAndMackerelSet(arguments.out).run(arguments)
