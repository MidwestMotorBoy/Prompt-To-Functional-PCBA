from tx import *
X="Dcl 0 b DS\nRsh pin 0 470"
S=[dict(vb=vb,t=t,beta=b,isf=i,n=n,hi=2.64,v3=v3,cgs=cg,rt=4.8e3,ct=8.5e-9,rpu=rp,cr=.85e-9,extra=X,rbias=1e5,f=500,dur=.036) for vb,t in((18,0),(18,60),(21,0),(21,60)) for b,i in((60,.3),(300,3)) for n in(1,4) for v3,cg,rp in((3.25,10e-6,30e3),(3.35,5e-6,100e3))]
with ThreadPoolExecutor(8) as ex:R=list(ex.map(lambda k:run(**k),S))
print(len(R),[ (a,min(r.get(a,0) for r in R),max(r.get(a,9) for r in R)) for a in('c0','cmax','wid','bmin')],{round(r.get('r15',0)-r.get('r5',0),5) for r in R})
r=run(n=4,vb=21,quiet=1,rbias=1e5,dur=.05,extra="Dcl 0 b DS\n.model SS SW(Ron=.1 Roff=1e9 Vt=2.5 Vh=.1)\nVs cs 0 PULSE(0 5 .5 .1u .1u 1 2)\nS1 d1 0 cs 0 SS",pr="meas tran bb min v(bb) from=.5");print(r['bb'])
