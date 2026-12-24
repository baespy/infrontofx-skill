import argparse
import math
import os
import sys

import bpy

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts", "blender"))

from hardware_kit import HardwareKit
from mathutils import Matrix


class PrintedKnives:
    def __init__(s,prints): s.k=HardwareKit(prints)
    def base(s,grip,accent,frame='#121316',gr=.55):
        k=s.k; k.material('satin','#dfe2e6',1,.24,brush=.22); k.material('grip',grip,0,gr,grain=.5); k.material('accent',accent,0,.4,coat=.4); k.material('steel','#9a9ea6',1,.28,grain=.2); k.material('frame',frame,.3,.5,grain=.4)
    def shade(s,name,fn):
        m=s.k.mats[name]; N,L=m.node_tree.nodes,m.node_tree.links; b=[n for n in N if n.type=='BSDF_PRINCIPLED'][0]; tc=N.new('ShaderNodeTexCoord'); fn(N,L,b,tc)
    def ramp(s,N,stops):
        r=N.new('ShaderNodeValToRGB'); 
        while len(r.color_ramp.elements)<len(stops): r.color_ramp.elements.new(.5)
        for e,(p,c) in zip(r.color_ramp.elements,stops): e.position=p; e.color=s.k.linear(c)
        return r
    def cut(s,o,cuts):
        for i,c in enumerate(cuts): m=o.modifiers.new('x%d'%i,'BOOLEAN'); m.object=c; m.operation='DIFFERENCE'; m.solver='EXACT'; c.hide_render=True; o.modifiers.move(len(o.modifiers)-1,i)
    def tri(s,x,z,w,h): return s.k.item('cut',s.k.prism([(x-6,z-w/2),(x+h,z-w*.15),(x-6,z+w/2)],-9,9),'frame')
    def hold(s,grooves=True,sc=(0,)):
        s.k.handle(2.7,[(-12.6,48),(-10.5,30),(-12,10),(-10.8,-12),(-12.5,-30),(-10.5,-46),(8,-50),(16,-42),(11,-29),(10,-10),(12.2,9),(10.5,25),(13.5,34),(21,38.5),(20,48)],[1,10,14,14,10,5,5,5,10,12,12,9,6,2,1],[(-9.8,38),(-9,28),(-10.2,10),(-9.1,-11),(-10.4,-28),(-8.6,-33.5),(7,-33.5),(9,-28),(8.3,-9.5),(10.5,9),(8.8,25),(8.6,32),(2.4,39.5)],[2,10,14,14,6,3,3,7,12,12,9,4,3],(-2,-41,3.4),[(-.4,-21),(.2,26)],[-9.5+i*7 for i in range(4)] if grooves else [],7.6,3.2,'frame','accent','grip','steel')
    def sticker(s):
        k=s.k; s.base('#141518','#ffd21f'); k.material('plate','#17090b',0,.42,coat=.15,decal=('chili',38,200,25,-25)); k.material('fruit','#d3121f',0,.12,coat=1); k.material('leaf','#4fae35',0,.4)
        o=k.curved_blade(44,238,lambda t:-14.5-3.0*math.sin(min(t/.66,1)*math.pi)+(0 if t<.66 else 5*math.sin((t-.66)/.34*math.pi)+31.5*((t-.66)/.34)**1.5),lambda t:14+10.5*math.sin(t**1.25*math.pi)**.9*(1-.25*t)+3.6*t**6,2.7,'plate','satin',shoulder=.74)
        s.cut(o,[s.tri(-15.2-2.4*math.sin((i+2)/14*math.pi),68+i*8.6,8.0,5.2) for i in range(10)]); s.hold(); k.loop(-2,-39.4,-53.5,6.2,1.2,'steel')
        k.tube([(-2,0,-52),(-4,0,-58),(-1,0,-70),(5,0,-82),(15,0,-90)],6.2,'fruit',24,10,lambda t:(.55+.55*math.sin(min(t*2.6,1)*math.pi/2))*(1-t**2.4)**.7+.04); k.lathe([(6.6,-57),(5.2,-53.6),(1.5,-52)],'leaf',bevel=.6).location.x=-.0027
    def wave(s):
        k=s.k; s.base('#ece3d0','#d8211d','#16181d'); k.material('plate','#f3ead8',0,.42,coat=.12,decal=('wave',38,200,25,-25))
        k.blade([(-11,44),(-16,60),(-16,196),(-8,212),(18,238),(19.5,206),(19.5,64),(13,52),(12,44)],2.7,[((9,44),(9.8,204),(18.6,64),(18.6,206)),((9.8,204),(-14,214),(18.8,206),(17.4,238))],'plate','satin',[]); s.hold()
        k.loop(-2,-39.4,-53.5,6.2,1.2,'accent')
    def cyber(s):
        k=s.k; s.base('#101216','#19f0d8','#1b1e25'); k.material('plate','#0b0d12',.4,.30,coat=.3,decal=('cyber',38,200,25,-25)); k.material('edge','#0fd6c0',0,.2,coat=.3,glow=.75)
        def glow(N,L,b,tc):
            ink=[n for n in N if n.type=='MIX' and n.data_type=='RGBA'][-1]; src=b.inputs['Base Color'].links[0].from_socket; L.new(src,b.inputs['Emission Color']); b.inputs['Emission Strength'].default_value=.55
        s.shade('plate',glow)
        o=k.blade([(-12,44),(-17.5,56),(-17.5,116),(-11.5,126),(-11.5,170),(-15.5,178),(-13,196),(18.5,240),(20,232),(20,62),(13,52),(12,44)],3.0,[((13.8,44),(14.6,238),(19.4,62),(19.4,232))],'plate','edge',[(-2.5,146,40,5)]); s.cut(o,[k.item('cut',k.prism(k.pill(-9.5,z,13,3.6),-9,9),'frame') for z in(66,84,102)]); s.hold(); k.loop(-2,-39.4,-53.5,6.2,1.2,'accent')
    def damascus(s):
        k=s.k; s.base('#5a2f18','#c8923a','#c8923a',.38); k.material('plate','#9aa0a8',1,.26); k.material('edge','#eef1f4',1,.16,brush=.12)
        def dam(N,L,b,tc):
            mp=N.new('ShaderNodeMapping'); mp.inputs['Scale'].default_value=(1.0,.35,.30); no=N.new('ShaderNodeTexNoise'); no.inputs['Scale'].default_value=80; no.inputs['Detail'].default_value=3.0; ma=N.new('ShaderNodeMath'); ma.operation='MULTIPLY'; ma.inputs[1].default_value=30; fr=N.new('ShaderNodeMath'); fr.operation='PINGPONG'; fr.inputs[1].default_value=.5
            L.new(tc.outputs['Object'],mp.inputs[0]); L.new(mp.outputs[0],no.inputs['Vector']); L.new(no.outputs[0],ma.inputs[0]); L.new(ma.outputs[0],fr.inputs[0]); r=s.ramp(N,((.0,'#34383f'),(.16,'#4d525b'),(.26,'#a9afb8'),(.40,'#ced3da'),(.5,'#868c96'))); L.new(fr.outputs[0],r.inputs[0]); L.new(r.outputs[0],b.inputs['Base Color']); bu=N.new('ShaderNodeBump'); bu.inputs['Strength'].default_value=.35; bu.inputs['Distance'].default_value=.0002; L.new(fr.outputs[0],bu.inputs['Height']); L.new(bu.outputs[0],b.inputs['Normal'])
        s.shade('plate',dam)
        def wood(N,L,b,tc):
            mp=N.new('ShaderNodeMapping'); mp.inputs['Scale'].default_value=(150,120,9); no=N.new('ShaderNodeTexNoise'); no.inputs['Scale'].default_value=1.3; no.inputs['Detail'].default_value=7; no.inputs['Distortion'].default_value=1.4; L.new(tc.outputs['Object'],mp.inputs[0]); L.new(mp.outputs[0],no.inputs['Vector']); r=s.ramp(N,((.30,'#2a120a'),(.45,'#6b3417'),(.56,'#a2592a'),(.72,'#d08a4a'))); L.new(no.outputs[0],r.inputs[0]); L.new(r.outputs[0],b.inputs['Base Color']); b.inputs['Coat Weight'].default_value=.8; b.inputs['Coat Roughness'].default_value=.12
        s.shade('grip',wood); f=k.mats['frame'].node_tree.nodes; b=[n for n in f if n.type=='BSDF_PRINCIPLED'][0]; b.inputs['Metallic'].default_value=1; b.inputs['Roughness'].default_value=.24
        k.curved_blade(44,238,lambda t:-13-6*math.sin(t*math.pi*.9)+(33*((t-.5)/.5)**2.2 if t>.5 else 0),lambda t:12-3.6*math.sin(min(t*3.0,1)*math.pi)+18*math.sin(max(t-.14,0)/.86*math.pi)**1.1+8.4*t**4,2.8,'plate','edge',shoulder=.70); s.hold(False)
    def run(s,args):
        getattr(s,args.piece)(); item=s.k.join(args.piece); print("SET_TRIS",args.piece,s.k.tris(item))
        item.matrix_world=Matrix.Rotation(math.radians(66),4,"Y")@Matrix.Rotation(math.radians(-14),4,"Z"); floor=dict(sticker="#23242a",wave="#b3201b",cyber="#12151d",damascus="#33271f")[args.piece]
        s.k.shop(os.path.join(args.out,args.piece+".png"),[item],floor=floor,size=(1200,760),samples=args.samples,view=(.05,-1,-.20),span=.335,contrast=False,power=.64)


if __name__ == "__main__":
    argv=sys.argv[sys.argv.index("--")+1:] if "--" in sys.argv else []
    parser=argparse.ArgumentParser(prog="printed_knives.example.py"); parser.add_argument("--piece",required=True,choices=["sticker","wave","cyber","damascus"]); parser.add_argument("--prints",required=True); parser.add_argument("--out",required=True); parser.add_argument("--samples",type=int,default=20)
    arguments=parser.parse_args(argv); arguments.out=os.path.abspath(arguments.out); bpy.ops.wm.read_factory_settings(use_empty=True); PrintedKnives(os.path.abspath(arguments.prints)).run(arguments)
