from tx import *
S=[dict(vb=vb,t=t,beta=b,isf=i,n=n,v3=v3,cgs=cg,rt=4.7e3*1.02,ct=8.5e-9,rpu=rp,cr=.85e-9,tol=.98,hi=2.64) for vb,t,b,i in((18,0,60,.3),(18,60,300,3),(21,0,300,3),(21,60,60,.3)) for n in(1,4) for v3,cg,rp in((3.25,10e-6,30e3),(3.35,5e-6,100e3))]
for rb in(470e3,220e3,100e3):
  with ThreadPoolExecutor(8) as ex: R=list(ex.map(lambda k:run(rbias=rb,f=250,dur=.045,**k),S))
  g=lambda a:[r.get(a,float('nan')) for r in R]
  print(rb,'cmax min',round(min(g('cmax')),2),'c0 max',round(max(g('c0')),3),'wid',min(g('wid')),max(g('wid')),'15-5',min(g('r15'))-max(g('r5')))
  with ThreadPoolExecutor(8) as ex:
    H=(.3,.5,.7,1,1.3); print(' amp',[(h,round(r.get('cmax',0),2)) for h,r in zip(H,ex.map(lambda h:run(hi=h,f=250,dur=.05,rbias=rb),H))])
    H=(.1,.2,.3,.5,.8,1.2); print(' bus',[(h,round(r.get('cmax',0),2)) for h,r in zip(H,ex.map(lambda h:run(ripple=h,quiet=1,dur=.05,rbias=rb),H))])
