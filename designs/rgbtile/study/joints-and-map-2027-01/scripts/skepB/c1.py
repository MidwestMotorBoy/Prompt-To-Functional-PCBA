from hyb import *
import itertools
B=dict(ru=27e3,rb=1e3)
one='PULSE(0 %g .4 1u 1u 20u 1)'
print('values: 27k/4.7k listener, 1k+10n sender, 1M')
many({'nominal':dict(pin=one%3.3,**B),'stuck':dict(pin='PULSE(0 3.3 .4 1u 1u 1 2)',**B),
**{f'toggle {f}':dict(pin=f'PULSE(0 3.3 .4 .1u .1u {.5/f} {1/f})',dur=.25,**B) for f in(50,100,200,500,1000,10000,100000)},
**{f'worst toggle {f}':dict(pin=f'PULSE(0 3.3 .4 .1u .1u {.5/f} {1/f})',dur=.35,vb=18,temp=60,beta=300,isf=3,cgs=4e-6,vtp=-2.5,tol=1.01,**B) for f in(100,200,500,1000)}})
C=[dict(pin=one%hi,vb=vb,temp=t,beta=b,isf=i,n=n,cgs=cg,rpu=rp,tol=tl,ch=ch,vtp=-2.5 if cg<5e-6 else -1.6,dur=.03,**B) for vb in(18,21) for t in(0,60) for b,i in((60,.3),(300,3),(60,3)) for n in(1,4) for hi,cg,rp,ch in((2.64,1e-5,30e3,1e-9),(3.4,4e-6,1e5,1e-10),(2.64,4e-6,1e5,1e-9)) for tl in(.95,1.05)]
with ThreadPoolExecutor(8) as e: R=list(e.map(lambda k:run(**k),C))
print(len(R),'corners',{k:(min(r.get(k,-9) for r in R),max(r.get(k,-9) for r in R)) for k in('vg0','vg1','d0','dmin','o0','omax','drop','wid')})
