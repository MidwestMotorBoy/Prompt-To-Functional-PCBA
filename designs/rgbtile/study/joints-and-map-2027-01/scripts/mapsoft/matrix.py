"""Port of WLED 16.0.1 setUpMatrix panel loop (FX_2Dfcn.cpp): one real 4x4 panel + 1x1 dummy at far corner = a window in a shared canvas. Are all 4 rotations reachable?"""
import itertools
def build(panels):
    W=max(p['x']+p['w'] for p in panels);H=max(p['y']+p['h'] for p in panels);T=[None]*(W*H);pix=0
    for p in panels:
        h,v=(p['h'],p['w']) if p['v'] else (p['w'],p['h'])
        for j in range(v):
            for i in range(h):
                y=v-j-1 if (p['r'] if p['v'] else p['b']) else j
                x=h-i-1 if (p['b'] if p['v'] else p['r']) else i
                if p['s'] and j%2:x=h-x-1
                T[(p['y']+(x if p['v'] else y))*W+p['x']+(y if p['v'] else x)]=pix;pix+=1
    return T,W,H
def led(n,rot,s): # LED n of a tile turned clockwise by rot*90: canvas x,y
    j,i=divmod(n,4);x=3-i if s and j%2 else i;y=j
    for _ in range(rot):x,y=3-y,x
    return x,y
for s in (0,1):
  for rot in range(4):
    ok=[]
    for b,r,v in itertools.product((0,1),repeat=3):
        T,W,H=build([dict(x=8,y=12,w=4,h=4,b=b,r=r,v=v,s=s),dict(x=23,y=23,w=1,h=1,b=0,r=0,v=0,s=0)])
        if all(T[(12+led(n,rot,s)[1])*W+8+led(n,rot,s)[0]]==n for n in range(16)) and T[-1]==16:ok.append((b,r,v))
    print('serpentine' if s else 'rows',rot*90,'b,r,v =',ok,W,H)
