"""Boost converter, peak current mode, continuous conduction: averaged model with Ridley's sampled-data correction.

Power stage: averaged switch with the inductor current as a state (Erickson ch. 7); the diode interval d2 follows
Sun et al. 2001, d2 = min(1-d, 2*L*fs*iL/(Vin*d) - d), so the large-signal model never runs negative inductor current.
In CCM d2 = 1-d and the switch is the textbook one: v(sw) = (1-d)*Vout, i(diode) = (1-d)*iL (gives the RHP zero).
Modulator (Ridley 1991): the comparator sees Ri*iL*He(s) plus the full ramp (Sn+Se)*d*Ts, the half-ripple between peak
and average enters through Vin and Vout only:
  d = min(vcs - Ri*iL*He + Ri*m1*Dss*Ts/2, vcs) / ((Sn+Se)*Ts)   vcs = (Vc-Vc0)/A, Ri = rs, Sn = Ri*m1, m1 = Vin/L,
                                                             Se = sramp (V/s, sense-referred), Dss = 1 - Vin/Vout
  (the second term is the DCM law, valley current 0: it keeps the large-signal model sane at light load)
Linearised this is d = Fm*(vcs - Ri*He*iL + kf*vin + kr*vout) with Fm = 1/((Sn+Se)Ts), kf = Ts*Ri/(2L),
kr = D'^2*Ts*Ri/(2L): Ridley's boost gains (his sign convention puts the minus inside kf, kr).
Sampling: He(s) = 1 - s*Ts/2 + s^2/wn^2, wn = pi*fs (Qz = -2/pi), built from the inductor voltage (s*iL = vL/L) and
its derivative (a 1 F capacitor). Closing the current loop gives the double pole at fs/2 with
Qp = 1/(pi*(mc*D' - 0.5)), mc = 1 + Se/Sn: subharmonic oscillation when mc*D' <= 0.5 (validity() says so).
validity() margin = min(CCM ripple margin 1 - dI/(2 iL), mc*D' - 0.5); valid=False in DCM.
Error amplifier, soft start and Middlebrook injection as boost_pcm_dcm: T = -V(fb)/V(fbx). 'loop' also writes
plant.txt = V(out)/V(vc) (control-to-output, VC pin referred).
The startup analysis leaves He out (it only shapes the response near fs/2) and clamps vcs at the current limit.
"""
import math
from simlib.values import spice

# a floor on the inductor resistance: with none, the loop Vin - L - averaged switch is a loop of voltage sources
# and the DCM operating point does not converge (ngspice then falls back to a transient "op" that is not one)
DCR_MIN = 1e-4

NAME = "boost_pcm_ccm"

PARAMS = {
    "vin": "V input", "vout_target": "V (for checks only; also the solver's starting guess)", "L": "H",
    "dcr": "ohm inductor resistance (default and floor DCR_MIN = 0.1 mohm)", "fs": "Hz", "rs": "ohm sense resistor (Ri)",
    "A": "V/V VC-to-SENSE gain", "vc0": "V VC at zero current", "sramp": "V/s sense-referred slope compensation ramp",
    "gm": "S", "ro": "ohm", "vref": "V", "rc": "ohm", "cc": "F", "cp": "F (0 = none)",
    "cout": "F", "esr": "ohm", "rload": "ohm (everything on the output except the divider)",
    "rtop": "ohm", "rbot": "ohm", "isrc": "A EA source limit", "isnk": "A EA sink limit",
    "vlim": "V SENSE current limit", "ovlo": "fraction above vref where switching stops",
    "css": "F soft-start cap", "iss": "A soft-start current", "vss_full": "V", "vclamp_off": "V",
    "dmax": "max duty (default 0.95)", "he": "1 = Ridley sampling term He(s) in (default), 0 = plain averaged",
    "tstop": "s startup length (default max(3*tss, 20 ms))",
}


def g(p, k, default):
    v = p.get(k)
    return default if v is None else v


def ea_and_output(p):
    """Output capacitor, load, divider, gm error amplifier with Rc+Cc (+Cp) on VC. Shared with buck_pcm_ccm."""
    return f"""Cout out cesr {spice(p['cout'])}
Resr cesr 0 {spice(max(p['esr'], 1e-6))}
Rl out 0 {spice(p['rload'])}
Rtop out fb {spice(p['rtop'])}
Rbot fb 0 {spice(p['rbot'])}
Roea vc 0 {spice(p['ro'])}
Rc vc vcr {spice(p['rc'])}
Ccomp vcr 0 {spice(p['cc'])}
""" + (f"Cp vc 0 {spice(p['cp'])}\n" if p.get("cp") else "")


