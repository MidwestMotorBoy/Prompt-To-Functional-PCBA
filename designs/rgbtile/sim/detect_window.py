"""detect_window.py: which contact on the DETECT block switches a side on? Steady state, needs ngspice.
Only the neighbour's HERE pin (27k to ground) may do it. GND must not (Q5k, the lock-out transistor, holds the gate off when the block is pulled too low),
nor an open or a live 20 V. A dead 20 V pin of a DARK tile is a known gap: behind its 470k sits the body diode of that tile's side transistor into empty capacitors and R1 + R2 (110k), and that can switch a side on (last line). Swept over supply, temperature, transistor gain and Vbe. Prints the worst gate drive in volts: the transistor (AONR21357-ES) needs 4.5 V to be fully on and starts to conduct at 1.0 V or more."""
import subprocess, tempfile, itertools, sys
from concurrent.futures import ThreadPoolExecutor
RG, RD, RH, RP, RA, RB, RBLEED = 33e3, 10e3, 27e3, 100e3, 3.9e3, 62e3, 470e3
def run(k):
    vb, t, beta, isf, load = k
    c = f"""window
V1 bus 0 {vb}
Rg bus g {RG}
Dg g n DS
Rp bus n {RP}
Qf bus n g QN
Rd n d {RD}
Ra bus x {RA}
Rb x d {RB}
Ql g x bus QP
{load}
.model DS D(Is=2.5n N=1.75 Rs=.6)
.model QN NPN(Bf={beta} Is={7e-15 * isf} Br=4)
.model QP PNP(Bf={beta} Is={7e-15 * isf} Br=4)
.options temp={t}
.op
.control
op
print v(bus)-v(g) v(bus)-v(d)
.endc
.end
"""
    with tempfile.NamedTemporaryFile("w", suffix=".cir") as f:
        f.write(c); f.flush(); o = subprocess.run(["ngspice", "-b", f.name], capture_output=True, text=True).stdout
    return [float(l.split("=")[1]) for l in o.splitlines() if l.startswith("v(bus)-v(")]
L = {"HERE pin": f"R1 d 0 {RH}", "HERE pin, 2k of dirt": f"R1 d 0 {RH + 2e3}", "GND pin": "R1 d 0 .1", "GND pin, 500 ohm of dirt": "R1 d 0 500", "dead 20 V pin, its bus live": f"R1 d 0 {RBLEED}", "open": "R1 d 0 1g", "live 20 V pin": "R1 d bus .1", "dead 20 V pin, dark tile": f"R1 d 0 {RBLEED}\nDb d nb DB\nR2 nb 0 110k\n.model DB D(Is=1e-10 Rs=.05)"}
if __name__ == "__main__":
    S = list(itertools.product((16, 20, 23.7), (0, 25, 60), (100, 300), (.3, 1, 3)))
    with ThreadPoolExecutor(8) as ex:
        for n, l in L.items():
            g = [r[0] for r in ex.map(run, [(*s, l) for s in S])]; print(f"{n:26} gate drive {min(g):5.2f} to {max(g):5.2f} V   {'ON' if min(g) > 3 else 'off' if max(g) < .8 else 'UNSURE'}")
