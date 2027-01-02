# chance a spring's force window covers the joint. y and z limits = 3 sigma as in tol.py; x=.65 plus row drift .6
from math import erf,sqrt
P=lambda lo,hi,m,s:.5*(erf((hi-m)/s/sqrt(2))-erf((lo-m)/s/sqrt(2)))
for n,t,s0 in (("depth stack alone .5",.5,0),("with nose length +/-.25",sqrt(.5**2+.25**2),0)):
  for name,w in (("HOAUC .4 window",.4),("Harwin 10mm .7",.7),("AVX 1.0",1.0),("G-Switch 1.35 (to working pos.)",1.15),("wanted 1.4",1.4)):
    p=P(-w/2,w/2,0,t/3); print(n,name,f"window {w}: one contact outside {100*(1-p):.2f} %")
for name,pitch,nose in (("3.0 pitch",3.0,.5),("2.5 pitch",2.5,.5),("5.0 (skip one)",5.0,.5)):
  for gap in (.3,.5,.8):
    w=pitch-gap; print(name,"plate",w,"centre on plate +/-%.2f"%(w/2),"touches next plate at %.2f"%(pitch-w/2-nose/2))
