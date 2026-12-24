"""Second opinion on leftout.py from the COLLISION files: can a body (radius 0.3, 1.8 m tall, step 0.45) walk from reachable ground to each surface `lit` left out?  leftwalk.py <stream> <leftout.pkl>  Starts only on ground the rule judges."""
import sys,glob,os,pickle,math,collections,numpy as np; import os;sys.path.insert(0,os.path.join(os.path.dirname(os.path.abspath(__file__)),'..','..','map-forge','pipeline','scripts')); import mapkit as K
S,pk=sys.argv[1:3]; T=pickle.load(open(pk,'rb')); fs=[f.replace('\\','/') for f in (S+'/'+n for n in os.listdir(S)) if f.endswith('.ybn') and 'interior' not in f and '/hi@' not in f and '/ma@' not in f]
K.dump(fs,pk+'.col.csv'); Q=np.array([[float(v) for v in r[2:11]] for r in K.read_rows([pk+'.col.csv'])['T'] if 'MAP_DYNAMIC' in r[1]]).reshape(-1,3,3); C=.1; print('collision triangles',len(Q),[os.path.basename(f) for f in fs])
pts=np.array([p for v in T.values() for p in v]); lo,hi=pts[:,:2].min(0)-6,pts[:,:2].max(0)+6
Q=Q[((Q[:,:,:2].max(1)>lo)&(Q[:,:,:2].min(1)<hi)).all(1)]; n=np.cross(Q[:,1]-Q[:,0],Q[:,2]-Q[:,0]); L=np.linalg.norm(n,axis=1); fl=collections.defaultdict(set); solid=collections.defaultdict(set); rng=np.random.default_rng(1)
for t,nn,l in zip(Q,n,L):
    k=min(int(l/2/.0025)+3,3000000); u,v=rng.random(k),rng.random(k); f=u+v>1; u[f],v[f]=1-u[f],1-v[f]; P=t[0]+u[:,None]*(t[1]-t[0])+v[:,None]*(t[2]-t[0]); P=P[((P[:,:2]>lo)&(P[:,:2]<hi)).all(1)]
    if not len(P): continue
    c=np.unique(np.column_stack([np.floor(P[:,:2]/C),np.round(P[:,2]/.05)]).astype(int),axis=0)
    up=abs(nn[2])>.7*l
    for x,y,z in c.tolist():
        solid[x,y].add(z)
        if up: fl[x,y].add(z)
r=3; disc=[(a,b) for a in range(-r,r+1) for b in range(-r,r+1) if a*a+b*b<=r*r]; memo={}
def free(x,y,z):
    k=(x,y,z)
    if k not in memo: memo[k]=not any(z+10<w<z+35 for a,b in disc for w in solid.get((x+a,y+b),()))
    return memo[k]
start=np.array([p for (n_,w),v in T.items() if w=='(new rule judges it)' for p in v]); seen={(x,y,z) for p in start for x,y in [(math.floor(p[0]/C),math.floor(p[1]/C))] for z in fl.get((x,y),()) if abs(z*.05-p[2])<.15 and free(x,y,z)}; print('start cells (ground the rule judges)',len(seen)); todo=list(seen)   # seeds: the lowest level everywhere
while todo:
    x,y,z=todo.pop()
    for q in((x+1,y),(x-1,y),(x,y+1),(x,y-1)):
        for w in fl.get(q,()):
            if abs(w-z)<=9 and (*q,w) not in seen and free(*q,w): seen.add((*q,w)); todo.append((*q,w))
col=collections.defaultdict(list)
for x,y,z in seen: col[x,y].append(z*.05)
print('walked cells',len(seen),'highest %.1f'%max(z*.05 for _,_,z in seen))
for (n_,w),v in sorted(T.items()):
    if w.startswith('(new rule judges it, '): continue
    v=np.array(v); g=np.array([any(abs(z-p[2])<.3 for a in range(-1,2) for b in range(-1,2) for z in col.get((math.floor(p[0]/C)+a,math.floor(p[1]/C)+b),())) for p in v]); d=g&(v[:,3]<.5); print('%-24s %-38s area %7.1f m2 | a body can walk there %6.1f m2, of it dark %5.1f m2 %s'%(n_,w,v[:,4].sum(),v[g,4].sum(),v[d,4].sum(),[tuple(q.round(1)) for q in v[g][:3,:3]]))
