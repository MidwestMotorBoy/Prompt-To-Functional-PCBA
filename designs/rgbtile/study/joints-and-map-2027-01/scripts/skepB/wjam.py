import sys; sys.path.insert(0,'/tmp/con/mapwire'); sys.dont_write_bytecode=True
from tx import *
B=dict(rbias=1e5,f=250,dur=.05)
m="meas tran c1 find v(c) at=.53\nmeas tran r1 when v(c)=2.475 rise=3\nmeas tran r2 when v(c)=2.475 rise=7"
print('W alone',run(pr=m,**B).get('wid'),[round(run(pr=m,**B)[k],5) for k in('r1','r2')])
for f2 in(1000,10000):
    r=run(pr=m,extra=f"Vj q2 zz PULSE(0 3.3 .5 .1u .1u {.5/f2} {1/f2})\nRzz zz 0 470",**B); print('W, other neighbour toggling',f2,{k:round(r[k],5) for k in('r1','r2','cmax') if k in r},'(4 pulses must take .016 s)')
for n in(1,4): print('W bus steps, sides joined',n,[(h,round(run(ripple=h,n=n,quiet=1,rbias=1e5,dur=.04).get('cmax',0),2)) for h in(.3,.5,.7,1.)])
