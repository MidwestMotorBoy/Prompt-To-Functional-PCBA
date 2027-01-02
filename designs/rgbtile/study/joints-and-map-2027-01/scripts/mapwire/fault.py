from tx import *
B=dict(rbias=100e3,quiet=1,dur=.1,vb=21,pr="meas tran off1 when vg=1.0 fall=1\nmeas tran vend find vg at=.599\nmeas tran bmax max v(bb) from=.5\nmeas tran bbmin min v(bb) from=.5\nmeas tran cm max v(c)\nmeas tran vg4 find v(g4) at=.5999\nmeas tran ibp max @rser[i]\n")
sw=".model SS SW(Ron=.1 Roff=1e9 Vt=2.5 Vh=.1)\nVs cs 0 PULSE(0 5 .5 .1u .1u 1 2)\n"
F={'DETECT to GND':(4,sw+"S1 d1 0 cs 0 SS"),'DETECT to live 20 V':(4,sw+"S1 d1 bus cs 0 SS")}
for nm,(n,ex) in F.items():
    for cr in(1e-9,1e-15):
        r=run(n=n,cr=cr,extra=ex+"\n.options savecurrents",**B); print(nm,'with' if cr>1e-12 else 'without',{k:round(r[k],5) for k in('vg0','off1','vend','bmax','bbmin','cm') if k in r})
ex=".model SS SW(Ron=.1 Roff=1e9 Vt=2.5 Vh=.1)\nVs cs 0 PULSE(5 0 .5 .1u .1u 1 2)\nRq d1 hq 27k\nCq d1 qq 10n\nRqq qq hq 4.7k\nS1 hq 0 cs 0 SS"
for cr in(1e-9,1e-15):
    r=run(n=0,cr=cr,extra=ex,**B); print('neighbour leaves','with' if cr>1e-12 else 'without',{k:round(r[k],5) for k in('vg0','off1','vend','bbmin','cm')})
# sender pin, unpowered (floating) or low, when HERE meets a live DETECT (11 k source) or 21 V directly
import math
for nm,V,Rs in(('live DETECT block',21*.985,8.7e3),('21 V bus',21,0),('23.7 V bus',23.7,0)):
    i=V/(Rs+4.7e3+470); print(nm,'pin floating %.2f V, resistor current %.2f mA, tau %.0f us'%(i*470,i*1e3,(Rs+5170)*.01))
