"""slide_short.py: a tile is dragged about 22 mm sideways so fast that its side has not switched off yet (it takes 0.1 to 0.26 s), and its live 20 V pin meets the neighbour's ground pin.
Worst place: the tile right beside the power board. Power board: 100 uF electrolytic behind a limiter (1.95 A, its highest). Each tile: about 6 uF left of C1's 10 uF behind its fuse; 'n' tiles hang on the same bus.
'both' = the neighbour is powered too and its own live pin meets this tile's ground pin at the same moment (its own supply). In this model the two shorts share only an ideal ground, so 'both' changes nothing; the harder case, a neighbor with no other ground, is ungrounded_neighbor.py. Generic P-channel model with the saturation current given. Needs ngspice."""
import subprocess, tempfile
from concurrent.futures import ThreadPoolExecutor
def group(g, n, isat, esr, rc, lc):
    kp = 2 * isat / (6 - 1.6) ** 2
    d = f"""I{g} 0 pb{g} 1.95
D{g} pb{g} cl{g} DC
Vcl{g} cl{g} 0 19.7
C5{g} pb{g} x{g} 100u ic=20
Re{g} x{g} 0 {esr}
C6{g} pb{g} 0 100n ic=20
Rh{g} pb{g} h{g} .165
Lh{g} h{g} bus{g} 40n
Vm{g} bus{g} s{g} 0
Mq{g} e{g} g{g} s{g} P{g}
Cs{g} bus{g} g{g} 6u ic=6
Cd{g} g{g} e{g} 100n ic=-6
Rg{g} bus{g} g{g} 33k
.model P{g} VDMOS(pchan Vto=-1.6 Kp={kp} Rd=6m Rs=2m Cgdmax=1.2n Cgdmin=.37n Cgs=3.2n Is=1e-10 Rb=5m)
Rw{g} e{g} k{g} {rc}
Lw{g} k{g} j{g} {lc}
Sx{g} j{g} 0 ctl 0 SM
"""
    for i in range(n):
        a = f"bus{g}" if i == 0 else f"t{g}{i}"
        if i: d += f"Rt{g}{i} bus{g} {a} .17\n"
        d += f"Rf{g}{i} {a} c{g}{i} .15\nCt{g}{i} c{g}{i} 0 6u ic=20\n"
    return d
def run(k):
    n, isat, esr, rc, lc, both = k
    t = "short\nVc ctl 0 PWL(0 0 10u 0 10.1u 5)\n.model DC D(N=.1)\n.model SM SW(Ron=.005 Roff=1e8 Vt=2.5 Vh=.1)\n" + group("a", n, isat, esr, rc, lc) + (group("b", n, isat, esr, rc, lc) if both else "")
    t += """.options method=gear reltol=1e-3
.tran .05u 3m 0 .05u uic
.control
run
let p=(v(busa)-v(ea))*i(Vma)
let i=i(Vma)
meas tran ipk max i
meas tran ppk max p
meas tran e100 integ p from=10u to=110u
meas tran eall integ p from=10u to=3m
meas tran end find i at=2.9m
.endc
.end
"""
    with tempfile.NamedTemporaryFile("w", suffix=".cir") as f:
        f.write(t); f.flush(); o = subprocess.run(["ngspice", "-b", f.name], capture_output=True, text=True).stdout
    return {l.split()[0]: float(l.replace("=", " ").split()[1]) for l in o.splitlines() if l.split()[:1] and l.split()[0] in ("ipk", "ppk", "e100", "eall", "end") and "=" in l and "fail" not in l}
if __name__ == "__main__":
    J = [(1, 100, .34, .09, 40e-9, 0), (1, 100, .34, .09, 40e-9, 1), (8, 100, .34, .09, 40e-9, 0), (24, 200, .34, .09, 40e-9, 0), (8, 200, .15, .05, 20e-9, 1), (8, 60, .15, .05, 20e-9, 1)]
    with ThreadPoolExecutor(6) as ex:
        for j, m in zip(J, ex.map(run, J)): print("tiles %d, FET saturates at %d A, ESR %.2f, contact %.2f ohm, both powered %d:" % (j[0], j[1], j[2], j[3], j[5]), {k: round(v * (1e3 if k[0] == "e" and k != "end" else 1), 2) for k, v in m.items()})
