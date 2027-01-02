"""map_link.py: the circuit that lets every park hear its neighbors' numbers through the contacts (rgbtile rev N). Needs ngspice, about a minute.
Park A has four switched sides, each with a neighbor's listener (HERE - 27k - base of an NPN, 4.7k to ground) on its DETECT pad. A rising edge on A's GPIO16 dips all four DETECT lines through 1N4148WS and one NPN.
Checks: every neighbor sees the dip, the sides stay on, they still open fast, no wrong contact hurts the module, and the 22k on the power board reads as a neighbor. Generic transistors; nothing here has been measured."""
import subprocess,tempfile
from concurrent.futures import ThreadPoolExecutor
def deck(vb=20,temp=25,beta=150,isf=1,n=4,cgs=6e-6,pin='PULSE(0 3.3 .4 1u 1u 20u 30m)',dur=.1,rpu=50e3,rpd=1e6,cb=10e-9,rb=1e3,listen='npn',ru=27e3,rl=4.7e3,ch=300e-12,here1='',vtp=-1.6,tol=1,v3=3.3,dbp=0,extra='',meas='',busx='',dsend=1):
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
if __name__ == "__main__":
    import sys; bad = []
    def check(name, ok, txt): print("ok  " if ok else "FAIL", name, txt); bad.extend([] if ok else [name])
    one = "PULSE(0 %g .4 1u 1u 20u 1)"; worst = dict(vb=18, temp=60, beta=300, isf=3, cgs=4e-6, vtp=-2.5, tol=1.01)
    C = [dict(pin=one % hi, vb=vb, temp=t, beta=b, isf=i, n=n, cgs=cg, rpu=rp, tol=tl, ch=ch, vtp=-2.5 if cg < 5e-6 else -1.6, dur=.03) for vb in (18, 21) for t in (0, 60) for b, i in ((60, .3), (300, 3)) for n in (1, 4)
         for hi, cg, rp, ch in ((2.64, 1e-5, 30e3, 1e-9), (3.4, 4e-6, 1e5, 1e-10), (2.64, 4e-6, 1e5, 1e-9)) for tl in (.95, 1.05)]
    m = "meas tran off when vg=1.0 fall=1"; cut = ".model S2 SW(Ron=100 Roff=1e9 Vt=2.5 Vh=.1)\nVs2 cx 0 PULSE(5 0 .4 .1u .1u 1 2)\nSx d1 h1 cx 0 S2"
    J = {"frames, 40 ms": dict(pin="PULSE(0 3.3 .4 1u 1u 20u 40m)", dur=.9, **worst), "stuck high": dict(pin="PULSE(0 3.3 .4 1u 1u 1 2)"), "pulled while talking": dict(here1=cut, meas=m, pin="PULSE(0 3.3 .3 1u 1u 20u 40m)"),
         "HERE on 21 V": dict(pin="0", here1="Vx h1 0 21", vb=21, meas="meas tran hmax max v(t1) from=.001"), "listener dark": dict(pin="0", v3=1e-4), "power board 22k": dict(pin="0", here1="Rx bus h1 22k"), "power board 22k, cold, weak": dict(pin="0", here1="Rx bus h1 22k", vb=18, temp=0, beta=60, isf=.3, rpu=30e3, tol=1.05)}
    with ThreadPoolExecutor(8) as e: R = list(e.map(lambda k: run(**k), C + list(J.values())))
    Q = dict(zip(J, R[len(C):])); R = R[:len(C)]; lo = lambda k: min(r.get(k, -9) for r in R); hi = lambda k: max(r.get(k, 99) for r in R); print(len(R), "corners")
    check("every ping reaches the neighbor's input", lo("omax") > 2.48, f"peak at least {lo('omax')} V (high from 2.48 V), {lo('wid') * 1e6:.0f} to {hi('wid') * 1e6:.0f} us long")
    check("quiet input is low", hi("o0") < .5, f"at most {hi('o0')} V (low below 0.83 V)"); check("sides stay on", lo("vg1") > 4.5, f"gate drive at least {lo('vg1')} V")
    q = Q["frames, 40 ms"]; check("a frame does not wear the gate down", q["vg1"] > 4.5, f"{q['vg1']} V in the worst corner"); check("a stuck pin does not switch sides off", Q["stuck high"]["vge"] > 5.5, f"{Q['stuck high']['vge']} V")
    check("side opens fast while talking", Q["pulled while talking"].get("off", 1) - .4 < .02, f"{(Q['pulled while talking'].get('off', 1) - .4) * 1e3:.1f} ms after the HERE pin leaves")
    check("20 V on the HERE pin is harmless", Q["HERE on 21 V"]["hmax"] < 1, f"{Q['HERE on 21 V']['hmax']} V at the transistor's base"); check("a dark neighbor still opens our side", Q["listener dark"]["vg0"] > 5.5, f"{Q['listener dark']['vg0']} V")
    for n in ("power board 22k", "power board 22k, cold, weak"): check(n + " reads as a live neighbor", Q[n]["o0"] < .5, f"{Q[n]['o0']} V")
    sys.exit(len(bad))
