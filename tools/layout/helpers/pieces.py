"""pieces.py <run dir> <board: cu|rt|clean|r1...> NET...  [-v]
The connected pieces of each net whose name contains NET, from <run>/<board>.e.json: which pads, vias and tracks
hang together (pours are not counted, so a net joined only by a pour shows as several pieces). For reading why a
net is still open after a route. From the Fable 5.2 bench run (2026-12-07)."""
import json,sys,math
run,board=sys.argv[1],sys.argv[2]
d=json.load(open(f'{run}/{board}.e.json'))
def seg_d(p,a,b):
    ax,ay=a;bx,by=b;px,py=p
    dx,dy=bx-ax,by-ay
    L=dx*dx+dy*dy
    t=0 if L==0 else max(0,min(1,((px-ax)*dx+(py-ay)*dy)/L))
    return math.hypot(px-ax-t*dx,py-ay-t*dy)
for pat in sys.argv[3:]:
    nets=sorted({p['net'] for p in d['pads'] if pat in p['net']})
    for net in nets:
        items=[]
        for p in d['pads']:
            if p['net']==net:
                box={}
                for L,sh in p['shapes'].items():
                    xs=[q[0] for s in sh for q in s['ring']];ys=[q[1] for s in sh for q in s['ring']]
                    box[L]=(min(xs),min(ys),max(xs),max(ys))
                items.append(('pad',p,box))
        for t in d['tracks']:
            if t['net']==net: items.append(('trk',t,None))
        for v in d['vias']:
            if v['net']==net: items.append(('via',v,None))
        n=len(items);par=list(range(n))
        def f(i):
            while par[i]!=i:
                par[i]=par[par[i]];i=par[i]
            return i
        def touch(A,B):
            ka,a,ba=A;kb,b,bb=B
            if ka>kb: return touch(B,A)
            if ka=='pad' and kb=='pad': return False
            if ka=='pad' and kb=='trk':
                bx=ba.get(b['layer'])
                if not bx: return False
                for e in (b['a'],b['b']):
                    if bx[0]-0.02<=e[0]<=bx[2]+0.02 and bx[1]-0.02<=e[1]<=bx[3]+0.02: return True
                # track passing through pad centre
                return seg_d((a['x'],a['y']),b['a'],b['b'])<0.05
            if ka=='pad' and kb=='via':
                for L,bx in ba.items():
                    if bx[0]-0.1<=b['x']<=bx[2]+0.1 and bx[1]-0.1<=b['y']<=bx[3]+0.1: return True
                return False
            if ka=='trk' and kb=='trk':
                if a['layer']!=b['layer']: return False
                r=(a['w']+b['w'])/2-0.01
                return min(seg_d(a['a'],b['a'],b['b']),seg_d(a['b'],b['a'],b['b']),seg_d(b['a'],a['a'],a['b']),seg_d(b['b'],a['a'],a['b']))<r
            if ka=='trk' and kb=='via':
                return seg_d((b['x'],b['y']),a['a'],a['b'])<(a['w']+b['size'])/2-0.01
            if ka=='via' and kb=='via': return math.hypot(a['x']-b['x'],a['y']-b['y'])<0.3
        for i in range(n):
            for j in range(i+1,n):
                if touch(items[i],items[j]): par[f(i)]=f(j)
        groups={}
        for i in range(n): groups.setdefault(f(i),[]).append(items[i])
        print(f'== {net}: {len(groups)} pieces (zones not counted)')
        for g in groups.values():
            pads=[f"{p['ref']}.{p['num']}({p['x']:.2f},{p['y']:.2f})" for k,p,_ in g if k=='pad']
            vias=[f"({v['x']:.2f},{v['y']:.2f})" for k,v,_ in g if k=='via']
            ends=[]
            for k,t,_ in g:
                if k=='trk': ends.append(f"{t['layer'][:3]} {t['w']} {t['a'][0]:.2f},{t['a'][1]:.2f}>{t['b'][0]:.2f},{t['b'][1]:.2f}")
            print('  piece: pads',' '.join(pads),'| vias',' '.join(vias))
            if '-v' in sys.argv or len(ends)<=14:
                for e in ends: print('      ',e)
            else: print('       ',len(ends),'tracks')