def sampling(p, node_a, node_b):
    """He(s)*iL on node 'ihe': iL - (Ts/2)*vL/L + (dvL/dt)/(L*wn^2); vL across the inductor between node_a, node_b."""
    he = g(p, "he", 1)
    ts, wn = 1.0 / p["fs"], math.pi * p["fs"]
    return f"""Bvl nvl 0 V = {{ V({node_a},{node_b}) }}
Cdv nvl ndv 1
Vdv ndv 0 0
Bihe ihe 0 V = {{ i(Vil) + {spice(he)}*(-{spice(ts / 2 / p['L'])}*V(nvl) + {spice(1 / (p['L'] * wn * wn))}*i(Vdv)) }}
"""


def soft_start(p):
    """SS cap charging at iss, clamped at 2.5 V; VC pulled down to SS + offset (as boost_pcm_dcm)."""
    return f"""Iss 0 ss {spice(p['iss'])}
Css ss 0 {spice(p['css'])}
Dss ss ssclamp dmod
Vssc ssclamp 0 2.5
.model dmod d(n=0.01)
Bvcl vc 0 I = {{ max(V(vc) - V(ss) - {spice(p['vclamp_off'])}, 0) * 1e-2 }}
"""


def tstop(p):
    tss = p["css"] * p["vss_full"] / p["iss"]
    return tss, (p.get("tstop") or max(3 * tss, 0.02))


def deck(p, analysis="loop", fstart=1, fstop=None):
    fstop = fstop or p["fs"] / 2
    ts = 1.0 / p["fs"]
    ri, se, L = p["rs"], p["sramp"], p["L"]
    vt = p.get("vout_target") or p["vref"] * (1 + p["rtop"] / p["rbot"])
    dmax = g(p, "dmax", 0.95)
    loop = analysis == "loop"
    q = dict(p, he=g(p, "he", 1) if loop else 0)
    vcs = f"max(V(vc) - {spice(p['vc0'])}, 0)/{spice(p['A'])}"
    if not loop:
        vcs = f"min({vcs}, {spice(p['vlim'])})"
    d = f"""* {NAME}: Vin {p['vin']} V, L {L}, fs {p['fs']}, Rs {ri}, Se {se} V/s, Cout {p['cout']}, Rload {p['rload']}
Vin vin 0 {spice(p['vin'])}
Vil vin nl1 0
L1 nl1 nl2 {spice(L)}
Rdcr nl2 sw {spice(max(g(p, 'dcr', 0), DCR_MIN))}
""" + sampling(q, "nl1", "nl2") + f"""* modulator: d = min(vcs - Ri*iL*He + Ri*m1*Dss*Ts/2, vcs)/((Sn+Se)*Ts) (second term: DCM, valley 0), m1 = Vin/L, Dss = 1 - Vin/Vout
Bdn dn 0 V = {{ {'V(fb) > ' + spice(p['vref'] * (1 + p['ovlo'])) + ' ? 0 : ' if not loop else ''}max(min(min({vcs} - {spice(ri)}*V(ihe) + {spice(ri * ts / 2 / L)}*V(vin)*(1 - V(vin)/max(V(out), 1.001*V(vin))), {vcs}) / ({spice(ri * ts / L)}*V(vin) + {spice(se * ts)}), {spice(dmax)}), 0) }}
* diode interval: CCM d2 = 1-d; DCM d2 = 2*L*fs*iL/(Vin*d) - d (Sun et al. 2001); Vout <= Vin: diode on all off time
Bd2 d2n 0 V = {{ V(out) <= V(vin) ? 1 - V(dn) : min(1 - V(dn), max({spice(2 * L * p['fs'])}*max(i(Vil), 0)/(V(vin)*max(V(dn), 1e-3)) - V(dn), 0)) }}
Bsw sw 0 V = {{ V(out)*V(d2n) + V(vin)*(1 - V(dn) - V(d2n)) }}
Bdo 0 out I = {{ i(Vil)*V(d2n)/max(V(dn) + V(d2n), 1e-3) }}
Bipk ipk 0 V = {{ max(i(Vil) + {spice(ts / 2 / L)}*V(vin)*V(dn), {spice(ts / L)}*V(vin)*V(dn)) }}
""" + ea_and_output(p)
    if loop:
        d += f"""Vinj fb fbx dc 0 ac 1
Gea 0 vc value = {{ {spice(p['gm'])}*({spice(p['vref'])} - V(fbx)) }}
.nodeset v(out)={spice(vt)} v(dn)={spice(max(0.0, 1 - p['vin'] / vt))}
.control
op
let vl = v(nl1) - v(nl2)
echo "RESULT vl=$&vl"
echo "RESULT vout=$&v(out)"
echo "RESULT vc=$&v(vc)"
echo "RESULT d=$&v(dn)"
echo "RESULT d2=$&v(d2n)"
echo "RESULT il=$&i(Vil)"
echo "RESULT ipk=$&v(ipk)"
ac dec 100 {spice(fstart)} {spice(fstop)}
let T = -v(fb)/v(fbx)
let G = v(out)/v(vc)
wrdata loop.txt real(T) imag(T)
wrdata plant.txt real(G) imag(G)
.endc
.end
"""
    elif analysis == "startup":
        tss, tend = tstop(p)
        d += soft_start(p) + f"""Gea 0 vc value = {{ max(min({spice(p['gm'])}*({spice(p['vref'])} - V(fb)), {spice(p['isrc'])}), -{spice(p['isnk'])}) }}
* Vout starts at Vin - 0.7 (input charges the output through L and the diode before switching; not modelled)
.ic v(out)={spice(p['vin'] - 0.7)} v(ss)=0 v(vc)=0 v(vcr)=0
.tran {spice(tend / 4000)} {spice(tend)} uic
.control
run
meas tran vmax max v(out)
meas tran ipkmax max v(ipk)
meas tran vend find v(out) at={spice(tend * 0.999)}
echo "RESULT vmax=$&vmax"
echo "RESULT ipkmax=$&ipkmax"
echo "RESULT vend=$&vend"
echo "RESULT tss={spice(tss)}"
.endc
.end
"""
    else:
        raise ValueError(analysis)
    return d


