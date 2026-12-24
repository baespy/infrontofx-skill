import os,sys
sys.path.insert(0,os.path.join(os.path.dirname(os.path.abspath(__file__)),'..','..','scripts','blender'))
from picture_kit import *
reset()
steel=Mat('steel','#b9bdc2',1,.25,aniso=.4).brushed(math.radians(70),.2,.36)
coat=Mat('coat','#17181b',.55,.4); coat.bmp(coat.noise(90),.004,.5)
frame=Mat('frame','#141518',.8,.38); frame.bmp(frame.noise(120),.003,.4)
lime=Mat('lime','#a6f000',0,.35,coat=.3)
g10=Mat('g10','#202225',0,.62); f=g10.noise(5,g10.coord((1,14,1),math.radians(8)),8,.65); g10.set('Base Color',g10.mix(g10.remap(f,.4,.62,0,1),'#17181b','#33363b')); g10.bmp(f,.012,.5)
bolt_m=Mat('bolt','#c9ccd0',1,.22); dark=Mat('dark','#050505',0,.6)
sp=spl([(1.2,2.0),(4.4,2.75),(8.2,2.1),(11.6,-.6),(13.4,-4.4),(13.5,-8.2)],260); ed=spl([(1.2,-1.35),(3.6,-1.15),(6.6,-1.3),(9.4,-2.7),(11.8,-5.2),(13.5,-8.2)],260)
def g(t): return .50+.10*max(0,(t-.6))/.4 if t>.09 else .5+.5*max(0,(.09-t)/.09)**.5
b=blade('blade',sp,ed,.21,g,[coat,steel,steel],swedge=lambda t:.0+.17*min(1,max(0,(t-.30)/.10)),hollow=.12)
up=spl([(-8.4,1.95),(-6.6,1.35),(-4,1.75),(-1.4,1.55),(1.0,2.35),(3.2,2.7)],60); lo=spl([(2.9,-1.75),(1.9,-2.15),(.9,-1.35),(-.8,-1.05),(-2.4,-1.5),(-4.0,-1.05),(-5.6,-1.5),(-7.2,-1.05),(-8.4,-1.7)],80)
ring=arc((-10.1,.12),2.45,-47,47-360,90)[::1]
front=np.array([(2.35,.6)])
out=np.vstack([up,front,lo,ring])
plate('tang',out,0,.34,.07,frame,[arc((-10.1,.12),1.38,0,357,72)[::-1]])
def off(z,s): return s
su=spl([(-7.9,.95),(-6.4,.85),(-4,1.25),(-1.4,1.05),(.2,1.55)],50); sl=spl([(.55,-.75),(-.8,-.58),(-2.4,-1.02),(-4.0,-.58),(-5.6,-1.02),(-7.0,-.6),(-7.9,-.75)],70)
sc_=np.vstack([su,[(.75,1.2),(1.15,.2)],sl])
from scipy.ndimage import uniform_filter1d
def expand(p,d):
    q=np.roll(p,-1,0)-np.roll(p,1,0); nrm=np.c_[q[:,1],-q[:,0]]; nrm/=np.linalg.norm(nrm,axis=1)[:,None]; a=.5*np.sum(p[:,0]*np.roll(p[:,1],-1)-np.roll(p[:,0],-1)*p[:,1]); return p+nrm*(d if a>0 else -d)
def resample(p,n=260):
    p=np.vstack([p,p[:1]]); d=np.r_[0,np.cumsum(np.linalg.norm(np.diff(p,axis=0),axis=1))]; t=np.linspace(0,d[-1],n,endpoint=False); return np.c_[np.interp(t,d,p[:,0]),np.interp(t,d,p[:,1])]
base=resample(sc_); base=uniform_filter1d(base,7,axis=0,mode='wrap')
for s in (1,-1):
    plate('liner',expand(base,.11),s*.42,.10,.03,lime); 
    o=plate('scale',base,s*.72,.24,.17,g10,res=6)
    cut=[]
    for i in range(5):
        x=-5.0+i*.78; c=plate('cut',rounded([(x-.13+.5,2.4),(x+.13+.5,2.4),(x+.13-.5,-2.4),(x-.13-.5,-2.4)],.05),s*1.0,.17,.05,g10); cut.append(c)
    for c in cut:
        m=o.modifiers.new('b','BOOLEAN'); m.object=c; m.solver='EXACT'; c.hide_render=True; c.hide_viewport=True; c.display_type='WIRE'
    for x,y in ((-6.7,.1),(-.35,.35)): bolt(x,y,s*.93,.34,bolt_m,dark) if s>0 else None
cutters=[]
for x,y,r in ((3.75,1.55,.36),(5.15,1.72,.30),(6.4,1.66,.24)):
    q=plate('c',arc((x,y),r,0,350,48),0,.8,.01,frame); q.hide_render=True; cutters.append(q); lathe('eye',[(r+.0,-.225),(r+.10,-.235),(r+.10,.235),(r+.0,.235),(r-.05,.2),(r-.05,-.2),(r,-.225)],lime,at=(x,y,0))
for i in range(6):
    x=1.35+i*.42; k=int(np.argmin(abs(sp[:,0]-x))); q=plate('c',rounded([(sp[k,0]-.09,sp[k,1]-.16),(sp[k,0]+.09,sp[k,1]-.14),(sp[k,0]+.09,sp[k,1]+.4),(sp[k,0]-.09,sp[k,1]+.4)],.05),0,.8,.01,frame); q.hide_render=True
    if x>2.75: cutters.append(q)
for q in cutters:
    m=b.modifiers.new('b','BOOLEAN'); m.object=q; m.solver='EXACT'
c=bpy.data.curves.new('tx','FONT'); c.body=' '; c.font=bpy.data.fonts.load(FONT+'BebasNeue-Regular.ttf'); c.size=1.05; c.space_character=1.08; c.extrude=.004; t=bpy.data.objects.new('tx',c); bpy.context.scene.collection.objects.link(t); t.location=(6.55,.78,-3); t.rotation_euler.z=math.radians(-17); c.materials.append(Mat('w','#e9ebe6',0,.5).m)
A=sys.argv[sys.argv.index('--')+1:]; S,Wd=int(A[1]),int(A[2])
scene(A[0],'#d2cfc6',(Wd,int(Wd*.633)),S,29.5,(1.0,-1.6),rot=-14,hrot=40,hstr=.6,card=(1,-50,60,.25,1.5))
