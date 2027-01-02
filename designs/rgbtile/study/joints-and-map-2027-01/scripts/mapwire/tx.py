"""One park receiving: 4 sides, n joined. Side 1's neighbour sends. Reports DETECT levels, gate shift, base/collector, pulse count."""
import subprocess,tempfile,itertools,sys
from concurrent.futures import ThreadPoolExecutor
def net(vb=20,t=25,beta=100,isf=1,n=4,rt=4.7e3,ct=10e-9,cr=1e-9,rbias=1e6,rpu=50e3,hi=3.2,v3=3.3,f=500,dur=.3,cgs=6e-6,rf=1,ripple=0,fr=1000,quiet=0,send='sq',rs=1,extra='',pr='',tstart=.5,cb=10e-12,tol=1):
    s=f"""x
V1 bus 0 DC {vb} {'PULSE(%g %g %g 50u 50u %g %g)'%(vb,vb-ripple,tstart,.5/fr,1/fr) if ripple else ''}
V3 v3 0 {v3}
"""
    per=1/f
    s+=f"Vp pin 0 {'PULSE(0 %g %g 1u 1u %g %g)'%(hi,tstart,per/2,per) if send=='sq' else send}\n"
    for p in range(1,5):
        s+=f"""Rg{p} bus g{p} 33k
Cg{p} bus g{p} {cgs}
Cm{p} g{p} bus 100n
Dg{p} g{p} n{p} DS
Rp{p} bus n{p} 100k
Qf{p} bus n{p} g{p} QN
Rd{p} n{p} d{p} 10k
Ra{p} bus x{p} 3.9k
Rb{p} x{p} d{p} 62k
Ql{p} g{p} x{p} bus QP
Cr{p} d{p} s{p} {cr}
Rs{p} s{p} b {rs}
"""
        if p<=n: s+=f"Rh{p} d{p} 0 {27e3*tol}\nCt{p} d{p} q{p} {ct}\nRt{p} q{p} {'pin' if p==1 and not quiet else '0'} {rt}\n"
    s+=f"""Rbi v3 b {rbias}
Rser b bb 470
Qs c bb 0 QN
Cb b 0 {cb}
Rpu v3 c {rpu}
Cc c 0 15p
{extra}
.model DS D(Is=2.5n N=1.75 Rs=.6 Cjo=4p)
.model QN NPN(Bf={beta} Is={7e-15*isf} Br=4 Cje=5p Cjc=4p Tf=.3n Ise={2e-15*isf} Ne=1.5)
.model QP PNP(Bf={beta} Is={7e-15*isf} Br=4 Cje=10p Cjc=5p Tf=.5n)
.options temp={t} reltol=1e-3
.tran 20u {tstart+dur} {tstart-.01} 5u
.control
run
let vg=v(bus)-v(g1)
let cnt=v(c)
meas tran d0 find v(d1) at={tstart-.001}
meas tran dmax max v(d1) from={tstart}
meas tran dmin min v(d1) from={tstart}
meas tran vg0 find vg at={tstart-.001}
meas tran vg1 min vg from={tstart}
meas tran c0 find v(c) at={tstart-.001}
meas tran cmax max v(c) from={tstart+.02}
meas tran cmin min v(c) from={tstart+.02}
meas tran bmin min v(b) from={tstart}
meas tran wid trig v(c) val=2.475 rise=5 targ v(c) val=0.83 fall=5
meas tran lk0 find v(x1) at={tstart-.001}
meas tran r5 when v(c)=2.475 rise=5
meas tran r15 when v(c)=2.475 rise=15
{pr}
.endc
.end"""
    return s
def run(**k):
    with tempfile.NamedTemporaryFile('w',suffix='.cir') as f:
        f.write(net(**k)); f.flush(); o=subprocess.run(['ngspice','-b',f.name],capture_output=True,text=True)
    r={}
    for l in o.stdout.splitlines():
        a=l.split('=')
        if len(a)>1:
            try: r[a[0].strip()]=float(a[1].split()[0])
            except: pass
    return r
if __name__=='__main__':
    for kw in [dict(),dict(n=1),dict(rt=10e3),dict(rt=2.2e3),dict(ct=4.7e-9),dict(f=1000),dict(rs=47e3),dict(rt=15e3)]:
        print(kw,{a:round(b,7 if a=='wid' else 3) for a,b in run(**kw).items()})
