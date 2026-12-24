import sys,numpy as np
JX,JY=0.071,0.333
ox,oy,oz=map(float,sys.argv[3:6]);step=float(sys.argv[6])
src=open(__import__('os').path.join(__import__('os').path.dirname(__import__('os').path.abspath(__file__)),'ez-mapcol-proof.py')).read().split("x0, x1 = V[:, 0]")[0]
ns=[]
for f in sys.argv[1:3]:
    g={'__name__':'m'}
    sys.argv=['x',f,str(ox),str(oy),str(oz),'1']
    exec(src,g); ns.append(g)
so,sn=ns[0]['stack'],ns[1]['stack']
V=ns[0]['V']
x0,x1,y0,y1=V[:,0].min(),V[:,0].max(),V[:,1].min(),V[:,1].max()
n=bad_top=lost=0;ex=[]
for x in np.arange(np.floor(x0),x1,step):
    for y in np.arange(np.floor(y0),y1,step):
        a=so(x+JX,y+JY);b=sn(x+JX,y+JY)
        n+=1
        if (not a)!=(not b) or (a and abs(a[0][0]-b[0][0])>0.011 or (a and a[0][1]!=b[0][1])):
            bad_top+=1; ex.append((x,y,a[:2],b[:2]))
        ups=[h[0] for h in b if h[1]]
        for h in a:
            if h[1] and not any(-0.011<=zn-h[0]<=1.011 for zn in ups):
                lost+=1; ex.append(('lost',x,y,round(h[0],3)));break
print('rays',n,'top-hit changed',bad_top,'rays with an old up face left without a surviving up face within 1 m above',lost,ex[:30])
