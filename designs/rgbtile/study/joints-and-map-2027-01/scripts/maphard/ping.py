"""Seam with both sides: A pulls its own DETECT blocks low through a diode + one NPN; B reads the tap on its HERE resistor (20k + 7.5k). ngspice."""
import subprocess,itertools,sys
from concurrent.futures import ThreadPoolExecutor
def deck(vb=20,temp=25,beta=100,w=30e-6,per=10e-3,cgs=6e-6,vtp=-1.6,rt=20e3,rb=7.5e3,cc=300e-12,openside=0,stuck=0,tol=0,drop=0,n=40):
    t0=.25; T=t0+n*per+.15
    k=1+tol
    def side(p,bus,e): return f"""Rg{p} {bus} g{p} 33k
Dg{p} g{p} d{p} DS
Rd{p} d{p} x{p} 10k
Rp{p} {bus} d{p} 100k
Qf{p} {bus} d{p} g{p} QN
Ry{p} {bus} l{p} 3.9k
Rz{p} l{p} x{p} 62k
Ql{p} g{p} l{p} {bus} QP
Cs{p} {bus} g{p} {cgs}
Cd{p} g{p} {e} 100n
Mq{p} {e} g{p} {bus} PM
Rbl{p} {e} 0 470k
"""
    drv=f"Vp p 0 {'3.3' if stuck else f'PULSE(0 3.3 {t0} 1u 1u {w} {per})'}"
    return f"""x
V1 src 0 {vb}
Ra src ba .05
{side('a','ba','ea')}{side('b','bb','eb')}
Rj ea eb {'1g' if openside else '.045'}
Ca ba 0 20u
Cb bb 0 39u
RB2 bb 0 {1e6 if openside else 285}
{'Rbb bb 0 1k' if openside else ''}
* A's HERE on B's DETECT; B's HERE on A's DETECT
Rha ha 0 {27.5e3*k}
Rca ha xb {'1g' if openside else '100'}
Rhb xa hb {'1g' if openside else '100'}
Rt hb tap {rt*(1+tol)}
Rbo tap 0 {rb*(1-tol)}
Cx xa 0 {cc}
Ctap tap 0 20p
Dp xa kk DS
Qp kk bp 0 QN
Cbp p cb 10n
Rbp cb bp 4.7k
Rpd bp 0 10k
Dbp 0 bp DS
{drv}
.model QN NPN(Bf={beta} Is=7e-15 Br=4 Cje=5p Cjc=4p Tf=.3n)
.model DS D(Is=2.5n N=1.75 Rs=.6 Cjo=4p)
.model QP PNP(Bf={beta} Is=7e-15 Br=4 Cje=10p Cjc=5p Tf=.5n)
.model PM VDMOS(pchan Vto={vtp} Kp=60 Rd=6m Rs=2m Cgdmax=1.2n Cgdmin=.37n Cgs=3.2n Is=1e-10 Rb=5m)
.options temp={temp} method=gear reltol=1e-3
.ic v(ba)={vb} v(bb)=0
.tran 20u {T} 0 10u
.control
run
let vgs=v(ba)-v(ga)
let bd=v(ba)-v(bb)
meas tran det0 find v(xa) at={t0-1e-4}
meas tran hi find v(tap) at={t0-1e-4}
meas tran lo min v(tap) from={t0} to={t0+w}
meas tran back find v(tap) at={t0+w+150e-6}
meas tran dcur find v(xb) at={t0-1e-4}
meas tran vg0 find vgs at={t0-1e-4}
meas tran vg1 min vgs from={t0} to={t0+n*per}
meas tran vgend find vgs at={T-1e-4}
meas tran drop max bd from={t0-.01} to={t0+n*per}
meas tran ea max v(ea) from=.1 to={T-1e-4}
.endc
.end
"""
def run(kw):
    f=f"/tmp/con/maphard/_{abs(hash(str(kw)))}.cir"; open(f,'w').write(deck(**kw))
    o=subprocess.run(['ngspice','-b',f],capture_output=True,text=True).stdout
    import os; os.remove(f); m={}
    for l in o.splitlines():
        p=l.replace('=',' ').split()
        if len(p)>1 and p[0] in('det0','hi','lo','back','dcur','vg0','vg1','vgend','drop','ea'):
            try:m[p[0]]=round(float(p[1]),3)
            except:m[p[0]]=None
    return m
C={'30us/10ms':{},'30us/5ms':dict(per=5e-3,n=80),'30us/2ms':dict(per=2e-3,n=150),'100us/10ms':dict(w=1e-4),'19 V, tap low':dict(vb=19,tol=.01),'21 V, tap high':dict(vb=21,tol=-.01),
'4uF,high Vt,60C,b300,19V':dict(cgs=4e-6,vtp=-2.5,temp=60,beta=300,vb=19),'same 5ms':dict(cgs=4e-6,vtp=-2.5,temp=60,beta=300,vb=19,per=5e-3,n=80),'1nF contact':dict(cc=1e-9),'open side':dict(openside=1),'GPIO stuck high':dict(stuck=1),'GPIO goes high & stays':dict(w=.3,per=1,n=1)}
if __name__=="__main__":
  with ThreadPoolExecutor(4) as e:
      for k,m in zip(C,e.map(run,C.values())): print(f'{k:26}',m)
