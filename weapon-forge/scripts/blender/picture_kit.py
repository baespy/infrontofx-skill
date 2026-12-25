import bpy, math, sys, os, numpy as np
from mathutils import Vector, Matrix
from scipy.interpolate import make_interp_spline
HDR=os.path.join(bpy.utils.resource_path('LOCAL'),'datafiles','studiolights','world','')
FONT=os.path.join(os.path.dirname(os.path.abspath(__file__)),'..','..','..','poster-forge','engine','fonts','')
def lin(h):
    h=h.lstrip('#'); c=[int(h[i:i+2],16)/255 for i in (0,2,4)]
    return tuple(x/12.92 if x<=.04045 else ((x+.055)/1.055)**2.4 for x in c)+(1,)
def spl(pts,n=80,k=3):
    p=np.array(pts,float); d=np.r_[0,np.cumsum(np.linalg.norm(np.diff(p,axis=0),axis=1)**.5)]; d/=d[-1]
    return make_interp_spline(d,p,k=min(k,len(p)-1))(np.linspace(0,1,n))
def arc(c,r,a0,a1,n=48):
    t=np.radians(np.linspace(a0,a1,n)); return np.c_[c[0]+r*np.cos(t),c[1]+r*np.sin(t)]
def rounded(pts,rad,n=10):
    p=np.array(pts,float); out=[]; m=len(p); rad=rad if hasattr(rad,'__len__') else [rad]*m
    for i in range(m):
        a,b,c=p[i-1],p[i],p[(i+1)%m]; u=(a-b)/np.linalg.norm(a-b); v=(c-b)/np.linalg.norm(c-b)
        ang=math.acos(np.clip(u@v,-1,1)); r=rad[i]
        if r<=0: out.append(b); continue
        t=min(r/math.tan(ang/2),.49*min(np.linalg.norm(a-b),np.linalg.norm(c-b))); s,e=b+u*t,b+v*t
        for q in np.linspace(0,1,n): out.append((1-q)**2*s+2*q*(1-q)*b+q*q*e)
    return np.array(out)
def reset():
    bpy.ops.wm.read_factory_settings(use_empty=True)
class Mat:
    def __init__(s,name,col,metal=0,rough=.4,coat=0,trans=0,ior=1.45,sheen=0,sss=0,aniso=0,emit=0,coatr=.05):
        s.m=bpy.data.materials.new(name); s.m.use_nodes=True; s.N=s.m.node_tree.nodes; s.L=s.m.node_tree.links; b=s.b=s.N['Principled BSDF']
        for k,v in {'Base Color':lin(col),'Metallic':metal,'Roughness':rough,'Coat Weight':coat,'Coat Roughness':coatr,'Transmission Weight':trans,'IOR':ior,'Sheen Weight':sheen,'Subsurface Weight':sss,'Anisotropic':aniso}.items(): b.inputs[k].default_value=v
        if sss: b.inputs['Subsurface Radius'].default_value=(.5,.25,.2); b.inputs['Subsurface Scale'].default_value=.5
        if emit: b.inputs['Emission Color'].default_value=lin(col); b.inputs['Emission Strength'].default_value=emit
        s.bump=None
    def node(s,t,**kw):
        n=s.N.new(t)
        for k,v in kw.items():
            if hasattr(n,k) and not k[0].isupper(): setattr(n,k,v)
            else: n.inputs[k.replace('_',' ')].default_value=v
        return n
    def coord(s,scale=(1,1,1),rot=0):
        c=s.node('ShaderNodeTexCoord'); m=s.node('ShaderNodeMapping'); m.inputs['Scale'].default_value=scale; m.inputs['Rotation'].default_value=(0,0,rot); s.L.new(c.outputs['Object'],m.inputs[0]); return m.outputs[0]
    def noise(s,scale,vec=None,detail=4,rough=.5):
        n=s.node('ShaderNodeTexNoise',Scale=scale,Detail=detail,Roughness=rough); s.L.new(vec if vec else s.coord(),n.inputs['Vector']); return n.outputs['Fac']
    def remap(s,f,a,b,c,d):
        n=s.node('ShaderNodeMapRange'); [setattr(n.inputs[i+1],'default_value',v) for i,v in enumerate((a,b,c,d))]; s.L.new(f,n.inputs[0]); return n.outputs[0]
    def ramp(s,f,stops,interp='LINEAR'):
        r=s.node('ShaderNodeValToRGB'); e=r.color_ramp.elements; r.color_ramp.interpolation=interp
        while len(e)<len(stops): e.new(.5)
        for q,(p,c) in zip(e,stops): q.position=p; q.color=lin(c)
        s.L.new(f,r.inputs[0]); return r.outputs[0]
    def mix(s,f,a,b,mode='MIX'):
        m=s.node('ShaderNodeMix',data_type='RGBA',blend_type=mode)
        for sock,v in ((m.inputs[0],f),(m.inputs[6],a),(m.inputs[7],b)):
            if isinstance(v,str): sock.default_value=lin(v)
            elif isinstance(v,(int,float)): sock.default_value=v
            else: s.L.new(v,sock)
        return m.outputs[2]
    def set(s,k,v): s.L.new(v,s.b.inputs[k]); return s
    def bmp(s,h,dist=.02,strength=1):
        n=s.node('ShaderNodeBump',Strength=strength,Distance=dist); s.L.new(h,n.inputs['Height'])
        if s.bump: s.L.new(s.bump,n.inputs['Normal'])
        s.bump=n.outputs[0]; s.L.new(s.bump,s.b.inputs['Normal']); return s
    def brushed(s,rot=0,lo=.18,hi=.36,scale=60,stretch=.02):
        f=s.noise(scale,s.coord((stretch,1,1),rot),6,.6); s.set('Roughness',s.remap(f,.3,.7,lo,hi)); s.bmp(f,.004,.35); return s
