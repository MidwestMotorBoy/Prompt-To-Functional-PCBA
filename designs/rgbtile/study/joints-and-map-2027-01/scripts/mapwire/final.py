from tx import *
B=dict(rbias=100e3)
S=[dict(vb=vb,t=t,beta=b,isf=i,n=n,hi=2.64,v3=v3,cgs=cg,rt=4.7e3*1.02,ct=8.5e-9,rpu=rp,cr=.85e-9,tol=tl) for vb in(18,21) for t in(0,60) for b,i in((60,.3),(300,3),(60,3)) for n in(1,2,4) for v3,cg,rp in((3.25,10e-6,30e3),(3.35,5e-6,100e3)) for tl in(.98,1.02)]
with ThreadPoolExecutor(8) as ex: R=list(ex.map(lambda k:run(f=500,dur=.036,**k,**B),S))
g=lambda a:[r.get(a,float('nan')) for r in R]
print(len(R),{a:(round(min(g(a)),6),round(max(g(a)),6)) for a in('d0','dmax','dmin','vg0','vg1','c0','cmax','wid')}); d=[r.get('r15',0)-r.get('r5',0) for r in R]; print('10 pulses take',min(d),max(d),'expect 0.020')
for n in(1,4): print(n,'amp',[(h,round(run(hi=h,n=n,f=250,dur=.04,**B).get('cmax',0),2)) for h in(.5,.6,.7,.8,.9,1,1.2)])
for n in(1,4): print(n,'bus',[(h,round(run(ripple=h,n=n,quiet=1,dur=.04,**B).get('cmax',0),2)) for h in(.4,.6,.8,1.,1.2)])
# hard short / hard open of HERE for a time w: gate drive left
for w in(20e-6,50e-6,100e-6,200e-6,500e-6,2e-3):
    o=[]
    for kind in('short','open'):
        q=[]
        for vb,t,b,i in((18,0,300,.3),(18,60,300,3),(21,60,300,3)):
            if kind=='short': ex=f"Vs cs 0 PULSE(0 5 .5 .1u .1u {w} 1)\nS1 d1 0 cs 0 SS\n.model SS SW(Ron=100 Roff=1e9 Vt=2.5 Vh=.1)"; n=4
            else: ex=f"Vs cs 0 PULSE(5 0 .5 .1u .1u {w} 1)\nRq d1 hq 27k\nS1 hq 0 cs 0 SS\n.model SS SW(Ron=10 Roff=1e9 Vt=2.5 Vh=.1)"; n=0
            r=run(vb=vb,t=t,beta=b,isf=i,n=n,quiet=1,cgs=5e-6,extra=ex,dur=.05,**B); q.append(r['vg0']-r['vg1'])
        o.append((kind,round(max(q),2)))
    print(w,o)
