from tx import *
# worst corners; signal
S=[dict(vb=vb,t=t,beta=b,isf=i,n=n,hi=2.64,v3=v3,cgs=cg,rt=4.7e3*1.02,ct=8.5e-9,rpu=rp,cr=cr,tol=tl) for vb in(18,21) for t in(0,60) for b in(60,300) for i in(.3,3) for n in(1,4) for v3,cg,rp in((3.25,10e-6,30e3),(3.35,5e-6,100e3)) for cr in (.85e-9,) for tl in(.98,1.02)]
with ThreadPoolExecutor(8) as ex: R=list(ex.map(lambda k:run(f=250,dur=.1,**k),S))
g=lambda a:[r.get(a,float('nan')) for r in R]
for a in('d0','dmax','dmin','vg0','vg1','c0','cmax','cmin','bmin','wid','r5','r15'): print(a,round(min(g(a)),6),round(max(g(a)),6))
print(len(R),'lost pulses in',sum(abs(r.get('r15',9)-r.get('r5',0)-.04)>1e-4 for r in R))
# safety: 300 ms of endless toggling at several f, strong side
print('endless toggling, drive before -> lowest')
for f in(250,500,1000,3000,10000,50000):
    Q=[dict(vb=vb,t=t,beta=300,isf=i,n=4,hi=3.4,cgs=5e-6,rt=4.6e3,ct=11e-9,f=f,dur=1.0 if f<4000 else .2) for vb in(18,21) for t in (0,60) for i in(.3,3)]
    with ThreadPoolExecutor(8) as ex: q=list(ex.map(lambda k:run(**k),Q))
    print(f,round(min(r['vg0'] for r in q),2),round(min(r['vg1'] for r in q),2))
# amplitude threshold and ripple threshold (quiet neighbours)
for kw in(dict(),dict(t=60,beta=300),dict(t=0,beta=60)):
    for h in(.2,.4,.6,.8,1,1.3,1.6): print('amp',kw,h,round(run(hi=h,f=250,dur=.1,**kw).get('cmax',0),2),end=' | ')
    print()
    for h in(.05,.1,.2,.3,.5,1): print('bus step',kw,h,round(run(ripple=h,quiet=1,dur=.1,**kw).get('cmax',0),2),end=' | ')
    print()
