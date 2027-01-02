"""hold_off.py: can the park with the charger hold its four side switches off with a fast train of dips on SAY (GPIO16)? ngspice, about 20 s.
One park with its four sides; the east side feeds a neighbor that takes 0.5 W. From 140 to 240 ms the module sends 40 us high, 160 us low. Printed per case:
ghold: gate drive while held (must stay under 0.5 V; the switches need 1 V or more), e1h: voltage at the side then, toff: when the switch let go, back: when the neighbor has power again.
With R15 1M (up to rev S) C15 stays charged between the pulses and the train dies out; with 10k (rev T) it holds. Simulated, not yet measured on a board."""
import subprocess, tempfile, re
from concurrent.futures import ThreadPoolExecutor
def mods(vt=-1.5,b=150,isf=1,**k):
    return f""".model DS D(Is=2.5n N=1.75 Rs=.6 Cjo=4p Tt=4n)
.model QN NPN(Bf={b} Is={7e-15*isf} Br=4 Cje=5p Cjc=4p Tf=.3n Tr=200n)
.model QP PNP(Bf={b} Is={7e-15*isf} Br=4 Cje=10p Cjc=5p Tf=.5n Tr=200n)
.model PM VDMOS(pchan Vto={vt} Kp=14 Rd=22m Rs=10m Cgdmax=400p Cgdmin=70p Cgs=500p Is=1e-11 N=1.1 Rb=20m)
.model SM SW(Ron=.05 Roff=1e9 Vt=2.5 Vh=.1)
.model SD SW(Ron=.1 Roff=1e9 Vt=2.5 Vh=.1)
"""
def side(p,bus,ping,heard,c41=6e-6,r15=None,lock=1,**k):
    return f"""Vm{p} {bus} s{p} 0
Mq{p} e{p} g{p} s{p} PM
R1{p} {bus} g{p} 33k
C1{p} {bus} g{p} {c41}
Qf{p} {bus} n{p} g{p} QN
Dg{p} g{p} n{p} DS
R4{p} {bus} n{p} 100k
R2{p} n{p} d{p} 10k
C2{p} g{p} e{p} 100n
R3{p} e{p} 0 470k
R5{p} h{p} t{p} 27k
R8{p} t{p} 0 4.7k
Qt{p} {heard} t{p} 0 QN
Dp{p} d{p} {ping} DS
Chh{p} d{p} 0 50p
"""+(f"Ql{p} g{p} x{p} {bus} QP\nR6{p} {bus} x{p} 3.9k\nR7{p} x{p} d{p} 62k\n" if lock else "")
def park(i,pin='0',P=1.0,cb=8e-6,r15='1meg',c15='10n',**k):
    s="".join(side(f"{i}{q}",f"b{i}",f"k{i}",f"o{i}{q}",**k)+f"Ru{i}{q} v3 o{i}{q} 50k\nCo{i}{q} o{i}{q} 0 20p\n" for q in 'NESW')
    return s+f"""Vp{i} gp{i} 0 {pin}
C15{i} gp{i} cb{i} {c15}
R14{i} cb{i} bq{i} 1k
R15{i} bq{i} 0 {r15}
Qk{i} k{i} bq{i} 0 QN
Cb{i} b{i} 0 {cb}
Rl{i} b{i} 0 110k
Bl{i} b{i} 0 I={P}/max(v(b{i}),8)*(0.5+0.5*tanh((v(b{i})-12.8)*5))
"""
def run(body,ctrl,opts="",tran=".tran 50u 1 0 50u uic",temp=25,**m):
    d="t\nVv3 v3 0 3.3\nVon on 0 5\n"+body+mods(**m)+f".options temp={temp} reltol=2e-3 method=gear itl4=100\n{tran}\n.control\nrun\n{ctrl}\n.endc\n.end\n"
    with tempfile.NamedTemporaryFile('w',suffix='.cir') as f:
        f.write(d);f.flush();o=subprocess.run(['ngspice','-b',f.name],capture_output=True,text=True,timeout=250)
    r={}
    for l in o.stdout.splitlines():
        q=re.match(r'\s*(\w+)\s+=\s+(\S+)',l)
        if q:
            try:r[q[1]]=float(q[2])
            except:pass
    if not r: r={'err':(o.stdout+o.stderr)[-600:]}
    return r
ctrl="""let g=v(b1)-v(g1E)
meas tran gon find g at=.139
meas tran toff when g=0.9 fall=LAST
meas tran ghold max g from=.19 to=.24
meas tran e1h max v(e1E) from=.19 to=.24
meas tran back when v(b2)=14 rise=LAST
meas tran fin find v(b2) at=.339
"""
def deck(r15,per,w,T,b,isf,v,hi,vt,cb,c41=6e-6):
    body=f"Vsrc b1 0 PWL(0 0 2m {v})\nVc1 c1 0 5\nVpp pp 0 PULSE(0 {hi} 0 1u 1u {w}u {per}u)\nVen en 0 PWL(0 0 .14 0 .140001 1 .24 1 .240001 0)\nBp1 gp1 0 V=v(pp)*v(en)\n"+park(1,r15=r15,c41=c41).replace("Vp1 gp1 0 0\n","").replace("Cb1 b1 0 8e-06\n","")
    body+="Sp e1E eb c1 0 SM\nDb eb b2 DBODY\n.model DBODY D(Is=1e-11 N=1.1)\nCb2 b2 0 8u\nBl2 b2 0 I=1/max(v(b2),8)*(0.5+0.5*tanh((v(b2)-12.8)*5))\nRl2 b2 0 100k\n"
    for q in 'NESW': body+=f"Ra{q} d1{q} tt{q} 27k\nRb{q} tt{q} 0 4.7k\nQz{q} oo{q} tt{q} 0 QN\nRz{q} v3 oo{q} 50k\n"
    return run(body,ctrl,tran=".tran 10u .34 0 4u",temp=T,b=b,isf=isf,vt=vt)

CASES = (("20 V, nominal parts", "10k", 25, 150, 1, 20, 3.3, -1.5), ("19 V, 15 C, weak transistors", "10k", 15, 100, 1, 19, 3.2, -1.0), ("21 V, 70 C, strong transistors", "10k", 70, 300, 3, 21, 3.4, -1.0), ("as up to rev S, R15 1M", "1meg", 25, 150, 1, 20, 3.3, -1.5))
if __name__ == "__main__":
    bad = 0
    with ThreadPoolExecutor(4) as ex:
        for c, r in zip(CASES, ex.map(lambda c: deck(c[1], 200, 40, *c[2:], None), CASES)):
            ok = "ghold" in r and (r["ghold"] < .5) == (c[1] == "10k") and r.get("fin", 0) > 15; bad += not ok
            print(f"{c[0]:32s} held gate {r.get('ghold', -1):.2f} V, off after {1e3*(r.get('toff', 0)-.14) if c[1]=='10k' else float('nan'):.0f} ms, neighbor afterwards {r.get('fin', -1):.1f} V", "as expected" if ok else f"NOT AS EXPECTED {r}")
    raise SystemExit(bad)
