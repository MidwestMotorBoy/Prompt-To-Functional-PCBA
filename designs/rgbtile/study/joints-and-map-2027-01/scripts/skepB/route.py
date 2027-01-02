"""Rough 2-layer A* on rev L's real copper (0.2 mm grid): can 4 tap tracks + 1 ping bus reach the sides? Ground pour may be cut; 20 V, EDGE, SW, 3V3 and 5 V pours on top may not. Track .2, gap .2, via .5"""
import json,re,math,heapq,numpy as np,sys
from shapely.geometry import LineString,Point,Polygon,box
from shapely.ops import unary_union
from shapely import contains_xy
D='/home/user/prompt-to-functional-pcba/designs/rgbtile/layout/'
s=open(D+'rgbtile.kicad_pcb').read(); g=json.load(open(D+'geo.json'))
def parse(s):
    st=[[]]
    for m in re.finditer(r'"((?:[^"\\]|\\.)*)"|\(|\)|[^\s()"]+',s):
        t=m.group(0)
        if t=='(': st.append([])
        elif t==')': a=st.pop(); st[-1].append(a)
        else: st[-1].append(m.group(1) if t[0]=='"' else t)
    return st[0][0]
P=parse(s); get=lambda n,k:[x for x in n if isinstance(x,list) and x and x[0]==k]
pads=[];xs=ys=0
for f in get(P,'footprint'):
    a=[float(v) for v in get(f,'at')[0][1:]]; fx,fy=a[:2]; fr=a[2] if len(a)>2 else 0
    ref=[p[2] for p in get(f,'property') if p[1]=='Reference'][0]
    for p in get(f,'pad'):
        pa=[float(v) for v in get(p,'at')[0][1:] if re.match(r'^[-\d.]+$',v)]; c,sn=math.cos(math.radians(fr)),math.sin(math.radians(fr)); x,y=pa[0]*c+pa[1]*sn+fx,-pa[0]*sn+pa[1]*c+fy
        w,h=[float(v) for v in get(p,'size')[0][1:]]; th=math.radians(pa[2] if len(pa)>2 else 0); q=[(x+u*math.cos(th)+v*math.sin(th),y-u*math.sin(th)+v*math.cos(th)) for u,v in((-w/2,-h/2),(w/2,-h/2),(w/2,h/2),(-w/2,h/2))]
        net=get(p,'net'); pads.append((ref,p[1],(x,y),Polygon(q),net[0][-1] if net else '',get(p,'layers')[0][1:] if get(p,'layers') else ['F.Cu']))
hole=[p for p in pads if p[0]=='H1'][0][2]; ox,oy=hole[0]+37,hole[1]+37     # board origin in the file
out=unary_union([box(-42.5,-42.5,42.5,42.5),box(-20,-48.8,20,48.8),box(-48.8,-20,48.8,20)])
ob={'F.Cu':[],'B.Cu':[]}; sh=lambda q:Polygon([(x-ox,y-oy) for x,y in q.exterior.coords])
for r,n,c,q,net,l in pads:
    for L in ob:
        if L in l or '*.Cu' in l: ob[L].append(sh(q))
for t in g['tracks']: 
    if t['net']!='GND': ob[t['layer']].append(LineString(t['pts']).buffer(t['w']/2))
V=[Point(v[1],v[2]).buffer(v[3]/2) for v in g['vias']]
for L in ob: ob[L]+=V
for z in g['zones']:
    if z['net']!='GND': ob[z['layer']].append(Polygon(z['pts']).buffer(.2))