def obj(name,me,mat,smooth=True,angle=32):
    o=bpy.data.objects.new(name,me); bpy.context.scene.collection.objects.link(o)
    if mat: me.materials.clear(); [me.materials.append(m.m) for m in (mat if isinstance(mat,(list,tuple)) else [mat])]
    if smooth:
        me.polygons.foreach_set('use_smooth',[True]*len(me.polygons))
        with bpy.context.temp_override(object=o,active_object=o,selected_editable_objects=[o],selected_objects=[o]): bpy.ops.object.shade_smooth_by_angle(angle=math.radians(angle))
    return o
def mesh(name,v,f,mat,smooth=True,angle=32,idx=None):
    me=bpy.data.meshes.new(name); me.from_pydata([tuple(map(float,x)) for x in v],[],[tuple(map(int,x)) for x in f]); me.update()
    o=obj(name,me,mat,smooth,angle)
    if idx is not None: me.polygons.foreach_set('material_index',idx)
    return o
def plate(name,outline,z,half,bevel,mat,holes=(),res=3):
    c=bpy.data.curves.new(name,'CURVE'); c.dimensions='2D'; c.fill_mode='BOTH'
    for loop in [outline,*holes]:
        s=c.splines.new('POLY'); s.points.add(len(loop)-1); s.use_cyclic_u=True
        for p,q in zip(s.points,loop): p.co=(q[0],q[1],0,1)
    c.bevel_depth=bevel; c.bevel_resolution=res; c.offset=-bevel; c.extrude=max(half-bevel,.0005)
    t=bpy.data.objects.new('t',c); bpy.context.scene.collection.objects.link(t); bpy.context.view_layer.update()
    me=bpy.data.meshes.new_from_object(t.evaluated_get(bpy.context.evaluated_depsgraph_get())); bpy.data.objects.remove(t)
    o=obj(name,me,mat,True,28); o.location.z=z; return o
