"""Buck converter, voltage mode: averaged PWM switch valid in CCM and DCM, type II/III compensation.

Power stage: averaged switch with the inductor current as a state (Erickson ch. 7 / Vorperian's PWM switch in CCM);
the diode interval follows Sun, Mitchell, Greuel, Krein and Bass 2001 (the corrected DCM averaged model that keeps
the inductor current as a state and so the right high-frequency pole):
  d2 = min(1-d, 2*L*fs*iL/((Vin-Vout)*d) - d)      v(sw) = d*Vin + (1-d-d2)*Vout      i(in) = iL*d/(d+d2)
CCM: d2 = 1-d, Gvd = Vin * Z/(sL + DCR + Z), Z = Rload || (ESR + 1/sC) (Erickson ch. 8). DCM: single low-frequency
pole and a high-frequency pole, M = 2/(1 + sqrt(1 + 4K/D^2)), K = 2L/(R*Ts) (Erickson ch. 5, 11).
PWM: d = (V(comp) - vvalley)/vramp, clamped to [0, dmax]: Fm = 1/vramp (natural sampling delay left out).
Error amplifier, ea = 'opamp' (default): ideal-input op-amp with dc gain aol and gain-bandwidth gbw (one pole),
output clamped to [vomin, vomax]; Z1 = rtop || (r3 + c3) from the output to the inverting input, rbot to ground,
Z2 = (r2 + c1) || c2 from the inverting input to the output: type III; c3 = 0 (or no r3/c3) makes it type II.
ea = 'gm': transconductance gm, Ro, rc + cc (+cp) on COMP to ground, divider rtop/rbot (c3 across rtop if given).
Loop gain by Middlebrook injection at the EA output (low impedance) into the PWM input (infinite impedance):
T = -V(comp)/V(compx). plant.txt = V(out)/V(compx) = Fm*Gvd.
Startup: soft start makes SS the EA reference (vref*V(ss)/vss_full up to vref), optional pulse-by-pulse current
limit ilim (A, on the average inductor current plus half the ripple).
"""
import math
from simlib.values import spice

# a floor on the inductor resistance: with none, the loop Vin - L - averaged switch is a loop of voltage sources
# and the DCM operating point does not converge (ngspice then falls back to a transient "op" that is not one)
DCR_MIN = 1e-4

NAME = "buck_vmc"

PARAMS = {
    "vin": "V input", "vout_target": "V (for checks only; also the solver's starting guess)", "L": "H",
    "dcr": "ohm inductor resistance (default and floor DCR_MIN = 0.1 mohm)", "fs": "Hz", "vramp": "V PWM ramp peak to peak",
    "vvalley": "V PWM ramp bottom (default 0)", "dmax": "max duty (default 0.95)",
    "ea": "'opamp' (default) or 'gm'", "vref": "V",
    "aol": "V/V op-amp dc gain (default 1e5)", "gbw": "Hz op-amp gain-bandwidth (default 10e6)",
    "vomin": "V op-amp/EA output low clamp (default 0)", "vomax": "V output high clamp (default vvalley+vramp+1)",
    "r2": "ohm type II/III: in series with c1, inverting input to EA output", "c1": "F", "c2": "F across r2+c1 (0 = none)",
    "r3": "ohm type III: in series with c3, across rtop", "c3": "F (0 or missing = type II)",
    "gm": "S (ea 'gm')", "ro": "ohm (ea 'gm')", "rc": "ohm (ea 'gm')", "cc": "F (ea 'gm')", "cp": "F (ea 'gm', 0 = none)",
    "isrc": "A EA source limit (ea 'gm', startup)", "isnk": "A EA sink limit (ea 'gm', startup)",
    "cout": "F", "esr": "ohm", "rload": "ohm (everything on the output except the divider)",
    "rtop": "ohm", "rbot": "ohm", "ilim": "A peak current limit in startup (default none)",
    "css": "F soft-start cap", "iss": "A soft-start current", "vss_full": "V SS level that gives full vref",
    "tstop": "s startup length (default max(3*tss, 20 ms))",
}


