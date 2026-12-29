"""picture.py <out.png>: the turns on each layer and a cut through the core."""
import sys; sys.path.insert(0, __import__("os").path.dirname(__import__("os").path.abspath(__file__)))
import json, numpy as np, matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as p, inductor as I
from matplotlib.patches import Rectangle as Rc
c=I.core("E14/PLT14-3F4-A100"); cop=I.copper(c); f=p.figure(figsize=(13,8.6)); T=[("F.Cu","Top: turn 1"),("In1.Cu","Inner layers 2 and 3 in parallel: turn 2"),("B.Cu","Bottom: turn 3")]
for i,(l,t) in enumerate(T):
    a=f.add_subplot(2,3,i+1); a.fill(*cop[l].exterior.xy,color='#c9772b')
    for s in I.slots(c): a.fill(*s.exterior.xy,color='white',ec='k',lw=.8)
    a.add_patch(Rc((-7,-2.5),14,5,fill=False,ec='#444',ls='--',lw=1.2))
    for g in "ABC": a.plot(*zip(*I.vias(g)),'o',ms=3,color='k' if g in {"F.Cu":"A","In1.Cu":"AB","B.Cu":"BC"}[l] else '#bbb')
    if l=="F.Cu": a.text(-4.2,-9.9,"SW in",ha='center',va='bottom')
    if l=="B.Cu": a.text(4.2,-9.9,"3.3 V out",ha='center',va='bottom')
    a.set_title(t,fontsize=11,pad=16); a.set_aspect('equal'); a.set_xlim(-9.5,9.5); a.set_ylim(7.2,-10.2); a.set_xlabel("mm"); [a.spines[k].set_visible(False) for k in("top","right")]
a=f.add_subplot(2,1,2); fe='#7d8794'
for x,y,w,h in ((-7,-1.5,14,1.5),(-7,2,14,1.5),(-7,0,1.5,2),(5.5,0,1.5,2),(-1.5,.3,3,1.7)): a.add_patch(Rc((x,y),w,h,color=fe,lw=0))
z0=.37
for x in (-9.5,-5.25,1.7,7.35): 
    w={-9.5:2.15,-5.25:3.55,1.7:3.55,7.35:2.15}[x]; a.add_patch(Rc((x,z0),w,1.6,color='#dfe8d8',lw=0))
sys.path.insert(0, __import__("os").path.dirname(__import__("os").path.abspath(__file__))); from window import stack
for z,t in stack(z0):
    for x in (-5.0,1.95): a.add_patch(Rc((x,z),3.05,t,color='#c9772b',lw=0))
a.annotate("0.3 mm gap, already ground\nin the centre leg",(0,.15),(0,-2.9),ha='center',arrowprops=dict(arrowstyle='-|>'),fontsize=10)
a.text(0,2.75,"E14/3.5/5/R-3F4-A100-P (from the top)",ha='center',va='center',color='w',fontsize=10); a.text(-4.2,-.75,"PLT14/5/1.5/S-3F4 (below)",ha='center',va='center',color='w',fontsize=10)
a.annotate("winding: 2 oz outer, 1 oz inner",(4.6,1.93),(9.7,2.6),arrowprops=dict(arrowstyle='-|>'),fontsize=10,va='center'); a.text(9.7,1.1,"1.6 mm board, pushed\nup against the E half",fontsize=10,va='center')
a.set_xlim(-10,15); a.set_ylim(-3.1,3.8); a.set_aspect('equal'); a.axis('off'); a.set_title("Cut through the middle of the core (to scale)",fontsize=11)
p.tight_layout(); p.savefig(sys.argv[1],dpi=130)