ant=Polygon([(-60,-60),(-22,-60),(-22,-36),(-36,-22),(-60,-22)]); G=.2; N=490; X=(np.arange(N)-N//2)*G; XX,YY=np.meshgrid(X,X,indexing='ij')
def mask(geoms,gr): u=unary_union([a.buffer(gr) for a in geoms]); return contains_xy(u,XX,YY)
inside=contains_xy(out.buffer(-.7).difference(ant.buffer(.3)),XX,YY)
def route(src,dst,ex,rm=()):
    """src pad ref-name or list of cells; returns path"""
    blk=[mask(ob[L]+ex[L],.3)|~inside for L in('F.Cu','B.Cu')]; vb=mask(ob['F.Cu']+ex['F.Cu'],.45)|mask(ob['B.Cu']+ex['B.Cu'],.45)|~inside
    ix=lambda p:(int(round(p[0]/G))+N//2,int(round(p[1]/G))+N//2)
    for c,rad in rm:
        m=(XX-c[0])**2+(YY-c[1])**2<rad**2
        for b in blk: b[m]=False
    Q=[];dist={}
    for p,L in src: i=(L,*ix(p)); dist[i]=0; heapq.heappush(Q,(0,i,None))
    dx,dy=ix(dst); par={}
    while Q:
        d,i,pp=heapq.heappop(Q)
        if i in par: continue
        par[i]=pp; L,x,y=i; gd=dist[i]
        if (x,y)==(dx,dy): 
            o=[i]
            while par[o[-1]]: o.append(par[o[-1]])
            return o[::-1]
        for a,b,c in((1,0,1),(-1,0,1),(0,1,1),(0,-1,1),(1,1,1.414),(1,-1,1.414),(-1,1,1.414),(-1,-1,1.414)):
            j=(L,x+a,y+b)
            if 0<=j[1]<N and 0<=j[2]<N and not blk[L][j[1],j[2]] and gd+c<dist.get(j,1e9): dist[j]=gd+c; heapq.heappush(Q,(gd+c+math.hypot(j[1]-dx,j[2]-dy),j,i))
        j=(1-L,x,y)
        if not vb[x,y] and gd+12<dist.get(j,1e9): dist[j]=gd+12; heapq.heappush(Q,(gd+12+math.hypot(x-dx,y-dy),j,i))
xy=lambda c:(X[c[1]],X[c[2]])
ring=unary_union([Polygon(z['pts']) for z in g['zones'] if z['net']=='20V'])
def S(k,t,r): a=math.radians((180,90,0,-90)[k-1]); sn,cs=round(math.sin(a)),round(math.cos(a)); return (r*sn+t*cs,r*cs-t*sn)
def add(ex,o):
    for A,B in zip(o,o[1:]):
        if A[0]==B[0]: ex[('F.Cu','B.Cu')[A[0]]].append(LineString([xy(A),xy(B)]).buffer(.1))
        else:
            for L in ex: ex[L].append(Point(xy(A)).buffer(.25))
def show(nm,o,rep):
    if not o: print(nm,'NO ROUTE'); return
    le=[0,0];v=0;cr=0;was=False;mx=0
    for A,B in zip(o,o[1:]):
        if A[0]!=B[0]: v+=1
        else: le[A[0]]+=math.dist(xy(A),xy(B))
    for A in o:
        r=max(abs(q) for q in xy(A)); now=31.6<r<33.6 or (A[0]==1 and False)
        if now and not was: cr+=1
        was=now
    print(f'{nm:12} top {le[0]:5.0f} mm  bottom {le[1]:5.0f} mm  vias {v}  passes the 20 V ring zone {cr}'); rep.append(o)
if __name__=='__main__':
    pad={p[1]:((p[2][0]-ox,p[2][1]-oy)) for p in pads if p[0]=='U4'}
    near=lambda c:[(c,1.3)]
    TAP=lambda k:S(k,13,37.6); PING=lambda k:S(k,-9.6,37.9)
    for nm,free in(('H/hybrid: 4 taps + ping bus',1),):
        ex={'F.Cu':[],'B.Cu':[]}; rep=[]
        for n,k in((('5'),1),('6',2),('20',4),('19',3)):            # GPIO14, 12, 5, 4
            o=route([(pad[n],1)],TAP(k),ex,near(pad[n])+near(TAP(k))); show(f'tap {k}',o,rep); add(ex,o or [])
        bus=[(pad['4'],1)]                                                  # GPIO16
        for k in(1,2,3,4):
            o=route(bus,PING(k),ex,near(pad['4'])+near(PING(k))); show(f'ping to {k}',o,rep)
            if o: bus+=[(xy(c),c[0]) for c in o]; add(ex,[])
    import matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as pl
    f,a=pl.subplots(1,2,figsize=(18,9))
    for i,L in enumerate(ob):
        u=unary_union(ob[L]); 
        for q in getattr(u,'geoms',[u]): a[i].fill(*q.exterior.xy,color='.8')
        for n,o in enumerate(rep):
            for A,B in zip(o,o[1:]):
                if A[0]==B[0]==i: a[i].plot(*zip(xy(A),xy(B)),color=f'C{min(n,4)}')
        a[i].plot(*out.exterior.xy,'k'); a[i].invert_yaxis(); a[i].set_aspect('equal'); a[i].set_title(L)
    f.tight_layout(); f.savefig('/tmp/con/skepB/route.png',dpi=60)
