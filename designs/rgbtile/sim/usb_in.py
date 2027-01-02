"""usb_in.py: the switch behind the USB-C socket (Q6, Q7, D3, R20 to R23), which takes the place of a Schottky diode because that one alone makes 0.2 to 0.5 W in the warmest park.
VBUS -> Q6 (P-FET, drain at VBUS, source at 20V). D3 and Q7 compare the two: Q7 pulls the gate up to 20V unless VBUS is higher; R23 tilts the comparison by about 75 mV, so that no mix of parts can leave it on by itself (without R23 one corner latches on). Worst corners of Q7's and D3's voltage, Q6's threshold, 25 and 70 C. Generic models.
Checks: drop and heat while feeding 0.06 to 1.5 A; what an unused socket gets; what flows out of a socket with a weaker second charger in it; whether a pulled charger leaves its socket dead while another feeds the set; gate voltage."""
import subprocess, itertools, tempfile, os, re
def run(body, temp, iq, idi, vth):
    net = f"""* x
.model PF VDMOS(pchan vto={-vth} kp=14 rd=25m rs=8m is=1e-12 rb=20m cgs=.6n cgdmin=40p cgdmax=.3n a=1 cjo=.1n)
.model QP PNP(is={iq} bf=150 nf=1 vaf=60 br=4 rb=20 bv=6)
.model DI D(is={idi} n=1.85 rs=.6 bv=80 ibv=5u)
M6 vbus gate bus PF
Q7 gate node bus QP
R23 vbus an 100
D3 an node DI
R20 node 0 27k
R22 bus gate 100k
R21 gate 0 220k
{body}
.options temp={temp} gmin=1e-13
.control
op
print v(vbus) v(bus) v(gate) i(vx)
quit
.endc
.end"""
    f = tempfile.NamedTemporaryFile("w", suffix=".cir", delete=False); f.write(net); f.close(); o = subprocess.run(["ngspice", "-b", f.name], capture_output=True, text=True).stdout; os.unlink(f.name)
    g = dict(re.findall(r"^(\S+) = (\S+)", o, re.M)); return [float(g[k]) for k in ("v(vbus)", "v(bus)", "v(gate)", "i(vx)")]
C = list(itertools.product((25, 70), (3e-15, 2e-14), (1.2e-9, 5e-9), (1.0, 2.5)))
def worst(name, body, val, how=max):
    r = [(val(*run(body, *c)), c) for c in C]; w = how(r); b = (min if how is max else max)(r); print(f"{name:72s} worst {w[0]:9.4f} at {w[1]}   best {b[0]:9.4f}", flush=True); return w[0]
if __name__ == "__main__":
    for i in (.06, .5, 1, 1.5): worst(f"charger feeds {i} A: drop, V", f"Vx vbus 0 20\nI1 bus 0 {i}", lambda v, b, g, x: v - b)
    worst("  gate to source at 21 V, V (limit 20)", "Vx vbus 0 21\nI1 bus 0 .5", lambda v, b, g, x: b - g); worst("  the same at 20 V, least", "Vx vbus 0 20\nI1 bus 0 1", lambda v, b, g, x: b - g, min)
    for load in ("118k", "11k", "1.7k"): worst(f"unused socket, {load} on it, set at 20 V: V on the socket", f"Vx bus 0 20\nRl vbus 0 {load}", lambda v, b, g, x: v)
    for dv in (.05, .2, 1, 5): worst(f"second charger {dv} V lower: A flowing into it", f"Vx bus 0 20\nV2 vbus 0 {20 - dv}", lambda v, b, g, x: -x)
    worst("charger pulled, latched? start from on: V on the socket (1.7k load)", "Vx bus 0 20\nRl vbus 0 1.7k\n.nodeset v(vbus)=20 v(gate)=8", lambda v, b, g, x: v)
