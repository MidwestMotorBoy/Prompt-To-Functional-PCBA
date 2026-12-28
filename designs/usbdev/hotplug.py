#!/usr/bin/env python3
"""hotplug.py: plug-in overshoot on VBUS at U103's input (7 V absolute maximum, SLVS841G p.5). Time-step model, no layout data.
Source step -> cable L, R -> VBUS with C101 + C104 (0.2 uF, full value) and the damping branch R105 + C105. U103 still off, U101's clamp left out:
both would only lower the peak. C105 at 4.7 uF and at half of it (DC bias; the real figure is UNVERIFIED)."""
import itertools
def run(V, L, Rc, Cf=0.2e-6, Rd=None, Cd=0.0, dt=5e-10, T=60e-6):
    i = v = vc = pk = E = ip = 0.0
    for _ in range(int(T / dt)):
        ib = (v - vc) / Rd if Rd else 0.0
        i += dt * (V - Rc * i - v) / L; v += dt * (i - ib) / Cf
        if Rd: vc += dt * ib / Cd; E += ib * ib * Rd * dt; ip = max(ip, ib)
        pk = max(pk, v)
    return pk, E * 1e6, ip
if __name__ == "__main__":
    worst = 0
    print("source  cable              no branch   1 ohm + 4.7 uF            1 ohm + 2.35 uF")
    for V, L, Rc in itertools.product((5.0, 5.5), (0.4e-6, 1e-6), (0.15, 0.25)):
        a, b, c = run(V, L, Rc), run(V, L, Rc, Rd=1.0, Cd=4.7e-6), run(V, L, Rc, Rd=1.0, Cd=2.35e-6); worst = max(worst, b[0], c[0])
        f = lambda r: f"{r[0]:.2f} V {r[1]:.0f} uJ {r[2]:.1f} A"
        print(f"{V} V   {L*1e6:.1f} uH {Rc:.2f} ohm   {a[0]:5.2f} V     {f(b):24s}  {f(c)}")
    print(f"worst with the branch {worst:.2f} V, limit 7 V:", "pass" if worst < 7 else "FAIL"); raise SystemExit(worst >= 7)
