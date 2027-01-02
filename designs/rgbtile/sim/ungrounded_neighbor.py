"""ungrounded_neighbor.py: the missing case of slide_short.py. Live tile A's 20 V pin meets the GROUND block of a neighbor that has no other ground, while the neighbor's 20 V pin sits on A's ground (10 mm out of place).
'yank': the neighbor was lit and its side is still on: its supply is reversed through the converter's two internal diodes. 'wake': the neighbor is dark, its bus charged to 12 V through DETECT, its side off. tgap: seconds since A began to switch off. Generic models, needs ngspice."""
import subprocess, tempfile
def run(case,v=20,tgap=.007,n=1):
    gb = 6 if case=='yank' else 0
    c=f"""rev
I0 0 pb 1.95
D0 pb src DC
V0 src 0 {v}
C5 pb x 100u ic={v}
Re x 0 .34
Ra pb a 0.1
Ma ea ga a PM
Csa a ga 6u ic={6}
Cda ga ea 100n ic=-6
Rga a ga 5k
Sj ea gb c 0 SM
Rj gb 0 1e8
Mb eb gg b PM
Csb b gg 6u ic={gb}
Cdb gg eb 100n ic={-6 if gb else 0}
Rgb b gg 5k
Rcb eb k .09
Lcb k 0 40n
Rf b ci .3
C1 ci gb {6*n}u ic={v if gb else 12}
Dls gb sw DI
Dhs sw ci DI
Rb ci gb 110k
Vc c 0 PWL(0 0 {tgap} 0 {tgap+1e-6} 5)
.model DC D(N=.1)
.model DI D(Is=1e-9 N=1.2 Rs=.05)
.model SM SW(Ron=.05 Roff=1e8 Vt=2.5 Vh=.1)
.model PM VDMOS(pchan Vto=-1.6 Kp=60 Rd=6m Rs=2m Cgdmax=1.2n Cgdmin=.37n Cgs=3.2n Is=1e-10 Rb=5m)
.options method=gear reltol=1e-3
.tran 1u 60m 0 1u uic
.control
run
let vds=v(b)-v(eb)
let vbus=v(ci)-v(gb)
let ia=i(Lcb)
let idi=(v(gb)-v(sw))
meas tran vdsmax max vds from={tgap}
meas tran busmin min vbus from={tgap}
meas tran ipk min ia from={tgap}
meas tran ipk2 max ia from={tgap}
let pd=abs(ia)*abs(vbus)
meas tran e integ pd from={tgap} to=59m
.endc
.end
"""
    with tempfile.NamedTemporaryFile('w',suffix='.cir') as f: f.write(c); f.flush(); o=subprocess.run(['ngspice','-b',f.name],capture_output=True,text=True).stdout
    return {l.split()[0]:float(l.replace('=',' ').split()[1]) for l in o.splitlines() if '=' in l and l.split()[0] in('vdsmax','busmin','ipk','ipk2','e') and 'fail' not in l}
for case in('wake','yank'):
  for v in(20,23.7):
    for tg in(.001,.005,.010,.015): print(case,v,tg,run(case,v,tg))
