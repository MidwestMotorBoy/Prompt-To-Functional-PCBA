"""shift_block.py: two tiles pushed together one contact out of place (+5 mm): does the live side stay off? Compares the circuit as built with one that adds, on every side, a second
AO3401A (Qb, source at the contact) so a dark tile's 15 V pin leads nowhere, a diode in the DETECT line and Qb's own gate parts. Needs ngspice. Generic models. Prints volts.
At +5 mm: A's DETECT block sits on B's 15 V pin, A's 15 V pin on B's DETECT block, each HERE pin on the other's GND block. 'gnd': the tiles also share ground (through a third tile). 'touch': the live 15 V pin also touches the neighbour's ground block (a broken bump).
'new': the order HERE, GND, 15 V instead of GND, HERE, 15 V. Rejected: at +5 mm a 15 V pin meets the neighbour's ground block with no other ground joined, which can turn a dark tile's supply backwards.
Second transistor: gate drive stays under about 1.0 V in the worst corner (bleed 1M to 10M tried), but an AO3401A may start at 0.5 V, so it helps and does not prove 'off'. Not added; the printed bumps close the case."""
import subprocess, tempfile, itertools, sys
from concurrent.futures import ThreadPoolExecutor
def tile(p, fix, vtp, beta, RE, RGB, RGS):
    return f"""Mq{p} m{p} g{p} bus{p} PM
Rg{p} bus{p} g{p} 33k
Cs{p} bus{p} g{p} 6u
Cd{p} g{p} e{p} 100n
Dg{p} g{p} n{p} DS
Rp{p} bus{p} n{p} 100k
Qf{p} bus{p} n{p} g{p} QN
Rd{p} n{p} k{p} 10k
Ry{p} bus{p} x{p} 4.7k
Rz{p} x{p} k{p} 62k
Ql{p} g{p} x{p} bus{p} QP
Re{p} e{p} gnd{p} {RE if fix else 470e3}
Rh{p} here{p} gnd{p} 27k
""" + (f"""Mb{p} m{p} gb{p} e{p} PM
Rb{p} e{p} gb{p} {RGB}
Rs{p} gb{p} q{p} {RGS}
Db{p} q{p} d{p} DS
Dk{p} k{p} d{p} DS
""" if fix else f"Vm{p} m{p} e{p} 0\nVk{p} k{p} d{p} 0\n")
def run(k):
    case, fix, vb, vtp, beta, t, RE, RGB, RGS = k
    J = {"aligned": "Sh1 da hereb c 0 S\nSh2 db herea c 0 S\nSe ea eb c 0 S\nSg gnda gndb c 0 S", "shifted": "S1 da eb c 0 S\nS2 ea db c 0 S\nS3 herea gndb c 0 S\nS4 hereb gnda c 0 S", "touch": "S1 da eb c 0 S\nS2 ea db c 0 S\nS3 herea gndb c 0 S\nS4 hereb gnda c 0 S\nS5 ea gndb c 0 S\nS6 eb gnda c 0 S",
        "gndpin": "S1 da gndb c 0 S\nS2 gnda db c 0 S\nRgg gnda gndb .1",
        "new+5": "S1 da gndb c 0 S\nS2 db gnda c 0 S\nS3 ea gndb c 0 S\nS4 eb gnda c 0 S", "new+10": "S1 da eb c 0 S\nS2 ea db c 0 S", "new-5": "S1 herea gndb c 0 S\nS2 hereb gnda c 0 S\nS3 gnda eb c 0 S\nS4 gndb ea c 0 S", "new-10": "S1 herea eb c 0 S\nS2 hereb ea c 0 S"}
    j = J[case.split(",")[0]] + ("\nRgg gnda gndb .1" if "gnd" in case.split(",")[1:] else "\nRfl gnda gndb 1e8")
    c = f"""shift
V1 busa 0 PWL(0 0 10m {vb})
Vg gnda 0 0
{tile('a', fix, vtp, beta, RE, RGB, RGS)}{tile('b', fix, vtp, beta, RE, RGB, RGS)}
CL busb gndb 7u
RL busb gndb 113k
BL busb gndb I=0.25*0.5*(1+tanh((v(busb,gndb)-10)*5))*{vb}/max(v(busb,gndb),9)
{j}
Vc c 0 PWL(0 0 .5 0 .50001 5)
.model S SW(Ron=.05 Roff=1e9 Vt=2.5 Vh=.1)
.model QN NPN(Bf={beta} Is=7e-15 Br=4 Cje=5p Cjc=4p)
.model QP PNP(Bf={beta} Is=7e-15 Br=4 Cje=10p Cjc=5p)
.model DS D(Is=2.5n N=1.75 Rs=.6 Cjo=4p)
.model PM VDMOS(pchan Vto={vtp} Kp=12 Rd=35m Rs=8m Cgdmax=250p Cgdmin=55p Cgs=600p Is=1e-10 Rb=5m)
.options reltol=1e-3 method=gear temp={t} rshunt=1e10 gmin=1e-11 cshunt=1e-12
.tran 1m 4 0 1m
.control
run
let vgs=v(busa)-v(ga)
let ish=abs(i(V1))
let vbb=v(busb)-v(gndb)
meas tran epk max v(ea) from=.501 to=4
meas tran eend avg v(ea) from=3.8 to=4
meas tran bend avg vbb from=3.8 to=4
meas tran vg max vgs from=.501 to=4
meas tran ia avg ish from=3.8 to=4
meas tran vlo min vbb from=.501 to=4
.endc
.end
"""
    with tempfile.NamedTemporaryFile("w", suffix=".cir") as f:
        f.write(c); f.flush(); o = subprocess.run(["ngspice", "-b", f.name], capture_output=True, text=True, timeout=300).stdout
    r = {}
    for l in o.splitlines():
        p = l.replace("=", " ").split()
        if len(p) > 1 and p[0] in ("epk", "eend", "bend", "vg", "ia", "vlo"):
            try: r[p[0]] = float(p[1])
            except ValueError: pass
    return r
if __name__ == "__main__":
    full = len(sys.argv) > 1; S = list(itertools.product((13.2, 17.4), (-.5, -1.3), (100, 300), (0, 60))) if full else [(15, -.9, 200, 25)]
    V = (1e6, 33e3, 3.3e3)
    for fix in (0, 1) if len(sys.argv) < 3 else (0,):
        for case in ("aligned", "shifted", "shifted,gnd", "gndpin") + (() if fix else ("touch", "new+5", "new+10", "new+10,gnd", "new-5", "new-10")):
            with ThreadPoolExecutor(4) as ex: q = [r for r in ex.map(run, [(case, fix, vb, vt, be, t, *V) for vb, vt, be, t in S])]
            ok = [r for r in q if len(r) == 6]; m = lambda k, f: f(r[k] for r in ok)
            print("second transistor" if fix else "as built         ", f"{case:12}", f"{len(ok)}/{len(q)} runs | live 15 V pin, peak {m('epk', min):5.1f}..{m('epk', max):5.1f}, at the end {m('eend', min):5.1f}..{m('eend', max):5.1f} | dark tile's bus at the end {m('bend', min):5.1f}..{m('bend', max):5.1f} | gate drive {m('vg', min):4.1f}..{m('vg', max):4.1f} | supply current at the end up to {1e3 * m('ia', max):.2f} mA | lowest bus on the dark tile {m('vlo', min):.1f}" if ok else "no result", flush=True)