def blade(name,spine,edge,half,grind,mats,n=260,swedge=None,lip=.012,hollow=0):
    S=spine if len(spine)>40 else spl(spine,n); E=edge if len(edge)>40 else spl(edge,n); n=len(S); V=[];F=[];M=[]
    nb=14; na=6; ns=5
    for side in (1,-1):
        for lo,hi,cnt,kind in (('s','w',ns,2),('w','g',na,0),('g','e',nb,1)):
            base=len(V)
            for i in range(n):
                t=i/(n-1); g=grind(t); w=swedge(t) if swedge else 0
                a,b={'s':(0,w),'w':(w,g),'g':(g,1)}[lo]
                for j in range(cnt+1):
                    q=j/cnt; u=a+(b-a)*q; P=S[i]*(1-u)+E[i]*u
                    if kind==2: h=lip*4+(half-lip*4)*q if w>1e-4 else half
                    elif kind==0: h=half
                    else: h=lip+(half-lip)*((1-q)**(1+hollow))
                    V.append((P[0],P[1],side*h))
            for i in range(n-1):
                for j in range(cnt):
                    p=base+i*(cnt+1)+j; f=[p,p+1,p+cnt+2,p+cnt+1]; F.append(f if side<0 else f[::-1]); M.append(kind)
    m2=len(V)//2; w=ns+1; base=len(V)
    for i in range(n-1): F.append([i*w,i*w+m2,(i+1)*w+m2,(i+1)*w]); M.append(2 if swedge else 0)
    o0=(ns+1)*n+(na+1)*n; w=nb+1
    for i in range(n-1): F.append([o0+i*w+nb,o0+(i+1)*w+nb,o0+(i+1)*w+nb+m2,o0+i*w+nb+m2]); M.append(1)
    for off,w in ((0,ns+1),((ns+1)*n,na+1),(o0,nb+1)):
        for j in range(w-1):
            F.append([off+j,off+j+m2,off+j+1+m2,off+j+1])
    M+= [0]*(len(F)-len(M))
    me=bpy.data.meshes.new(name); me.from_pydata(V,[],F); me.update(); o=obj(name,me,mats,True,40); me.polygons.foreach_set('material_index',[min(m,len(mats)-1) for m in M]); me.update(); return o
def tube(name,pts,r,mat,closed=False,res=8):
    c=bpy.data.curves.new(name,'CURVE'); c.dimensions='3D'; s=c.splines.new('POLY'); s.points.add(len(pts)-1); s.use_cyclic_u=closed
    for i,(p,q) in enumerate(zip(s.points,pts)): p.co=(*q,1); p.radius=r[i] if hasattr(r,'__len__') else 1
    c.bevel_depth=1 if hasattr(r,'__len__') else r; c.bevel_resolution=res; c.use_fill_caps=True
    t=bpy.data.objects.new('t',c); bpy.context.scene.collection.objects.link(t); bpy.context.view_layer.update()
    me=bpy.data.meshes.new_from_object(t.evaluated_get(bpy.context.evaluated_depsgraph_get())); bpy.data.objects.remove(t); return obj(name,me,mat)
def lathe(name,prof,mat,axis='z',at=(0,0,0),n=64,sy=1,sz=1):
    P=np.array(prof,float); a=np.linspace(0,2*math.pi,n,endpoint=False); V=[]
    for r,h in P:
        for t in a:
            x,y=r*math.cos(t),r*math.sin(t); V.append((x*sy+at[0],y*sz+at[1],h+at[2]) if axis=='z' else (h+at[0],x*sy+at[1],y*sz+at[2]))
    F=[(i*n+j,i*n+(j+1)%n,(i+1)*n+(j+1)%n,(i+1)*n+j) for i in range(len(P)-1) for j in range(n)]
    F=[f[::-1] for f in F] if axis!='z' else F
    return mesh(name,V,F,mat,True,30)
def bolt(x,y,z,r,mat,dark,star=6,h=.09):
    lathe('bolt',[(0,h*.55),(r*.5,h*.55),(r*.52,h),(r*.86,h),(r,h*.6),(r,-.2)][::-1],mat,at=(x,y,z))
    t=np.linspace(0,2*math.pi,61)[:-1]; q=r*.42*(1+.2*np.cos(star*t)); plate('torx',np.c_[x+q*np.cos(t),y+q*np.sin(t)],z+h*.62,.02,.004,dark)
def sdf_mesh(name,f,lo,hi,step,mat,smooth=True):
    from skimage.measure import marching_cubes
    ax=[np.arange(a,b+step,step) for a,b in zip(lo,hi)]; X,Y,Z=np.meshgrid(*ax,indexing='ij'); D=f(X,Y,Z)
    v,fa,_,_=marching_cubes(D,0,spacing=(step,)*3); return mesh(name,v+np.array(lo),fa[:,::-1],mat,smooth,180)
