import argparse
import json
import math
import os
import random
import sys

import bpy
from mathutils import Vector

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts", "blender"))

from ornate_kit import OrnateKit


class ScorpionSet:
    def __init__(self):
        self.shell = ((0, "#120c0f"), (0.55, "#2b1d22"), (1, "#7a5348"))
        self.brass = ((0, "#3a2208"), (0.5, "#b0772a"), (1, "#ffe0a0"))
        self.amber = ((0, "#2e0801"), (0.35, "#9c2a02"), (0.7, "#ff7a08"), (1, "#ffd36a"))
        self.gem = ((0, "#5a1200"), (0.5, "#ff6a00"), (1, "#fff0b0"))
        self.kit = OrnateKit({
            "chitin": {"metallic": 0.35, "roughness": 0.3, "coat": 0.6, "wear": 0.55, "edge": "#b98a5c", "grain": 0.25},
            "brass": {"metallic": 1, "roughness": 0.24, "wear": 0.5, "edge": "#fff0c8"},
            "amber": {"metallic": 0.25, "roughness": 0.2, "coat": 0.6, "emission": 0.22},
            "gem": {"metallic": 0, "roughness": 0.08, "coat": 1, "emission": 0.55},
        })

    def machete(self):
        back=lambda t:-.016-.010*math.sin(t*2.6)+.036*t**2.6
        edge=lambda t:.018+.027*math.sin(min(t*1.25,1)*2.2)*(1-t**5)+.010*t-.0045*(abs(math.sin(t*math.pi*5))**.6)*(t<.42)-(.0165*t**9)
        self.kit.crystal_blade(.060,.436,back,edge,.0115,'amber',self.amber,rows_=16,cols=5,bevel=.22)
        self.kit.spine(.060,.345,lambda t:back(t*.758),.0185,'chitin',self.shell,hooks=6,height=.0125,sweep=.026,cover=.40,edge_fn=lambda t:edge(t*.758),trim='brass',trim_stops=self.brass)
        for s in(1,-1):
            self.kit.scroll((.008,.078),.015,'brass',self.brass,face=s,y=.0072,lean=1.2); self.kit.scroll((.010,.112),.013,'brass',self.brass,face=s,turn=-1,y=.0070,lean=1.5)
        for s in(1,-1):
            self.kit.talon([(.004,s*.007,.040),(.026,s*.010,.058),(.037,s*.008,.088),(.026,s*.006,.118)],.0085,'chitin',self.shell)
            self.kit.talon([(-.004,s*.0085,.042),(-.028,s*.0125,.050),(-.038,s*.0125,.074),(-.032,s*.0125,.098)],.0078,'chitin',self.shell)
            self.kit.talon([(.006,s*.010,.044),(.014,s*.0115,.070),(.008,s*.0095,.102)],.0048,'brass',self.brass)
            self.kit.gem((0,s*.0135,.054),.0085,'gem',self.gem,(0,s,0)); self.kit.setting((0,s*.0135,.054),.0085,'brass',self.brass,(0,s,0))
        self.kit.lathe([(.0105,-.040),(.0135,-.030),(.0125,-.012),(.0142,.006),(.0128,.022),(.0150,.034),(.0165,.044),(.0120,.052)],'chitin',self.shell,oval=.82)
        for ph in(0,math.pi): self.kit.wrap(-.031,.024,.0152,2.0,.0026,'brass',self.brass,phase=ph,oval=.84)
        self.kit.talon([(0,0,-.034),(-.008,0,-.046),(-.024,0,-.052),(-.036,0,-.040)],.0105,'chitin',self.shell)
        self.kit.lathe([(.0125,-.043),(.0155,-.040),(.0155,-.035),(.0125,-.032)],'brass',self.brass,oval=.85)

    def poolcue(self):
        self.kit.lathe([(.0120,-.120),(.0150,-.105),(.0150,-.04),(.0145,.05),(.0135,.2),(.0125,.36),(.0125,.47),(.0135,.50)],'chitin',self.shell)
        for z in(-.108,-.052,.044,.20,.345,.478): self.kit.lathe([(.0140,z),(.0172,z+.003),(.0172,z+.009),(.0140,z+.012)],'brass',self.brass)
        for s in range(5): self.kit.talon([(-.013,0,.505+s*.030-(s>1)*0),(-.026-.004*s,0,.512+s*.030),(-.034-.005*s,0,.500+s*.030)],.0062,'amber',self.amber,steps=8,seg=8)
        for ph in range(3): self.kit.wrap(.215,.342,.0136,1.4,.0024,'amber',self.amber,phase=ph*math.tau/3)
        for ph in(0,math.pi): self.kit.wrap(.062,.196,.0143,2.6,.0022,'brass',self.brass,phase=ph)
        self.kit.segments([(0,0,.488),(.004,0,.55),(-.012,0,.612),(-.030,0,.655),(-.026,0,.692)],lambda t:.0185*(1-.42*t),7,'chitin',self.shell,flat=.92)
        self.kit.talon([(-.028,0,.684),(-.012,0,.712),(.014,0,.706),(.030,0,.672)],.0125,'amber',self.amber,flat=.7,power=.7)
        for a in range(4):
            x,y=math.cos(a*math.pi/2+.78),math.sin(a*math.pi/2+.78)
            self.kit.talon([(x*.011,y*.011,.484),(x*.024,y*.024,.505),(x*.025,y*.025,.540),(x*.015,y*.015,.566)],.0052,'brass',self.brass,up=(-y,x,0))
        for s in(1,-1): self.kit.gem((.001,s*.0190,.522),.0070,'gem',self.gem,(0,s,0)); self.kit.setting((.001,s*.0190,.522),.0070,'brass',self.brass,(0,s,0))
        self.kit.talon([(0,0,-.112),(.004,0,-.128),(.002,0,-.140)],.0120,'amber',self.amber,flat=1)

    def knuckle(self):
        for i,z in enumerate((-.036,-.012,.012,.036)):
            ring=[(.023,-.024+math.cos(a)*.0150,z+math.sin(a)*.0140) for a in (j/20*math.tau for j in range(21))]
            self.kit.cord(ring,.0052,'chitin',self.shell,seg=10,taper=False)
            self.kit.talon([(.023,-.034,z),(.023,-.050,z+.002),(.021,-.063,z+.009)],.0082,'amber',self.amber,steps=10,seg=8,up=(1,0,0))
            self.kit.talon([(.031,-.040,z-.004),(.034,-.050,z),(.030,-.057,z+.004)],.0034,'brass',self.brass,steps=8,seg=6,up=(1,0,0))
        self.kit.segments([(.023,.002,-.058),(.023,.014,-.030),(.023,.017,0),(.023,.014,.030),(.023,.002,.058),(.023,-.014,.074),(.021,-.034,.082)],lambda t:.0092*(1-.35*max(t-.6,0)/.4),12,'chitin',self.shell,flat=.95,up=(1,0,0))
        for z in(-.046,-.024,0,.024,.046): self.kit.talon([(.023,-.012,z),(.023,.004,z),(.023,.022,z)],.0072,'chitin',self.shell,steps=6,seg=8,power=.05,keel=0,up=(1,0,0))
        self.kit.talon([(.021,-.032,.080),(.021,-.050,.084),(.021,-.060,.074)],.0075,'amber',self.amber,up=(1,0,0))
        self.kit.talon([(.023,.004,-.056),(.023,-.010,-.066),(.023,-.026,-.064)],.0080,'chitin',self.shell,up=(1,0,0))
        for s in(1,-1): self.kit.gem((.023+s*.0085,.017,0),.0075,'gem',self.gem,(s,0,0)); self.kit.setting((.023+s*.0085,.017,0),.0075,'brass',self.brass,(s,0,0))

    def kill_prop(self):
        P=[(0,0,-.06),(-.10,0,.24),(-.17,0,.56),(-.10,0,.86),(.10,0,1.00),(.26,0,.93)]
        self.kit.segments(P,lambda t:.100*(1-.5*t),10,'chitin',self.shell,flat=.9,seg=8)
        self.kit.talon([(.25,0,.94),(.36,0,.88),(.39,0,.74),(.32,0,.58)],.072,'amber',self.amber,steps=9,seg=8)
        for i in range(6):
            a=i/6*math.tau+.4; x,y=math.cos(a),math.sin(a)
            self.kit.crystal_blade(-.05,.18+.13*((i*7)%5)/5,lambda t:-.055*(1-t)**.6+.05*t,lambda t:.055*(1-t)**.6+.052*t,.085,'amber',self.amber,rows_=4,cols=2,seed=i,move=(.17*x,.17*y,0),yaw=a)
        for q,(x,z) in enumerate([(-.15,.26),(-.26,.42),(-.27,.62),(-.21,.82),(-.06,1.00)]):
            self.kit.talon([(x+.06,0,z),(x-.02,0,z+.03),(x-.05,0,z+.11)],.028,'amber',self.amber,steps=5,seg=6)

    def sprite(self, index):
        r = random.random
        if index < 8:
            w, a, b = 0.010 + 0.012 * r(), r() * 0.5 + 0.2, r() * 0.4
            self.kit.crystal_blade(-0.04, 0.04, lambda t: -w * math.sin(math.pi * (t ** (0.6 + a))) - 0.0005, lambda t: w * (1 + b) * math.sin(math.pi * (t ** (1.3 - a))) + 0.0005, 0.016, "amber", self.amber, rows_=4, cols=2, seed=index + 3, bevel=0.35)
        elif index < 12:
            c = 0.6 + 0.5 * r()
            self.kit.talon([(-0.012 * c, 0, -0.036), (0.012 * c, 0, -0.018), (0.016 * c, 0, 0.012), (-0.006, 0, 0.038)], 0.010, "amber", self.amber, steps=12, seg=8, keel=0.5)
        else:
            for part in range(4):
                x, z, s = (r() - 0.5) * 0.05, (r() - 0.5) * 0.05, 0.004 + 0.006 * r()
                self.kit.crystal_blade(z - s * 1.6, z + s * 1.6, lambda t: x - s * math.sin(math.pi * t) - 0.0003, lambda t: x + s * 1.2 * math.sin(math.pi * t) + 0.0003, s * 1.2, "amber", self.amber, rows_=3, cols=2, seed=index * 7 + part)

    def sprites(self, folder):
        os.makedirs(folder, exist_ok=True)
        materials = self.kit.materials()
        scene = bpy.context.scene
        scene.render.film_transparent = True
        scene.render.image_settings.color_mode = "RGBA"
        random.seed(5)
        for index in range(16):
            self.sprite(index)
            item = self.kit.build(f"sprite_{index}", materials)
            item.rotation_euler = (random.random() * 0.5 - 0.25, random.random() * 0.4 - 0.2, random.random() * 1.2 - 0.6)
            bpy.context.view_layer.update()
            item.location -= sum((item.matrix_world @ Vector(corner) for corner in item.bound_box), Vector()) / 8
            self.kit.studio(os.path.join(folder, f"amber_{index}.png"), [item], size=(256, 256), samples=24, view=(0, -1, 0), zoom=1.12)
            for other in list(scene.objects):
                bpy.data.objects.remove(other)

    def run(self, args):
        bpy.ops.wm.read_factory_settings(use_empty=True)
        if args.piece == "sprites":
            self.sprites(args.out)
            return
        materials = self.kit.materials()
        getattr(self, args.piece)()
        sharp = 50 if args.piece == "kill_prop" else 38
        if args.game:
            sid = "prop_scorp_tail" if args.piece == "kill_prop" else "scorp"
            _, info = self.kit.finish(sid, args.piece, materials, args.out, ydr_dir=os.path.join(args.out, "stream"), bake=512 if args.piece == "kill_prop" else 1024, samples=24, sharp=sharp)
            print("SET_DONE", json.dumps(info, default=str))
            return
        os.makedirs(args.out, exist_ok=True)
        item = self.kit.build(args.piece, materials, sharp)
        turn = {"poolcue": (0, 62, 0), "machete": (0, 48, 0), "knuckle": (0, 0, -90), "kill_prop": (0, 0, 0)}[args.piece]
        item.rotation_euler = [math.radians(angle) for angle in turn]
        bpy.context.view_layer.update()
        self.kit.studio(os.path.join(args.out, args.piece + ".png"), [item], view=(-0.35, -1, 0.25) if args.piece == "knuckle" else (0.35, -1, 0.12))
        print("SET_PREVIEW", args.piece, "tris", self.kit.tris(item))


if __name__ == "__main__":
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    parser = argparse.ArgumentParser(prog="ornate_set.example.py")
    parser.add_argument("--piece", required=True, choices=["machete", "poolcue", "knuckle", "kill_prop", "sprites"])
    parser.add_argument("--out", required=True)
    parser.add_argument("--game", action="store_true")
    ScorpionSet().run(parser.parse_args(argv))
