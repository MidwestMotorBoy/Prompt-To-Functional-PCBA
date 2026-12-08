"""hcheck.py <run dir> [copper.txt] [REF,REF to skip]
Rough clearance check of the hand tracks and vias in copper.txt (default <run>/copper.txt) against the pads, the
planned vias and tracks of <run>/cu.e.json and each other, before a copper rebuild: seconds instead of a 2 minute
`layout.sh place` that ends in DRC errors. Pads count by their bounding box, so a line here can be a false alarm at
a round pad; no line here has always meant 0 DRC errors from the hand copper. Planner copper a `drop`/`unvia` of
the same file removes is still counted (it is in cu.e.json until the rebuild). From the Fable 5.2 bench run."""
import json,sys,math
import os
run=sys.argv[1]; cf=sys.argv[2] if len(sys.argv)>2 and os.path.exists(sys.argv[2]) else run+'/copper.txt'
skip=set(sys.argv[-1].split(',')) if len(sys.argv)>2 and not os.path.exists(sys.argv[-1]) else set()
d=json.load(open(f'{run}/cu.e.json'))
nets={p['net'] for p in d['pads']}
nc=d['netclass']
def full(n):
    if '@' in n:
        a,b=n.split('@'); return os.environ.get('NET_AT_FMT','/USB Port %s/%s')%(b,a)
    if n in nets: return n
    c=[x for x in nets if x.endswith('/'+n)]
    return c[0] if c else n
def segd(p,a,b):
    ax,ay=a;bx,by=b;px,py=p;dx,dy=bx-ax,by-ay;L=dx*dx+dy*dy
    t=0 if L==0 else max(0,min(1,((px-ax)*dx+(py-ay)*dy)/L))
    return math.hypot(px-ax-t*dx,py-ay-t*dy)
def segseg(a,b,c,e):
    def ccw(p,q,r): return (q[0]-p[0])*(r[1]-p[1])-(q[1]-p[1])*(r[0]-p[0])
    if ccw(a,b,c)*ccw(a,b,e)<0 and ccw(c,e,a)*ccw(c,e,b)<0: return 0
    return min(segd(a,c,e),segd(b,c,e),segd(c,a,b),segd(e,a,b))
def boxseg(bx,a,b):
    x0,y0,x1,y1=bx
    if x0<=a[0]<=x1 and y0<=a[1]<=y1: return 0
    cs=[(x0,y0),(x1,y0),(x1,y1),(x0,y1)]
    return min(segseg(a,b,cs[i],cs[(i+1)%4]) for i in range(4))
H=[];sh=(0,0)
for ln,l in enumerate(open(cf),1):
    l=l.split('#')[0]
    for i,x in enumerate(sorted([x for x in nets if ' ' in x],key=len,reverse=True)):
        for q in ('"%s"'%x,"'%s'"%x,x):
            if q in l: l=l.replace(q,x.replace(' ','\x00'))
    l=[w.replace('\x00',' ') for w in l.split()]
    if not l: continue
    if l[0]=='shift': sh=(float(l[1]),float(l[2]))
    elif l[0]=='via':
        for q in l[2:]:
            x,y=map(float,q.split(','));H.append(('via',full(l[1]),None,0.45,[(x+sh[0],y+sh[1])],ln))
    elif l[0]=='track':
        pts=[tuple(map(float,q.split(','))) for q in l[4:]]
        pts=[(x+sh[0],y+sh[1]) for x,y in pts]
        for a,b in zip(pts,pts[1:]): H.append(('trk',full(l[1]),l[2],float(l[3]),[a,b],ln))
old={(round(v['x'],3),round(v['y'],3)) for v in d['vias']}
oldt={(t['layer'],round(t['a'][0],3),round(t['a'][1],3),round(t['b'][0],3),round(t['b'][1],3)) for t in d['tracks']}
def cls(n): return nc.get(n,'Default')
def need(n1,n2,pad=False):
    c1,c2=cls(n1),cls(n2)
    if not pad and {c1,c2}=={'HighCurrent','Default'}: return 0.25
    return 0.15
bad=0
for k,net,lay,w,pts,ln in H:
    r=w/2
    # pads
    for p in d['pads']:
        if p['net']==net or p['ref'] in skip: continue
        for L,shp in p['shapes'].items():
            if k=='trk' and L!=lay: continue
            xs=[q[0] for s in shp for q in s['ring']];ys=[q[1] for s in shp for q in s['ring']]
            bx=(min(xs),min(ys),max(xs),max(ys))
            if bx[2]<min(q[0] for q in pts)-1 or bx[0]>max(q[0] for q in pts)+1 or bx[3]<min(q[1] for q in pts)-1 or bx[1]>max(q[1] for q in pts)+1: continue
            dd=boxseg(bx,pts[0],pts[-1])-r
            if dd<0.15-1e-3: print(f'L{ln} {k} {net} {pts} vs pad {p["ref"]}.{p["num"]} {p["net"]} gap {dd:.3f}');bad+=1
            break
    for v in d['vias']:
        if v['net']==net: continue
        dd=segd((v['x'],v['y']),pts[0],pts[-1])-r-v['size']/2
        lim=0.15 if k=='trk' else 0.15
        if k=='via' and {cls(net),cls(v['net'])}=={'HighCurrent','Default'}: lim=0.25
        if k=='trk': lim=need(net,v['net'])
        if dd<lim-1e-3: print(f'L{ln} {k} {net} {pts} vs planned via {v["net"]} ({v["x"]},{v["y"]}) gap {dd:.3f}');bad+=1
    for t in d['tracks']:
        if t['net']==net or (k=='trk' and t['layer']!=lay): continue
        dd=segseg(pts[0],pts[-1],t['a'],t['b'])-r-t['w']/2
        if dd<need(net,t['net'])-1e-3: print(f'L{ln} {k} {net} {pts} vs planned trk {t["net"]} {t["layer"]} {t["a"]}{t["b"]} gap {dd:.3f}');bad+=1
for i,(k,net,lay,w,pts,ln) in enumerate(H):
    for k2,net2,lay2,w2,pts2,ln2 in H[i+1:]:
        if net==net2: continue
        if k=='trk' and k2=='trk' and lay!=lay2: continue
        dd=segseg(pts[0],pts[-1],pts2[0],pts2[-1])-w/2-w2/2
        if dd<need(net,net2)-1e-3: print(f'L{ln} {k} {net} vs L{ln2} {k2} {net2} gap {dd:.3f}');bad+=1
print('hand items',len(H),'problems',bad)
