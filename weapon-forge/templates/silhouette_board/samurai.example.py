import os,sys
sys.path.insert(0,os.path.join(os.path.dirname(os.path.abspath(__file__)),'..','..','scripts','blender'))
from picture_kit import *
reset()
gold=Mat('gold','#d9a441',1,.24); f=gold.noise(9); gold.set('Roughness',gold.remap(f,.3,.7,.16,.34))
lac=Mat('lac','#0b0a0c',0,.22,coat=1); iron=Mat('iron','#1a1a1d',.9,.36); iron.bmp(iron.noise(30),.02,.35)
red=Mat('red','#a3101c',0,.62,sheen=.35); wv=red.node('ShaderNodeTexWave',Scale=9,Distortion=0); uv=red.node('ShaderNodeUVMap'); red.L.new(uv.outputs[0],wv.inputs[0]); red.bmp(wv.outputs['Fac'],.022,.8)
ray=Mat('ray','#efe7d6',0,.45); vo=ray.node('ShaderNodeTexVoronoi',Scale=5.2); ray.L.new(ray.coord(),vo.inputs['Vector']); ray.bmp(ray.remap(vo.outputs['Distance'],0,.6,1,0),.05,.8); ray.set('Base Color',ray.mix(ray.remap(vo.outputs['Distance'],.3,.75,0,1),'#f6f0e2','#8d8069'))
flat=Mat('flat','#8f959d',1,.2).brushed(0,.13,.24,40)
ha=Mat('ha','#d3d7dc',1,.3)
L0,L1=1.0,25.5
sp=spl([(L0,1.62),(9,1.45),(18,1.62),(L1-2.6,2.2),(L1,2.62)],260); ed=spl([(L0,-1.62),(9,-1.75),(17,-1.55),(L1-3.4,-.55),(L1-1.0,1.05),(L1,2.62)],260)
uvy=ha.coord()
def hamon(m):
    s=m.node('ShaderNodeSeparateXYZ'); m.L.new(m.coord(),s.inputs[0]); x=s.outputs[0]; a=m.node('ShaderNodeAttribute',attribute_name='u'); w=m.node('ShaderNodeTexNoise',Scale=1.15,Detail=1.6,Roughness=.45,noise_dimensions='1D'); m.L.new(x,w.inputs['W']); add=m.node('ShaderNodeMath',operation='ADD'); m.L.new(a.outputs['Fac'],add.inputs[0]); m.L.new(m.remap(w.outputs[0],.3,.7,-.16,.16),add.inputs[1]); return add.outputs[0]
h=hamon(ha); ha.set('Base Color',ha.ramp(h,[(.55,'#4d535c'),(.625,'#8b919a'),(.645,'#ffffff'),(.70,'#e6e9ec'),(1,'#d7dade')])); ha.set('Roughness',ha.remap(h,.60,.66,.14,.42))
b=blade('blade',sp,ed,.27,lambda t:.36,[flat,ha,flat],hollow=.0,lip=.01)
at=b.data.attributes.new('u','FLOAT','POINT'); co=np.array([v.co[:2] for v in b.data.vertices]); from scipy.spatial import cKDTree
i1=cKDTree(sp).query(co)[0]; i2=cKDTree(ed).query(co)[0]; at.data.foreach_set('value',i1/(i1+i2+1e-6))
def ov(a,b): 
    return dict(sy=a,sz=b)
lathe('habaki',[(0,-.2),(1,-.2),(1,-.1),(1,1.75),(.96,1.85),(0,1.85)][::-1],gold,'x',at=(L0-.6,0,0),sy=1.72,sz=.42)
for x in (.55,.95): lathe('hl',[(.0,-.06),(1.02,-.06),(1.05,0),(1.02,.06),(0,.06)][::-1],gold,'x',at=(x,0,0),sy=1.74,sz=.45)
R=3.55; t=np.linspace(0,2*math.pi,181)[:-1]; q=R*(1+.055*np.cos(4*t)); out=np.c_[q*np.cos(t),q*np.sin(t)]
holes=[]
for k in range(4):
    a0=45+90*k; o1=arc((0,0),2.95,a0-29,a0+29,24); o2=arc((0,0),2.15,a0+24,a0-24,24); holes.append(np.vstack([o1,o2])[::-1])
