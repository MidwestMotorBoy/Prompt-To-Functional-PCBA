"""Own netlist, 2 joined parks. A has all four side switches; each joined neighbor shows its listener on A's DETECT. A dips its four DETECT lines through one diode each and one NPN.
Listener: HERE-22k-base(4.7k to gnd) NPN, collector to GPIO (pull-up 30..100k). H-original listener: HERE-20k-tap-7.5k."""
import subprocess,tempfile
from concurrent.futures import ThreadPoolExecutor
def deck(vb=20,temp=25,beta=150,isf=1,n=4,cgs=6e-6,pin='PULSE(0 3.3 .4 1u 1u 20u 30m)',dur=.1,rpu=50e3,rpd=1e6,cb=10e-9,rb=4.7e3,listen='npn',ru=22e3,rl=4.7e3,ch=300e-12,here1='',vtp=-1.6,tol=1,v3=3.3,dbp=0,extra='',meas='',busx='',dsend=1):
    s=f"""x
Vb bus 0 {busx or vb}
V3 v3 0 {v3}
Vp pin 0 {pin}
Cbp pin cb1 {cb}
Rbp cb1 bp {rb}
Rpd bp 0 {rpd}
Qp kk bp 0 QN
{'Dbp 0 bp DS' if dbp else ''}
"""
    for p in range(1,5):
        s+=f"""Rg{p} bus g{p} 33k
Cg{p} bus g{p} {cgs}
Cm{p} g{p} e{p} 100n
Dg{p} g{p} n{p} DS
Rp{p} bus n{p} 100k
Qf{p} bus n{p} g{p} QN
Rd{p} n{p} d{p} 10k
Ra{p} bus x{p} 3.9k
Rb{p} x{p} d{p} 62k
Ql{p} g{p} x{p} bus QP
Mq{p} e{p} g{p} bus PM
Rbl{p} e{p} 0 470k
Ce{p} e{p} 0 20u
Re{p} e{p} 0 400
Ch{p} d{p} 0 {ch}
Dp{p} d{p} kk DS
"""
        if p<=n:
            s+=f"Rc{p} d{p} h{p} 100\n" if not(p==1 and here1) else here1+"\n"
            if listen=='npn': s+=f"Ru{p} h{p} t{p} {ru*tol}\nRl{p} t{p} 0 {rl*tol}\nQt{p} o{p} t{p} 0 QN\nRo{p} v3 o{p} {rpu}\nCo{p} o{p} 0 20p\n"
            else: s+=f"Ru{p} h{p} o{p} 20k\nRl{p} o{p} 0 7.5k\nCo{p} o{p} 0 20p\n"
    return s+f"""{extra}
.model DS D(Is=2.5n N=1.75 Rs=.6 Cjo=4p Tt=4n)
.model QN NPN(Bf={beta} Is={7e-15*isf} Br=4 Cje=5p Cjc=4p Tf=.3n Tr=200n Ise={2e-15*isf} Ne=1.5)
.model QP PNP(Bf={beta} Is={7e-15*isf} Br=4 Cje=10p Cjc=5p Tf=.5n Tr=200n)
.model PM VDMOS(pchan Vto={vtp} Kp=60 Rd=6m Rs=2m Cgdmax=1.2n Cgdmin=.37n Cgs=3.2n Is=1e-10 Rb=5m)
.options temp={temp} method=gear reltol=1e-3
.tran 20u {.4+dur} 0 10u
.control
run
let vg=v(bus)-v(g1)
let vds=v(bus)-v(e1)
meas tran vg0 find vg at=.399
meas tran vg1 min vg from=.4
meas tran vge find vg at={.4+dur-1e-4}
meas tran d0 find v(d1) at=.399
meas tran dmin min v(d1) from=.4
meas tran o0 find v(o1) at=.399
meas tran omax max v(o1) from=.4
meas tran omin min v(o1) from=.4
meas tran drop max vds from=.4
meas tran wid trig v(o1) val={.75*v3} rise=1 targ v(o1) val={.25*v3} fall=LAST
{meas}
.endc
.end"""
K=('vg0','vg1','vge','d0','dmin','o0','omax','omin','drop','wid','off','hmax','iin')
def run(**k):
    with tempfile.NamedTemporaryFile('w',suffix='.cir') as f:
        f.write(deck(**k)); f.flush(); o=subprocess.run(['ngspice','-b',f.name],capture_output=True,text=True,timeout=100).stdout
    r={}
    for l in o.splitlines():
        a=l.split('=')
        if len(a)>1 and a[0].strip() in K:
            try: r[a[0].strip()]=round(float(a[1].split()[0]),7 if a[0].strip() in('wid','off','iin') else 3)
            except: pass
    return r
def many(C):
    with ThreadPoolExecutor(8) as e:
        for (k,_),r in zip(C.items(),e.map(lambda k:run(**k),C.values())): print(f'{k:34}',r,flush=True)
if __name__=='__main__':
    one='PULSE(0 3.3 .4 1u 1u 20u 1)'
    many({'nominal 1 ping':dict(pin=one),'1 side joined':dict(pin=one,n=1),'pings/30ms':dict(dur=.6),
    'stuck high':dict(pin='PULSE(0 3.3 .4 1u 1u 1 2)'),
    **{f'toggle {f}Hz':dict(pin=f'PULSE(0 3.3 .4 .1u .1u {.5/f} {1/f})',dur=.25) for f in(200,1000,10000,50000)},
    **{f'H-orig clamp+10k toggle {f}':dict(pin=f'PULSE(0 3.3 .4 .1u .1u {.5/f} {1/f})',dur=.25,rpd=1e4,dbp=1) for f in(200,1000,10000)}})
