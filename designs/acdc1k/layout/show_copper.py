"""show_copper.py: picture of the four copper layers of /tmp/mb/cu.kicad_pcb (run in designs/acdc1k)."""
import sys,re; sys.path.insert(0,"../../tools/copper")
from dc_score import load_copper
import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt, json, colorsys, hashlib
Z,S,V=load_copper("/tmp/mb/cu.kicad_pcb"); sys.path.insert(0,"layout"); import floor as F
db=F.DB("/tmp/mb/dump.json"); P=json.load(open("layout/placement.json"))
col={}
def C(n):
    h=int(hashlib.md5(n.encode()).hexdigest(),16); return colorsys.hls_to_rgb((h%97)/97,.5+.15*((h>>9)%3-1),.7)
fig,ax=plt.subplots(2,2,figsize=(30,19.5))
for a,l in zip(ax.flat,("F.Cu","In1.Cu","In2.Cu","B.Cu")):
    a.add_patch(plt.Rectangle((0,0),F.W,F.H,fc="#fcfcfa",ec="k"))
    for z in Z:
        if z["layer"].split()[0]==l:
            q=[(x-100,y-100) for x,y in z["pts"]]; a.add_patch(plt.Polygon(q,fc=C(z["net"]),ec="k",lw=.3,alpha=.8)); A=sum(q[i][0]*q[i-1][1]-q[i-1][0]*q[i][1] for i in range(len(q)))/2
            if abs(A)>60:
                from matplotlib.path import Path
                import numpy as np
                X=np.array(q); m=(X.min(0)+X.max(0))/2; best=None
                g=np.stack(np.meshgrid(np.linspace(*[X[:,0].min(),X[:,0].max()],30),np.linspace(X[:,1].min(),X[:,1].max(),30)),-1).reshape(-1,2); ins=g[Path(X).contains_points(g)]
                if len(ins): d=np.min(np.hypot(ins[:,None,0]-X[None,:,0],ins[:,None,1]-X[None,:,1]),1); m=ins[d.argmax()]
                a.text(m[0],m[1],z["net"],ha="center",va="center",fontsize=11,weight="bold")
    for s in S:
        if s["layer"]==l: a.plot([s["a"][0]-100,s["b"][0]-100],[s["a"][1]-100,s["b"][1]-100],color=C(s["net"]),lw=2.5)
    for v in V: a.add_patch(plt.Circle((v["x"]-100,v["y"]-100),.4,fc="k"))
    for r in P:
        for n,net,x,y,w,h in db.pads(r,*P[r]):
            if l=="F.Cu" or (w>1.6 and h>1.6): a.add_patch(plt.Rectangle((x-w/2,y-h/2),w,h,fc=C(net),ec="k",lw=.5))
    a.set_xlim(-2,F.W+2); a.set_ylim(F.H+2,-2); a.set_aspect("equal"); a.set_title({"F.Cu":"Top, 2 oz","In1.Cu":"Inner 1, ground planes","In2.Cu":"Inner 2, buses","B.Cu":"Bottom, 2 oz (seen from the top)"}[l],fontsize=16)
plt.tight_layout(); plt.savefig("/tmp/cu.png",dpi=90)
