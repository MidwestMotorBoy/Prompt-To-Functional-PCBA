"""etaps.py base.e.json out.routes.json NET[,NET...] [only.json]

One via per top-side SMD pad of the given plane nets, placed by script before the router runs: in the pad when
that is legal, else beside it (within 2.2 mm) with a straight 0.2 mm stub. Pads that hold their own plated holes
are skipped. only.json, if given, is a list of "REF.PAD" to limit the run. Writes a routes file for eapply.sh and
out.routes.json.failed (pads with no legal spot). Vias in pads need plugged vias at the fab: check that the board
allows them. The router needs tens of seconds per plane connection on a large board; this takes seconds for all."""
import sys,json,math,numpy as np
import os
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
import er
G=er.G
if len(sys.argv)<4: sys.exit(__doc__)
W=er.World(sys.argv[1]); NETS=sys.argv[3].split(',')
skip=set(json.load(open(sys.argv[4]))) if len(sys.argv)>4 else None   # optional: only these "REF.PAD"
routes=[]; st=dict(inpad=0,stub=0,fail=0); failed=[]
pads=[p for p in W.D['pads'] if p['net'] in NETS and p['drill'][0]==0 and 'F.Cu' in p['shapes']]
pads.sort(key=lambda p:(p['box'][2]-p['box'][0])*(p['box'][3]-p['box'][1]))   # small pads first: they have the fewest choices
drilled=[q for q in W.D['pads'] if q['drill'][0]>0]
for p in pads:
    if any(q['ref']==p['ref'] and q['net']==p['net'] and p['box'][0]<=q['x']<=p['box'][2] and p['box'][1]<=q['y']<=p['box'][3] for q in drilled): continue   # a pad with its own plated holes is tapped already
    if skip is not None and '%s.%s'%(p['ref'],p['num']) not in skip: continue
    n=W.netid[p['net']]; cx,cy=W.cell(p['x'],p['y']); m=int(2.4/G)
    x0,y0,x1,y1=max(cx-m,0),max(cy-m,0),cx+m+1,cy+m+1; win=(x0,y0,x1,y1)
    fs,fsd,vs,_,_,_=W.masks(n,win,0.1)
    os_=W.As.other(n,y0,y1,x0,x1); od=W.Ad.other(n,y0,y1,x0,x1)
    vneed=er.CLR+er.VIA_D/2+er.TOL_O+0.11
    hole=(W.hole_s[y0:y1,x0:x1]>=er.HOLE2HOLE+er.VIA_DRILL/2+er.TOL_O+0.06)&~(W.hole_d[y0:y1,x0:x1]<er.HOLE2HOLE+er.VIA_DRILL/2+er.TOL_O+0.06)
    ok=(os_.min(axis=0)>=vneed)&(od.min(axis=0)>=vneed)&~W.ko_via[y0:y1,x0:x1]&hole
    b=p['box']; yy,xx=np.mgrid[y0:y1,x0:x1]; X=W.X0+xx*G; Y=W.Y0+yy*G
    inpad=(X>=b[0]+0.1)&(X<=b[2]-0.1)&(Y>=b[1]+0.1)&(Y<=b[3]-0.1)&(W.smd[y0:y1,x0:x1]==n+1)
    d2=(X-p['x'])**2+(Y-p['y'])**2
    c=ok&inpad
    if c.any():
        i=np.argmin(np.where(c,d2,1e9)); vy,vx=np.unravel_index(i,c.shape); x,y=float(X[vy,vx]),float(Y[vy,vx])
        it=[["V",-1,round(x,4),round(y,4),er.VIA_D,er.VIA_DRILL]]; st['inpad']+=1
    else:
        c=vs&ok&(d2<=2.2**2); best=None
        for i in np.argsort(np.where(c,d2,1e9),axis=None)[:400]:
            vy,vx=np.unravel_index(i,c.shape)
            if not c[vy,vx]: break
            # straight stub on F.Cu from the pad centre: every cell on the way must be free for a 0.2 mm track
            k=max(abs(vx-(cx-x0)),abs(vy-(cy-y0)),1); good=True
            for t in range(k+1):
                ax=int(round((cx-x0)+(vx-(cx-x0))*t/k)); ay=int(round((cy-y0)+(vy-(cy-y0))*t/k))
                if not fsd[0,ay,ax]: good=False; break
            if good: best=(vx,vy); break
        if best is None: st['fail']+=1; failed.append('%s.%s'%(p['ref'],p['num'])); continue
        x,y=float(X[best[1],best[0]]),float(Y[best[1],best[0]])
        it=[["T",0,p['x'],p['y'],round(x,4),round(y,4),0.2],["V",-1,round(x,4),round(y,4),er.VIA_D,er.VIA_DRILL]]; st['stub']+=1
    W.add_route(n,it,dict(t=0)); routes.append(dict(net=p['net'],items=it,meta=dict(tap=p['ref']+'.'+p['num'])))
json.dump(dict(routes=routes,voids=[]),open(sys.argv[2],'w')); json.dump(failed,open(sys.argv[2]+'.failed','w'))
print(st,len(pads)); print('failed',failed[:60])
