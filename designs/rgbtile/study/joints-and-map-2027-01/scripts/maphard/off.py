import re,subprocess,ping
for pings in(0,1):
  for c in(6e-6,10e-6):
    d=ping.deck(n=40,cgs=c)
    d=d.replace("Rhb xa hb 100","Sh xa hb ctl 0 SD\nVc ctl 0 PWL(0 5 .7 5 .700001 0)\n.model SD SW(Ron=100 Roff=1e9 Vt=2.5 Vh=.1)")
    if not pings: d=d.replace("PULSE(0 3.3 0.25","PULSE(0 0 0.25")
    d=d.replace("let bd=","meas tran tw when vgs=1.0 fall=LAST\nmeas tran v0 find vgs at=.6999\nlet bd=")
    open('_o.cir','w').write(d); o=subprocess.run(['ngspice','-b','_o.cir'],capture_output=True,text=True).stdout
    print('pings' if pings else 'no pings',c,[l for l in o.splitlines() if l.startswith(('tw','v0'))])
