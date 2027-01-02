from hyb import *
B=dict(ru=27e3,rb=1e3); off='0'
W=dict(vb=18,temp=60,beta=300,isf=3,cgs=4e-6,vtp=-2.5,tol=1.01)
many({'worst corner pings/30ms':dict(pin='PULSE(0 3.3 .4 1u 1u 20u 30m)',dur=.9,**W,**B),'worst corner pings/100ms':dict(pin='PULSE(0 3.3 .4 1u 1u 20u 100m)',dur=.9,**W,**B)})
sw=".model SS SW(Ron=.1 Roff=1e9 Vt=2.5 Vh=.1)\nVs cs 0 PULSE(0 5 .4 .1u .1u 1 2)\n"
m="meas tran off trig at=.4 when vg=1.0 fall=1"
m="meas tran off when vg=1.0 fall=1"
print('off = time at which gate drive falls under 1 V (fault at .4)')
pd=dict(pin='PULSE(0 3.3 .3 1u 1u 20u 30m)')
for nm,p in(('idle',dict(pin='0')),('pinging',pd)):
  many({nm+' DETECT->GND':dict(extra=sw+"S1 d1 0 cs 0 SS",meas=m,**p,**B),nm+' DETECT->20V':dict(extra=sw+"S1 d1 bus cs 0 SS",meas=m,**p,**B),
  nm+' neighbor pulled':dict(here1=".model S2 SW(Ron=100 Roff=1e9 Vt=2.5 Vh=.1)\nVs2 cx 0 PULSE(5 0 .4 .1u .1u 1 2)\nSx d1 h1 cx 0 S2",meas=m,**p,**B)})
print('sender removed, old 27k'); many({'pulled, old':dict(pin='0',dsend=0,rl=.001,ru=27e3,rb=1e3,extra='',here1=".model S2 SW(Ron=100 Roff=1e9 Vt=2.5 Vh=.1)\nVs2 cx 0 PULSE(5 0 .4 .1u .1u 1 2)\nSx d1 h1 cx 0 S2",meas=m)})
m2="meas tran iin max @rl1[i]\nmeas tran hmax max v(t1) from=.001"
for v in(21,23.7): many({f'HERE straight on {v}':dict(pin='0',here1=f'Vx h1 0 {v}',vb=21,meas=m2,**B),f'H tap on {v}':dict(pin='0',here1=f'Vx h1 0 {v}',vb=21,listen='tap',meas="meas tran hmax max v(o1)",**B)})
many({'HERE on ground':dict(pin='0',here1='Rx h1 0 1',**B),'listener unpowered':dict(pin='0',v3=0.0001,**B),'HERE bouncing 5x1ms':dict(pin='0',here1=".model S2 SW(Ron=100 Roff=1e9 Vt=2.5 Vh=.1)\nVs2 cx 0 PULSE(5 0 .4 1u 1u .3m 1m)\nSx d1 h1 cx 0 S2",dur=.006,**B),
 'bus step -1.5 V in 1us':dict(pin='0',busx='PULSE(20 18.5 .4 1u 1u .5m 1m)',**B),'bus step -5 V':dict(pin='0',busx='PULSE(20 15 .4 1u 1u .5m 1m)',dur=.02,**B),'bus step -9 V':dict(pin='0',busx='PULSE(20 11 .4 1u 1u .5m 1m)',dur=.02,**B)})
# window: resistor to ground on DETECT, with and without the sender
print('window: gate drive at R')
import re
for snd in(1,0):
  C={}
  for r in(6e3,8e3,10e3,12e3,15e3,27e3,100e3,150e3,200e3,300e3,1e6,1e9):
    for t in(0,60): C[(r,t)]=dict(n=1,pin='0',here1=f'Rx d1 0 {r}',vb=20,temp=t,dur=.01,**B)
  import hyb; o=hyb.deck
  if not snd: hyb.deck=lambda **k: '\n'.join(l for l in o(**k).splitlines() if not re.match(r'Dp\d',l))
  with ThreadPoolExecutor(8) as e: R=dict(zip(C,e.map(lambda k:run(**k).get('vg0'),C.values())))
  hyb.deck=o; print('with sender' if snd else 'without',R)
