import os,sys
sys.path.insert(0,os.path.join(os.path.dirname(os.path.abspath(__file__)),'..','..','scripts','blender'))
from picture_kit import *
reset()
from scipy.ndimage import gaussian_filter
def smin(a,b,k): h=np.clip(.5+.5*(b-a)/k,0,1); return b*(1-h)+a*h-k*h*(1-h)
def smax(a,b,k): return -smin(-a,-b,k)
def rbox(X,Y,Z,c,h,r,rz):
    qx=np.abs(X-c[0])-h[0]+r; qy=np.abs(Y-c[1])-h[1]+r; d2=np.hypot(np.maximum(qx,0),np.maximum(qy,0))+np.minimum(np.maximum(qx,qy),0)-r
    w=np.stack([d2+rz,np.abs(Z)-h[2]+rz]); return np.minimum(w.max(0),0)+np.linalg.norm(np.maximum(w,0),axis=0)-rz
L=15.0; HW=3.05; HZ=1.25
def bar(X,Y,Z):
    a=rbox(X,Y,Z,(L/2,0),(L/2,HW,HZ),1.2,.8); b=rbox(X,Y,Z,(L-HW-.2,0),(HW+.2,HW,HZ),HW-.05,.8); b2=rbox(X,Y,Z,(L/2-1.4,0),(L/2-1.4,HW,HZ),1.2,.8); a=np.minimum(b2,b)
    for y in (-1.05,1.05):
        g=np.hypot(np.maximum(np.abs(X-(L*.5-.2))-4.6,0),np.hypot((Y-y),(np.abs(Z)-HZ-.12)))-.46; a=smax(a,-g,.3)
    return a
bites=[(11.7,3.95,0,1.7),(13.35,3.0,0,1.7),(14.75,1.6,0,1.65)]
def bite(X,Y,Z):
    d=1e9
    for x,y,z,r in bites: d=np.minimum(d,(np.hypot(X-x,Y-y)-r+.18-.62*Z)*.85)
    return d
rng=np.random.default_rng(4)
def drip(Y,Z,seed,base,amp):
    return base+amp*(np.sin(Y*1.9+seed)+.6*np.sin(Y*3.3+seed*2.1+Z*.9))*.5
def lower(X,Y,Z): return smax(bar(X,Y,Z),-bite(X,Y,Z),.12)
def choc(X,Y,Z):
    reg=(7.6+.12*np.sin(Y*2.3)-X)
    for y,l,r in ((-2.45,3.1,.52),(-1.2,1.3,.45),(.05,4.0,.56),(1.3,1.7,.46),(2.5,3.0,.5)): reg=smin(reg,np.hypot(np.maximum(7.6-l-X,0),(Y-y)+.35*(np.abs(Z)<0))-r,.55)
    return smax(smax(bar(X,Y,Z)-.2,reg,.2),-bite(X,Y,Z)+.03,.06)
def cream(X,Y,Z): return smax(bar(X,Y,Z)+.05,-bite(X,Y,Z)-.10,.1)
st=.07; lo,hi=(-2.9,-3.6,-1.7),(15.6,3.6,1.7)
pink=Mat('pink','#ff6f9c',0,.34,coat=.5,sss=.35); fr=pink.noise(3.5); pink.set('Base Color',pink.mix(pink.remap(fr,.35,.7,0,1),'#ff5f92','#ff9dbb')); pink.bmp(pink.noise(16),.03,.35)
cho=Mat('cho','#3a1a10',0,.2,coat=.8); cho.bmp(cho.noise(2.2),.05,.35)
cre=Mat('cre','#fff1d2',0,.5,sss=.3); cre.bmp(cre.noise(9),.08,.7)
def low(X,Y,Z):
    d=lower(X,Y,Z)
    for y,l,r in ((-2.0,1.15,.42),(.35,.75,.34),(2.1,1.35,.4)): 
        c=np.hypot(np.maximum(np.abs(X+l*.35)-l*.7,0),np.hypot(Y-y,(Z-.35)*.8))-r; d=smin(d,c,.45)
    return d
sdf_mesh('low',low,lo,hi,st,pink); sdf_mesh('cho',choc,lo,hi,st*.9,cho)
def filling(X,Y,Z): return smax(bar(X,Y,Z)+.22,-(bite(X,Y,Z)+.06),.05)
sdf_mesh('cre',filling,lo,hi,st*1.1,cre)
wood=Mat('wood','#dcae72',0,.55); w=wood.noise(3,wood.coord((.12,2.4,2.4)),6,.6); wood.set('Base Color',wood.mix(wood.remap(w,.38,.62,0,1),'#c48f52','#ecc890')); wood.bmp(w,.02,.4)
o=np.vstack([arc((-9.6,0),1.12,90,270,40),[(1,-1.12),(1,1.12)]]); 
o=np.vstack([arc((-10.2,0),1.2,90,270,50),spl([(-10.2,-1.2),(-6,-.98),(1,-1.05)],30)[1:],spl([(1,1.05),(-6,.98),(-10.2,1.2)],30)[:-1]])
plate('stick',o,0,.42,.22,wood,res=6)
ink=Mat('ink','#a5642e',0,.7)
c=bpy.data.curves.new('tx','FONT'); c.body='COLD CUT'; c.font=bpy.data.fonts.load(FONT+'TitanOne-Regular.ttf'); c.size=1.0; c.extrude=.003; c.align_x='CENTER'; c.align_y='CENTER'; t=bpy.data.objects.new('tx',c); bpy.context.scene.collection.objects.link(t); t.location=(-6.3,0,.421); c.materials.append(ink.m)
cols=['#ffd23d','#ffffff','#39c7ff','#ff5b8d','#67dd6d']; sm=[Mat('s'+c,c,0,.3,coat=.5) for c in cols]
pts=[]
for _ in range(4000):
    x,y=rng.uniform(6.2,14.6),rng.uniform(-2.7,2.7)
    if len(pts)>=54: break
    if any(math.hypot(x-a,y-b)<.72 for a,b in pts): continue
    zs=np.linspace(.6,1.7,120); X,Y,Z=(np.full(120,x),np.full(120,y),zs); d=choc(X,Y,Z); k=np.where(d<0)[0]
    if len(k)==0 or k[-1]>=118: continue
    z=zs[k[-1]]
    if choc(np.array([x-.35,x+.35,x,x]),np.array([y,y,y-.35,y+.35]),np.full(4,z-.2)).max()>0: continue
    pts.append((x,y)); a=rng.uniform(0,math.pi); u=np.array((math.cos(a),math.sin(a),0))*.27; tube('sp',[np.array((x,y,z+.03))+u*q for q in np.linspace(-1.35,1.35,13)],[.115*math.sqrt(max(1-(abs(q)/1.35)**6,.02)) for q in np.linspace(-1.35,1.35,13)],sm[len(pts)%5],res=5)
A=sys.argv[sys.argv.index('--')+1:]; S,Wd=int(A[1]),int(A[2])
scene(A[0],'#7fd0c4',(Wd,int(Wd*.633)),S,31,(1.9,0),rot=-24,hrot=20,hstr=.9,key=.8,rough=.6,card=(1,-60,60,.2,1.3),lift=2.4)