def scene(out,floor,size=(1200,760),samples=64,span=30,centre=(0,0),rot=-24,hdr='studio.exr',hstr=.55,key=1,tilt=(0,0),lift=2.2,rim='#ffffff',hrot=0,rough=.55,exposure=0,look='AgX - Medium High Contrast',card=(0,-60,70,1.5,.12),lens=85):
    sc=bpy.context.scene; root=bpy.data.objects.new('root',None); sc.collection.objects.link(root)
    for o in list(sc.objects):
        if o is not root and o.parent is None: o.location.x-=centre[0]; o.location.y-=centre[1]; o.parent=root
    root.rotation_euler=(math.radians(tilt[0]),math.radians(tilt[1]),0)
    piv=bpy.data.objects.new('piv',None); sc.collection.objects.link(piv); root.parent=piv; piv.rotation_euler.z=math.radians(-rot)
    fm=Mat('floor',floor,rough=rough); g=.0
    mesh('floor',[(-200,-200,-lift),(200,-200,-lift),(200,200,-lift),(-200,200,-lift)],[(0,1,2,3)],fm,False)
    w=bpy.data.worlds.new('w'); sc.world=w; w.use_nodes=True; N,L=w.node_tree.nodes,w.node_tree.links
    e=N.new('ShaderNodeTexEnvironment'); e.image=bpy.data.images.load(HDR+hdr); mp=N.new('ShaderNodeMapping'); tc=N.new('ShaderNodeTexCoord'); mp.inputs['Rotation'].default_value=(0,0,math.radians(hrot)); L.new(tc.outputs['Generated'],mp.inputs[0]); L.new(mp.outputs[0],e.inputs[0]); L.new(e.outputs[0],N['Background'].inputs[0]); N['Background'].inputs[1].default_value=hstr
    def lamp(p,a,power,col='#ffffff'):
        d=bpy.data.lights.new('l','AREA'); d.shape='RECTANGLE'; d.size,d.size_y=a; d.energy=power; d.color=lin(col)[:3]; o=bpy.data.objects.new('l',d); sc.collection.objects.link(o); o.location=p; o.rotation_euler=(-Vector(p)).to_track_quat('-Z','Y').to_euler()
    cm=bpy.data.materials.new('card'); cm.use_nodes=True; n,l=cm.node_tree.nodes,cm.node_tree.links; n.clear(); o=n.new('ShaderNodeOutputMaterial'); em=n.new('ShaderNodeEmission'); tx=n.new('ShaderNodeTexCoord'); sp=n.new('ShaderNodeSeparateXYZ'); mr=n.new('ShaderNodeMapRange'); mr.interpolation_type='SMOOTHSTEP'; l.new(tx.outputs['Object'],sp.inputs[0]); l.new(sp.outputs[card[0]],mr.inputs[0])
    for i,v in enumerate(card[1:5]): mr.inputs[i+1].default_value=v
    l.new(mr.outputs[0],em.inputs[1]); l.new(em.outputs[0],o.inputs[0]); Z=130
    me=bpy.data.meshes.new('card'); me.from_pydata([(-130,-130,Z),(130,-130,Z),(130,130,Z),(-130,130,Z)],[],[(0,1,2,3)]); co_=bpy.data.objects.new('card',me); me.materials.append(cm); sc.collection.objects.link(co_); co_.visible_camera=False; co_.visible_diffuse=False; co_.visible_shadow=False
    lamp((-22,24,30),(26,10),15000*key); lamp((30,16,14),(4,34),6000*key,rim); lamp((4,-30,20),(34,3),3500*key)
    cam=bpy.data.cameras.new('c'); co=bpy.data.objects.new('c',cam); sc.collection.objects.link(co); sc.camera=co; cam.lens=lens; cam.sensor_width=36
    dist=span/36*lens; co.location=(0,-dist*.24,dist*.97); co.rotation_euler=(-Vector(co.location)).to_track_quat('-Z','Y').to_euler()
    cam.dof.use_dof=True; cam.dof.focus_distance=dist; cam.dof.aperture_fstop=5.6*.1*1.2
    sc.render.engine='CYCLES'; sc.cycles.device='CPU'; sc.cycles.samples=samples; sc.cycles.use_denoising=True; sc.cycles.denoiser='OPENIMAGEDENOISE'; sc.cycles.max_bounces=12; sc.cycles.transmission_bounces=12; sc.cycles.caustics_refractive=True; sc.cycles.sample_clamp_indirect=6
    sc.render.resolution_x,sc.render.resolution_y=size; sc.view_settings.view_transform='AgX'; sc.view_settings.look=look; sc.view_settings.exposure=exposure
    sc.render.threads_mode='FIXED'; sc.render.threads=int(os.environ.get('T','4')); sc.render.filepath=out; bpy.ops.render.render(write_still=True)