def g(p, k, default):
    v = p.get(k)
    return default if v is None else v


def _ea(p, ref, loop):
    """Compensator from the output (node out) to the EA output (node comp)."""
    r3, c3 = g(p, "r3", 0), g(p, "c3", 0)
    d = f"Rtop out fb {spice(p['rtop'])}\nRbot fb 0 {spice(p['rbot'])}\n"
    if c3:
        d += f"R3 out n3 {spice(max(r3, 1e-3))}\nC3 n3 fb {spice(c3)}\n"
    vomin = g(p, "vomin", 0.0)
    vomax = g(p, "vomax", g(p, "vvalley", 0.0) + p["vramp"] + 1.0)
    if g(p, "ea", "opamp") == "gm":
        lim = (f"max(min({spice(p['gm'])}*({ref} - V(fb)), {spice(g(p, 'isrc', 1))}), -{spice(g(p, 'isnk', 1))})"
               if not loop else f"{spice(p['gm'])}*({ref} - V(fb))")
        d += f"""Gea 0 comp value = {{ {lim} }}
Roea comp 0 {spice(p['ro'])}
Rc comp ncr {spice(p['rc'])}
Ccomp ncr 0 {spice(p['cc'])}
""" + (f"Cp comp 0 {spice(p['cp'])}\n" if p.get("cp") else "")
        if not loop:
            d += f"Dhi comp nvh dlim\nVhi nvh 0 {spice(vomax)}\nDlo nvlo comp dlim\nVlo nvlo 0 {spice(vomin)}\n.model dlim d(n=0.01)\n"
        return d
    aol, gbw, gx = g(p, "aol", 1e5), g(p, "gbw", 10e6), 1e-3
    d += f"""* op-amp: gm stage gx into aol/gx || C (pole at gbw/aol), clamped buffer
Gop 0 noa value = {{ {spice(gx)}*({ref} - V(fb)) }}
Roa noa 0 {spice(aol / gx)}
Coa noa 0 {spice(gx / (2 * math.pi * gbw))}
""" + ("" if loop else f"""Dhi noa nvh dlim
Vhi nvh 0 {spice(vomax + 0.1)}
Dlo nvlo noa dlim
Vlo nvlo 0 {spice(vomin - 0.1)}
.model dlim d(n=0.05)
""") + f"""Bop comp 0 V = {{ max(min(V(noa), {spice(vomax)}), {spice(vomin)}) }}
R2 fb n2 {spice(p['r2'])}
C1 n2 comp {spice(p['c1'])}
""" + (f"C2 fb comp {spice(p['c2'])}\n" if p.get("c2") else "")
    return d


