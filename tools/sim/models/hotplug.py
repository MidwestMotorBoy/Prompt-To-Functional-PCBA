"""Input hot-plug: a stiff supply closes through a cable (L, R) and the input fuse onto the board's input node.

Circuit (deck nodes):
  src: ideal step 0 -> vin with edge tedge at t0 (contact closing), source resistance rsrc
  src --Rcable+Rsrc--Lcable-- a --Rfuse (Vsense)-- node
  node: capacitors [(C, ESR, ESL)], each its own branch; TVS (breakdown diode: bv, dynamic rs, ibv) or none;
  optional precharge path node --Lpre (DCR)-- p --Dpre-- out, Cout on out (a boost stage that is off: its output caps
  charge through the inductor and diode at plug-in); optional resistive load on node.
Everything starts at 0 V (uic). Writes hp.txt: time, V(node), I(cable), I(tvs), V(out) and prints peaks.
"""
import math
from simlib.values import spice

NAME = "hotplug"


def deck(p):
    """p: vin, tedge, t0, rsrc, rcable, lcable, rfuse, caps [{c, esr, esl}], tvs {bv, rs, ibv, is, n} or None,
    pre {L, dcr, cout, vf} or None, rload (0 = none), tstop, tmax."""
    lines = [f"* {NAME}: vin {p['vin']} V, Lcable {p['lcable']:.3g} H, Rcable {p['rcable']:.3g} ohm",
             f"Vs s0 0 PWL(0 0 {spice(p['t0'])} 0 {spice(p['t0'] + p['tedge'])} {spice(p['vin'])})",
             f"Rcab s0 s1 {spice(max(p['rcable'] + p.get('rsrc', 0.0), 1e-6))}",
             f"Lcab s1 a {spice(max(p['lcable'], 1e-12))}",
             f"Rfuse a a2 {spice(max(p.get('rfuse', 0.0), 1e-6))}",
             "Vcab a2 node 0"]
    for i, c in enumerate(p["caps"]):
        esl = c.get("esl", 0.0)
        lines.append("Resr%d node c%da %s" % (i, i, spice(max(c.get("esr", 0.0), 1e-6))))
        if esl > 0:
            lines.append("Lesl%d c%da c%db %s" % (i, i, i, spice(esl)))
            lines.append("C%d c%db 0 %s" % (i, i, spice(c["c"])))
        else:
            lines.append("C%d c%da 0 %s" % (i, i, spice(c["c"])))
    t = p.get("tvs")
    if t:
        # breakdown at bv (reverse), dynamic resistance rs; the cathode is on the node
        n_ = t.get("n", 1.0)
        lines += ["Vtvs tv 0 0", "Dtvs tv node MTVS",
                  ".model MTVS D(is=%s n=%s rs=%s bv=%s ibv=%s cjo=%s)" % (
                      spice(t.get("is", 1e-12)), spice(n_), spice(max(t["rs"], 1e-4)), spice(t["bv"]),
                      spice(t.get("ibv", 1e-3)), spice(t.get("cj", 0.0)))]
    else:
        lines += ["Vtvs tv 0 0", "Rtvs tv 0 1e12"]
    pre = p.get("pre")
    if pre:
        dis = pre.get("is", 1e-9)
        lines += ["Lpre node pl %s" % spice(pre["L"]), "Rpre pl p %s" % spice(max(pre.get("dcr", 0.0), 1e-6)),
                  "Dpre p out MDPRE", ".model MDPRE D(is=%s n=2 rs=0.15)" % spice(dis),
                  "Cpre out 0 %s" % spice(pre["cout"]), "Rpre_l out 0 %s" % spice(pre.get("rload", 1e9))]
    else:
        lines += ["Rnoout out 0 1"]
    if p.get("rload"):
        lines.append("Rload node 0 %s" % spice(p["rload"]))
    lines += [".options method=gear reltol=1e-4 abstol=1e-9",
              ".control",
              "tran %s %s 0 %s uic" % (spice(p["tmax"]), spice(p["tstop"]), spice(p["tmax"])),
              "meas tran vnode_pk max v(node)",
              "meas tran icab_pk max i(vcab)",
              "meas tran itvs_pk max i(vtvs)",
              "meas tran vout_pk max v(out)",
              "let i2 = i(vcab)*i(vcab)",
              "meas tran i2t integ i2 from=0 to=%s" % spice(p["tstop"]),
              'echo "RESULT vnode_pk=$&vnode_pk"', 'echo "RESULT icab_pk=$&icab_pk"',
              'echo "RESULT itvs_pk=$&itvs_pk"', 'echo "RESULT vout_pk=$&vout_pk"', 'echo "RESULT i2t=$&i2t"',
              "wrdata hp.txt v(node) i(vcab) i(vtvs) v(out)",
              ".endc", ".end", ""]
    return "\n".join(lines)


def series_rlc_step(v, r, l, c):
    """Closed form for a step v into series R-L-C from rest (underdamped): (peak Vc, peak I, I2t over all time)."""
    a = r / (2 * l); w0 = 1 / math.sqrt(l * c)
    if a >= w0:
        raise ValueError("not underdamped")
    wd = math.sqrt(w0 ** 2 - a ** 2)
    vpk = v * (1 + math.exp(-a * math.pi / wd))
    tp = math.atan(wd / a) / wd
    ipk = v / (l * wd) * math.exp(-a * tp) * math.sin(wd * tp)
    return vpk, ipk, c * v * v / (2 * r)
