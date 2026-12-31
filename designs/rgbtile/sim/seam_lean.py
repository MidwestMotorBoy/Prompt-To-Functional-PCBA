"""seam_lean.py: the low-cost side switch, one P-channel transistor per side. DETECT is a neighbour's ground pin that pulls the gate down through Rd (10k here plus 27k over there);
Rg holds it off; the NPN follower Qf, with Rp from the bus to its base and the diode Dg beside it, empties Cgs within milliseconds once DETECT opens (added for the square tile, whose pins can be dragged onto each other); Cgs keeps it off while the 15 V rail rises; Cgd limits how fast the edge rises, so a dark tile does not trip the power board.
Cgs is a 10 uF 25 V part, about 6 uF left at 7.5 V bias (assumed). Ql locks the side off when DETECT is pulled too hard, as by a ground pin (detect_window.py). Side A is powered, side B is dark. Generic transistor models. Needs ngspice. 'under 1 A' is the time until the gate is so low that even the lowest-threshold part passes less than about 1 A into a short. Times in the table are from the first touch or from pulling away."""
import subprocess, tempfile, sys
from concurrent.futures import ThreadPoolExecutor
RG, RD, RH, RP, CGS, CGD, RB = 33e3, 10e3, 27e3, 100e3, 6e-6, 100e-9, 470e3      # RD on this tile, RH at the neighbour
def deck(vb=15, vtp=-.9, cload=32, iload=.27, off=.9, up=.015, bounce=1, cgs=CGS, cgd=CGD, rg=RG, rd=RD, rh=RH, rp=RP, beta=100):
    pw = "0 0 .2 0 .20001 5 " + (".202 5 .20201 0 .207 0 .20701 5 .212 5 .21201 0 .215 0 .21501 5 " if bounce else "") + f"{off} 5 {off + 1e-5} 0"
    sw = lambda p: f"""Vm{p} bus{p} s{p} 0
Mq{p} e{p} g{p} s{p} PM
Rg{p} bus{p} g{p} {rg}
Dg{p} g{p} d{p} DS
Rd{p} d{p} c{p} {rd}
Rh{p} c{p} det{p} {rh}
Rp{p} bus{p} d{p} {rp}
Qf{p} bus{p} d{p} g{p} QN
Ry{p} bus{p} x{p} 4.7k
Rz{p} x{p} c{p} 62k
Ql{p} g{p} x{p} bus{p} QP
Cs{p} bus{p} g{p} {cgs}
Cd{p} g{p} e{p} {cgd}
Rb{p} e{p} 0 {RB}
"""
    return f"""lean seam
V1 src 0 PWL(0 0 {up} {vb})
R0 src busa .05
C0 busa 0 100u
{sw('a')}{sw('b')}Vc ctl 0 PWL({pw})
Sp ea eb ctl 0 SM
Sa deta 0 ctl 0 SD
Sb detb 0 ctl 0 SD
CL busb 0 {cload}u
RL busb 0 1meg
BL busb 0 I={iload}*{vb}/max(v(busb),9)*(0.5+0.5*tanh((v(busb)-10)*5))
.model SM SW(Ron=.045 Roff=1e8 Vt=2.5 Vh=.1)
.model SD SW(Ron=.1 Roff=1e8 Vt=2.5 Vh=.1)
.model QN NPN(Bf={beta} Is=7e-15 Br=4 Cje=5p Cjc=4p Tf=.3n)
.model DS D(Is=2.5n N=1.75 Rs=.6 Cjo=4p)
.model QP PNP(Bf={beta} Is=7e-15 Br=4 Cje=10p Cjc=5p Tf=.5n)
.model PM VDMOS(pchan Vto={vtp} Kp=12 Rd=35m Rs=8m Cgdmax=250p Cgdmin=55p Cgs=600p Is=1e-10 Rb=5m)
.options reltol=1e-3 method=gear
.tran 100u {off + 1.0} 0 50u uic
.control
run
let is=i(Vma)
let pq=(v(busa)-v(ea))*i(Vma)
let vgs=v(ga)-v(busa)
meas tran glitch max v(ea) from=0 to=.199
meas tran ton when v(busb)=10 rise=1
meas tran ipk max is from=.19 to={off - .01}
meas tran ppk max pq from=.19 to={off - .01}
meas tran eq integ pq from=.19 to={off - .01}
meas tran gon find vgs at={off - .01}
meas tran offt when v(ea)=2 fall=LAST
let vr=v(ga)-v(da)
meas tran vrev max vr
meas tran weak when vgs=-.9 rise=LAST
meas tran vend find v(busb) at={off - .01}
.endc
.end
"""
def run(kw):
    with tempfile.NamedTemporaryFile("w", suffix=".cir") as f:
        f.write(deck(**kw)); f.flush(); o = subprocess.run(["ngspice", "-b", f.name], capture_output=True, text=True).stdout
    m = {}
    for l in o.splitlines():
        p = l.replace("=", " ").split()
        if len(p) > 1 and p[0] in ("glitch", "ton", "ipk", "ppk", "eq", "gon", "offt", "vend", "vrev", "weak"):
            try: m[p[0]] = float(p[1])
            except ValueError: m[p[0]] = None
    return m
C = {"nominal": {}, "Cgs at 10 uF": dict(cgs=10e-6), "Cgs at 4 uF, low threshold": dict(cgs=4e-6, vtp=-.5), "low threshold": dict(vtp=-.5), "high threshold": dict(vtp=-1.3), "17.4 V, low threshold": dict(vb=17.4, vtp=-.5), "power on fast, 2 ms": dict(up=.002, vtp=-.5), "ten dark tiles at once": dict(cload=320, iload=2.7), "ten dark, low threshold": dict(cload=320, iload=2.7, vtp=-.5), "13.2 V, high threshold": dict(vb=13.2, vtp=-1.3), "gain 60, low threshold": dict(beta=60, vtp=-.5), "gain 60, Cgs at 10 uF": dict(beta=60, cgs=10e-6, vtp=-.5)}
if __name__ == "__main__":
    print(f"{'case':26}{'open pin peak V':>16}{'on after ms':>13}{'peak A':>8}{'peak W':>8}{'energy mJ':>11}{'gate V':>8}{'dead after ms':>15}{'Qf base V':>11}{'under 1 A ms':>14}")
    with ThreadPoolExecutor(8) as ex: R = list(ex.map(run, C.values()))
    for (n, k), m in zip(C.items(), R):
        g = lambda x, s=1, o=0: "-" if m.get(x) is None else f"{(m[x] - o) * s:.2f}"
        print(f"{n:26}{g('glitch'):>16}{g('ton', 1e3, .2):>13}{g('ipk'):>8}{g('ppk'):>8}{g('eq', 1e3):>11}{g('gon'):>8}{g('offt', 1e3, .9):>15}{g('vrev'):>11}{g('weak', 1e3, .9):>14}")