def deck(p, analysis="loop", fstart=1, fstop=None):
    fstop = fstop or p["fs"] / 2
    ts, L, fs = 1.0 / p["fs"], p["L"], p["fs"]
    vt = p.get("vout_target") or p["vref"] * (1 + p["rtop"] / p["rbot"])
    dmax, vv, vr = g(p, "dmax", 0.95), g(p, "vvalley", 0.0), p["vramp"]
    loop = analysis == "loop"
    dv = "max(V(vin) - V(out), 1e-3)"
    dcmd = f"max(min((V(compx) - {spice(vv)})/{spice(vr)}, {spice(dmax)}), 0)"
    if not loop and p.get("ilim"):
        # pulse-by-pulse limit: the duty at which the peak reaches ilim, CCM (iL + m1*d*Ts/2) or DCM (m1*d*Ts)
        m1ts = f"({spice(ts / L)}*{dv})"
        dcmd = (f"min({dcmd}, max(min(2*({spice(p['ilim'])} - i(Vil)), {spice(p['ilim'])})/{m1ts}, 0))")
    d = f"""* {NAME}: Vin {p['vin']} V, L {L}, fs {fs}, Vramp {vr}, Cout {p['cout']}, Rload {p['rload']}, ea {g(p, 'ea', 'opamp')}
Vin vin 0 {spice(p['vin'])}
Vil sw nl1 0
L1 nl1 nl2 {spice(L)}
Rdcr nl2 out {spice(max(g(p, 'dcr', 0), DCR_MIN))}
Bdn dn 0 V = {{ {dcmd} }}
* diode interval: CCM d2 = 1-d; DCM d2 = 2*L*fs*iL/((Vin-Vout)*d) - d (Sun et al. 2001)
Bd2 d2n 0 V = {{ min(1 - V(dn), max({spice(2 * L * fs)}*max(i(Vil), 0)/({dv}*max(V(dn), 1e-4)) - V(dn), 0)) }}
Bsw sw 0 V = {{ V(vin)*V(dn) + V(out)*(1 - V(dn) - V(d2n)) }}
Bin vin 0 I = {{ i(Vil)*V(dn)/max(V(dn) + V(d2n), 1e-4) }}
Bipk ipk 0 V = {{ max(i(Vil) + {spice(ts / 2 / L)}*{dv}*V(dn), {spice(ts / L)}*{dv}*V(dn)) }}
Cout out cesr {spice(p['cout'])}
Resr cesr 0 {spice(max(p['esr'], 1e-6))}
Rl out 0 {spice(p['rload'])}
"""
    if loop:
        d += _ea(p, spice(p["vref"]), True) + f"""Vinj comp compx dc 0 ac 1
.nodeset v(out)={spice(vt)} v(compx)={spice(vv + vr * min(vt / p['vin'], dmax))} v(comp)={spice(vv + vr * min(vt / p['vin'], dmax))}
.control
op
let vl = v(nl1) - v(nl2)
echo "RESULT vl=$&vl"
echo "RESULT vout=$&v(out)"
echo "RESULT vcomp=$&v(comp)"
echo "RESULT d=$&v(dn)"
echo "RESULT d2=$&v(d2n)"
echo "RESULT il=$&i(Vil)"
echo "RESULT ipk=$&v(ipk)"
ac dec 100 {spice(fstart)} {spice(fstop)}
let T = -v(comp)/v(compx)
let G = v(out)/v(compx)
wrdata loop.txt real(T) imag(T)
wrdata plant.txt real(G) imag(G)
.endc
.end
"""
    elif analysis == "startup":
        tss = p["css"] * p["vss_full"] / p["iss"]
        tend = p.get("tstop") or max(3 * tss, 0.02)
        ref = f"min({spice(p['vref'])}, {spice(p['vref'] / p['vss_full'])}*V(ss))"
        d += f"""Iss 0 ss {spice(p['iss'])}
Css ss 0 {spice(p['css'])}
Dss ss ssclamp dmod
Vssc ssclamp 0 {spice(p['vss_full'] * 1.2)}
.model dmod d(n=0.01)
Vinj comp compx 0
""" + _ea(p, ref, False) + f""".ic v(out)=0 v(ss)=0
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


def validity(p, op):
    """Valid in CCM and DCM while the duty is off its clamps. Reports the mode and the CCM margin (negative = DCM)."""
    ts, D = 1.0 / p["fs"], op["d"]
    ripple = max(p["vin"] - op["vout"], 0) * D * ts / p["L"]
    ccm = 1.0 - ripple / (2 * max(op["il"], 1e-12))
    dcm = op["d2"] < 1 - D - 1e-4
    sat = D >= g(p, "dmax", 0.95) - 1e-3 or D <= 1e-6
    if abs(op.get("vl", 0.0)) >= 1e-3 * p["vin"]:
        return {"duty": D, "mode": "none", "margin": -1.0, "valid": False,
                "why": "no dc operating point (ngspice fell back to a transient op: vL = %.3g V)" % op["vl"]}
    return {"duty": D, "d2": op["d2"], "mode": "DCM" if dcm else "CCM", "ccm_margin": ccm,
            "margin": min(D, g(p, "dmax", 0.95) - D), "valid": not sat,
            "why": ("duty at its clamp (%.3f): loop open" % D) if sat else
                   "%s (CCM margin %.2f); the averaged switch covers both modes" % ("DCM" if dcm else "CCM", ccm)}
