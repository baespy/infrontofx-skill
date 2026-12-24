"""What does the new `lit` rule (reachable on foot from the game's ground) leave out that the old one (every surface under open sky) judged? By piece and by reason."""
import sys,collections,math,argparse,numpy as np; import os;sys.path.insert(0,os.path.join(os.path.dirname(os.path.abspath(__file__)),'..','..','map-forge','pipeline','scripts')); import map_game_check as m
a=argparse.Namespace(stream=sys.argv[1],scene=[sys.argv[2]],live=[sys.argv[3]],work=m.LOCAL+'maprender/gamecheck',json=None); rec=dict(up=[],lamps=None)
so,ro,jo=m.samples,m.reached,m.judge
def s(G,step,up):
    r=so(G,step,up)
    if up: rec['up'].append((G[0][3] if len(G[0])>3 else '' ,r,step))
    return r
def r(up,street,walls): rec.update(roof=up,street=street,walls=walls); rec['new']=ro(up,street,walls); return rec['new']
def j(G,L,*x,**k): rec['up']=[]; rec['L']=L; return jo(G,L,*x,**k)
m.samples,m.reached,m.judge=s,r,j
import io,contextlib
with contextlib.redirect_stdout(io.StringIO()) as o: m.check(a)
print([l for l in o.getvalue().splitlines() if l.startswith('lit')][0][:150])
roof=rec['roof']; old=ro(roof,{k:{max(v)} for k,v in roof.items()},rec['walls']); new=rec['new']; R=m.RES
def see(open_,p): return any(abs(z-p[2])<.12 for x in(0,1) for y in(0,1) for z in open_.get((math.floor(p[0]/R)+x,math.floor(p[1]/R)+y),())) and not any(.02<z-p[2]<1.2 for z in roof.get((round(p[0]/R),round(p[1]/R)),()))
def why(p):
    n=[z-p[2] for x in range(-5,6) for y in range(-5,6) for z in new.get((round(p[0]/R)+x,round(p[1]/R)+y),())]
    if not n: return 'nothing reachable within 1.2 m'
    d=min(n,key=abs)
    return '!! same level as ground one can reach' if abs(d)<=.6 else 'over 0.6 m above what one can reach' if d<0 else 'below what one can reach'
T=collections.defaultdict(list)
for n,(P,N,A),st in rec['up']:
    if not len(P): continue
    E=m.light_at(P,N,rec['L'])[0]
    for p,e in zip(P,E):
        o_,n_=see(old,p),see(new,p)
        if n_: T[n,'(new rule judges it)'].append((*p,e,st*st))
        if o_ and not n_: T[n,why(p)].append((*p,e,st*st))
        if n_ and not o_: T[n,'(new rule judges it, old did not)'].append((*p,e,st*st))
for (n,w),v in sorted(T.items(),key=lambda t:('!!' not in t[0][1],t[0])):
    v=np.array(v); print('%-28s %-40s %7.1f m2  dark %3.0f %%  z %.1f..%.1f  mid %.1f %.1f'%(n,w,v[:,4].sum(),100*(v[:,3]<.5).mean(),v[:,2].min(),v[:,2].max(),*np.median(v[:,:2],0)))
import pickle; pickle.dump(dict(T),open(sys.argv[4],'wb'))
