"""prox.py <run dir> <board: rt|clean|...> VICTIM AGGR1,AGGR2,... [max gap mm, default 1.0]
Stretches of the victim net's tracks and vias that run close to copper of the aggressor nets (tracks on the same
layer, vias on any layer), from <run>/<board>.e.json. Net names are full board names. For finding where a quiet
signal (I2C, a thermistor) picks up a switch node before the coupling grade says so. From the Fable 5.2 bench run."""
import json,sys,math
run,board,vic,ag=sys.argv[1:5]; mg=float(sys.argv[5]) if len(sys.argv)>5 else 1.0
d=json.load(open(f'{run}/{board}.e.json'))
ags=ag.split(',')
def segd(p,a,b):
    ax,ay=a;bx,by=b;px,py=p;dx,dy=bx-ax,by-ay;L=dx*dx+dy*dy
    t=0 if L==0 else max(0,min(1,((px-ax)*dx+(py-ay)*dy)/L))
    return math.hypot(px-ax-t*dx,py-ay-t*dy)
at=[t for t in d['tracks'] if t['net'] in ags]; av=[v for v in d['vias'] if v['net'] in ags]
tot=0
for t in d['tracks']:
    if t['net']!=vic: continue
    L=math.hypot(t['b'][0]-t['a'][0],t['b'][1]-t['a'][1]); n=max(1,int(L/0.1))
    close=0;best=9;what=''
    for i in range(n+1):
        p=(t['a'][0]+(t['b'][0]-t['a'][0])*i/n,t['a'][1]+(t['b'][1]-t['a'][1])*i/n);m=9;w=''
        for s in at:
            if s['layer']==t['layer']:
                dd=segd(p,s['a'],s['b'])-s['w']/2-t['w']/2
                if dd<m: m=dd;w='trk '+s['net'].split('/')[-1]
        for v in av:
            dd=math.hypot(p[0]-v['x'],p[1]-v['y'])-v['size']/2-t['w']/2
            if dd<m: m=dd;w='via %s %.2f,%.2f'%(v['net'].split('/')[-1],v['x'],v['y'])
        if m<mg: close+=L/n
        if m<best: best=m;what=w
    if best<mg: print('%s %.2f,%.2f>%.2f,%.2f len %.1f close %.1f mm min gap %.2f to %s'%(t['layer'][:3],t['a'][0],t['a'][1],t['b'][0],t['b'][1],L,close,best,what)); tot+=close
for v in d['vias']:
    if v['net']!=vic: continue
    m=9;w=''
    for s in at:
        dd=segd((v['x'],v['y']),s['a'],s['b'])-s['w']/2-v['size']/2
        if dd<m: m=dd;w='trk %s %s'%(s['net'].split('/')[-1],s['layer'])
    for u in av:
        dd=math.hypot(u['x']-v['x'],u['y']-v['y'])-0.45
        if dd<m: m=dd;w='via %s'%u['net'].split('/')[-1]
    if m<mg: print('VIA %.2f,%.2f gap %.2f to %s'%(v['x'],v['y'],m,w))
print('total close mm',round(tot,1))