def subharmonic(mc_dp):
    """Ridley's Q of the fs/2 double pole from mc*D'; None when mc*D' <= 0.5 (poles in the right half plane)."""
    return 1.0 / (math.pi * (mc_dp - 0.5)) if mc_dp > 0.5 else None


def op_ok(p, op):
    """An operating point is one only if the inductor holds no dc voltage: ngspice's fallback 'transient op' (after
    gmin and source stepping fail) returns a state that is not a dc solution, and the deck cannot tell otherwise."""
    return abs(op.get("vl", 0.0)) < 1e-3 * p["vin"]


def pcm_validity(p, op, m1, dcm_hint):
    """Shared by the PCM CCM models: m1 = on-time inductor slope (A/s). CCM needs iL > half the ripple and d2 = 1-d;
    the current loop needs mc*D' > 0.5 (Ridley's Qp of the fs/2 double pole is reported)."""
    ts, D = 1.0 / p["fs"], op["d"]
    ripple = m1 * D * ts
    ccm = min(1.0 - ripple / (2 * max(op["il"], 1e-12)), 1.0 - D - op["d2"] if op["d2"] < 1 - D - 1e-6 else 1.0)
    mc = 1 + p["sramp"] / (p["rs"] * m1)
    qd = mc * (1 - D) - 0.5
    qp = subharmonic(mc * (1 - D))
    sat = D >= g(p, "dmax", 0.95) - 1e-3 or D <= 1e-6
    conv = op_ok(p, op)
    why = []
    if not conv: why.append("no dc operating point (ngspice fell back to a transient op: vL = %.3g V)" % op["vl"])
    if ccm <= 0.02: why.append("DCM (iL %.3g A, half ripple %.3g A): %s" % (op["il"], ripple / 2, dcm_hint))
    if qp is None: why.append("subharmonic oscillation: mc*D' = %.3f <= 0.5, add slope compensation" % (mc * (1 - D)))
    elif qp > 2: why.append("subharmonic risk: Qp = %.2f > 2 at fs/2" % qp)
    if sat: why.append("duty at its clamp (%.3f): loop open" % D)
    return {"duty": D, "ccm_margin": ccm, "mc": mc, "qp": qp, "subharmonic_risk": qp is None or qp > 2,
            "margin": min(ccm, qd) if conv else -1.0, "valid": conv and ccm > 0.02 and qp is not None and not sat,
            "why": "; ".join(why) or "CCM (margin %.2f), current loop Qp %.2f" % (ccm, qp)}


def validity(p, op):
    return pcm_validity(p, op, p["vin"] / p["L"], "use boost_pcm_dcm")