gd=plate('tsuba',out,0,.26,.09,iron,holes); rim=tube('rim',[(*p,0) for p in out*1.0],.17,gold,True)
for o in (gd,rim): o.rotation_euler=(0,math.radians(90),0); o.location=(-.05,0,0)
for x in (.25,-.36): lathe('seppa',[(0,-.05),(1,-.05),(1,.05),(0,.05)][::-1],gold,'x',at=(x,0,0),sy=1.95,sz=1.25)
H0,H1=-1.7,-12.6
W=lambda x:1.62-.16*math.sin(math.pi*(x-H1)/(H0-H1)); T=1.02
prof=[(W(x),x) for x in np.linspace(H1,H0,60)]
P=[];n=96
for r,x in prof:
    for a in np.linspace(0,2*math.pi,n,endpoint=False): P.append((x,r*np.sign(math.cos(a))*abs(math.cos(a))**.8,T*r/1.62*np.sign(math.sin(a))*abs(math.sin(a))**.8))
mesh('ray',P,[(i*n+j,(i+1)*n+j,(i+1)*n+(j+1)%n,i*n+(j+1)%n) for i in range(59) for j in range(n)],ray)
def surf(x,a,d): 
    r=W(x); return np.array((x,(r+d)*np.sign(math.cos(a))*abs(math.cos(a))**.8,(T*r/1.62+d)*np.sign(math.sin(a))*abs(math.sin(a))**.8))
d=1.94; pitch=2*d; X0=H0-d*.55
for sgn in (1,-1):
  for st in (0,1):
    turns=(H0-H1)/pitch; N=int(turns*150); V=[];F=[];U=[]; k=9; wd=d*.245
    for i in range(N+1):
        x=H1+(H0-H1)*i/N; a=math.pi/2+sgn*2*math.pi*(x-X0-st*d)/pitch
        cr=round((x-X0)/(d/2)); over=sgn*(1 if (cr//2+cr%2+st)%2==0 else -1); near=math.exp(-((x-X0-cr*d/2)/(d*.2))**2); lift=.17+.09*over*near
        for e in range(k):
            s=(e/(k-1)-.5)*2; xx=min(max(x+s*wd,H1+.02),H0-.02); V.append(surf(xx,a,lift*(1-.5*abs(s)**4) if abs(s)<1 else .0)); U.append((i*.2,s))
    F=[(i*k+e,i*k+e+1,(i+1)*k+e+1,(i+1)*k+e) for i in range(N) for e in range(k-1)]
    if sgn<0: F=[f[::-1] for f in F]
    o=mesh('wrap',V,F,red,True,80); ul=o.data.uv_layers.new(name='UVMap')
    for lp in o.data.loops: ul.data[lp.index].uv=U[lp.vertex_index]
lathe('fuchi',[(0,-.75),(.96,-.75),(1.0,-.66),(1.0,.52),(.97,.6),(0,.6)][::-1],lac,'x',at=(-1.1,0,0),sy=1.86,sz=1.26)
for x in (-1.78,-.56): lathe('fr',[(0,-.09),(1,-.09),(1.04,0),(1,.09),(0,.09)][::-1],gold,'x',at=(x,0,0),sy=1.88,sz=1.28)
lathe('kash',[(0,-1.25),(.55,-1.2),(.86,-.98),(.98,-.6),(1,0),(1,.25),(.98,.3),(0,.3)][::-1],lac,'x',at=(H1,0,0),sy=1.82,sz=1.24)
lathe('kr',[(0,-.09),(1,-.09),(1.04,0),(1,.09),(0,.09)][::-1],gold,'x',at=(H1+.3,0,0),sy=1.84,sz=1.26)
for s in (1,): 
    tor=[(H1-.35+.42*math.cos(a),.0+.42*math.sin(a),1.17) for a in np.linspace(0,2*math.pi,40)[:-1]]; tube('gromet',tor,.09,gold,True)
A=sys.argv[sys.argv.index('--')+1:]; S,Wd=int(A[1]),int(A[2])
scene(A[0],'#7a1016',(Wd,int(Wd*.633)),S,41,(6.3,0),rot=-20,tilt=(10,-22),hrot=60,hstr=.55,lift=8,rough=.5,card=(1,-50,50,1.35,.3),lens=135)
