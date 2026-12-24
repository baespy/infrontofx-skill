import os,sys
sys.path.insert(0,os.path.join(os.path.dirname(os.path.abspath(__file__)),'..','..','scripts','blender'))
from picture_kit import *
reset()
steel=Mat('steel','#d3d7dd',1,.12); steel.brushed(math.radians(90),.08,.2,50)
sat=Mat('sat','#b7bcc4',1,.28).brushed(0,.2,.32,50)
liner=Mat('liner','#e8ebf0',1,.2); 
acr=Mat('acr','#2f8dff',0,.03,trans=1,ior=1.45,coat=.5); acr.b.inputs['Base Color'].default_value=(.16,.62,1,1)
gold=Mat('gold','#dfe3e8',1,.18); dark=Mat('dark','#06070a',0,.6)
sp=spl([(1.0,1.25),(6,1.35),(10.2,1.5),(12.6,1.05),(15.6,-.35)],240); ed=spl([(1.0,-1.15),(4,-1.3),(9,-1.55),(13.2,-1.2),(15.6,-.35)],240)
b=blade('bl',sp,ed,.2,lambda t:.46 if t>.05 else .46+.54*(.05-t)/.05,[sat,steel,steel],swedge=lambda t:.22*min(1,max(0,(t-.42)/.10)),lip=.01)
cut=plate('slot',rounded([(2.7,.98),(9.0,1.05),(9.0,.42),(2.7,.35)],.3),0,.6,.05,dark)
m=b.modifiers.new('b','BOOLEAN'); m.object=cut; m.solver='EXACT'; cut.hide_render=True
tang=np.vstack([spl([(1.3,1.25),(.5,1.25),(-.3,1.55),(-1.35,1.45),(-1.75,.8),(-1.55,.18)],50),spl([(-1.55,-.18),(-1.75,-.8),(-1.35,-1.45),(-.3,-1.55),(.5,-1.2),(1.3,-1.15)],50)])
plate('tang',tang,0,.165,.03,sat)
PV=((-.85,.86),(-.85,-.86))
def handle(side,ang):
    a=math.radians(ang); R=Matrix.Rotation(a,4,'Z'); px,py=PV[0 if side>0 else 1]; before=set(bpy.data.objects)
    top=spl([(-.95,.0),(-.7,.78),(.6,.80),(3.5,.76),(7,.74),(10.5,.76),(13.4,.88),(14.5,.62)],90); bot=spl([(14.62,-.3),(14.1,-.76),(10.5,-.72),(7,-.72),(3.5,-.75),(.6,-.8),(-.6,-.76),(-.95,-.0)],90)
    o=np.vstack([top,bot[:-1]]); hs=[arc((x,0),r,0,350,40)[::-1] for x,r in ((2.4,.36),(4.0,.36),(5.6,.36),(7.2,.36),(8.8,.36),(10.4,.36),(12.0,.36))]
    for s in (1,-1):
        plate('ln',o*np.array((1,.93))+np.array((.02,0)),s*.30,.045,.012,liner,hs)
        plate('ac',o,s*.56,.20,.12,acr,hs,res=5)
    for x,y in ((1.2,0),(13.25,.05)):
        lathe('post',[(0,-.7),(.2,-.7),(.2,.7),(0,.7)][::-1],liner,at=(x,y,0),n=32); bolt(x,y,.74,.32,gold,dark,h=.11)
    lathe('piv',[(0,-.7),(.27,-.7),(.27,.7),(0,.7)][::-1],liner,at=(0,0,0),n=32); bolt(0,0,.76,.52,gold,dark,h=.14)
    if side<0:
        plate('latch',rounded([(14.0,.22),(16.3,.30),(16.5,.05),(16.3,-.28),(14.0,-.22)],.15),0,.15,.05,liner)
    M=Matrix.Translation((px,py,0))@R
    for q in set(bpy.data.objects)-before: q.matrix_world=M@Matrix.Translation(q.location)
handle(1,180-20); handle(-1,180+20)
A=sys.argv[sys.argv.index('--')+1:]; S,Wd=int(A[1]),int(A[2])
scene(A[0],'#e99a5c',(Wd,int(Wd*.633)),S,41,(-.6,0),rot=-20,hrot=100,hstr=.8,key=.75,rough=.5,card=(0,-45,55,.12,1.45),lift=2.6)
