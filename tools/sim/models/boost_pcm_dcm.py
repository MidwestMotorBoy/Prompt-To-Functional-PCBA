"""Boost converter, peak current mode, discontinuous conduction: large-signal averaged model.

Physics (lossless, per switching period T = 1/fs):
  peak current   Ipk = (Vc - Vc0) / (A*Rs + A*Sramp*L/Vin)        A = VC-to-SENSE gain (V/V), Sramp = sense-referred
                                                                  slope ramp in V/s, ton = L*Ipk/Vin
  energy moved   0.5*L*Ipk^2*fs per second; diode (output) current Id = 0.5*L*Ipk^2*fs / (Vout - Vin)
The model holds below about fs/10 (no sampling or inductor-current pole: in DCM the inductor current is a free variable
only within one period). It is valid only while D + D2 < 1 (checked from the operating point).
Error amplifier: transconductance gm with output resistance Ro, series Rc + Cc (and optional Cp) to ground on VC.
Its output current is limited to the data sheet's source and sink currents in the startup analysis.
Loop gain by Middlebrook voltage injection between the divider (fb) and the FBX pin (fbx): T = -V(fb)/V(fbx).
"""
from simlib.values import spice

NAME = "boost_pcm_dcm"

PARAMS = {
    "vin": "V input", "vout_target": "V (for checks only)", "L": "H", "fs": "Hz", "rs": "ohm sense resistor",
    "A": "V/V VC-to-SENSE gain", "vc0": "V VC at zero current", "sramp": "V/s sense-referred slope ramp",
    "gm": "S", "ro": "ohm", "vref": "V", "rc": "ohm", "cc": "F", "cp": "F (0 = none)",
    "cout": "F", "esr": "ohm", "rload": "ohm (everything on the output, dividers included)",
    "rtop": "ohm", "rbot": "ohm", "isrc": "A EA source limit", "isnk": "A EA sink limit",
    "vlim": "V SENSE current limit", "ovlo": "fraction above vref where switching stops",
    "css": "F soft-start cap", "iss": "A soft-start current", "vss_full": "V", "vclamp_off": "V",
}


def _common(p):
    s = p
    return f"""* {NAME}: Vin {s['vin']} V, L {s['L']}, fs {s['fs']}, Rs {s['rs']}, Cout {s['cout']}, Rload {s['rload']}
.param vin={spice(s['vin'])} L={spice(s['L'])} fs={spice(s['fs'])} rs={spice(s['rs'])} A={spice(s['A'])}
.param vc0={spice(s['vc0'])} sramp={spice(s['sramp'])} gm={spice(s['gm'])} ro={spice(s['ro'])} vref={spice(s['vref'])}
.param ilim={spice(s['vlim'] / s['rs'])} kden={spice(s['A'] * s['rs'] + s['A'] * s['sramp'] * s['L'] / s['vin'])}
Vin vin 0 {{vin}}
Cout out cesr {spice(s['cout'])}
Resr cesr 0 {spice(max(s['esr'], 1e-6))}
Rl out 0 {spice(s['rload'])}
Rtop out fb {spice(s['rtop'])}
Rbot fb 0 {spice(s['rbot'])}
Roea vc 0 {{ro}}
Rc vc vcr {spice(s['rc'])}
Ccomp vcr 0 {spice(s['cc'])}
""" + (f"Cp vc 0 {spice(s['cp'])}\n" if s.get("cp") else "")


def deck(p, analysis="loop", fstart=1, fstop=None):
    fstop = fstop or p["fs"] / 2
    d = _common(p)
    if analysis == "loop":
        d += f"""Bipk ipk 0 V = {{ max(V(vc) - vc0, 0) / kden }}
Bd vin out I = {{ 0.5*L*fs*pow(V(ipk),2) / max(V(out) - V(vin), 0.5) }}
Vinj fb fbx dc 0 ac 1
Gea 0 vc value = {{ gm*(vref - V(fbx)) }}
.control
op
echo "RESULT vout=$&v(out)"
echo "RESULT vc=$&v(vc)"
echo "RESULT ipk=$&v(ipk)"
ac dec 100 {spice(fstart)} {spice(fstop)}
let T = -v(fb)/v(fbx)
wrdata loop.txt real(T) imag(T)
.endc
.end
"""
    elif analysis == "startup":
        tss = p["css"] * p["vss_full"] / p["iss"]
        tstop = p.get("tstop") or max(3 * tss, 0.02)
        d += f"""* soft start: SS charges at iss into css (clamped at 2.5 V); VC is pulled down to SS + offset (Q2 in the data sheet)
Iss 0 ss {spice(p['iss'])}
Css ss 0 {spice(p['css'])}
Dss ss ssclamp dmod
Vssc ssclamp 0 2.5
.model dmod d(n=0.01)
Bvcl vc 0 I = {{ max(V(vc) - V(ss) - {spice(p['vclamp_off'])}, 0) * 1e-2 }}
* peak current: VC command, current limit; FBX over-voltage lockout holds the switch off
* (a smooth 2 mV-wide step instead of a hard switch: a hard one stalls the time step at light load)
Bipk ipk 0 V = {{ 0.5*(1 - tanh((V(fb) - vref*(1+{spice(p['ovlo'])}))/2m)) * min(max(V(vc) - vc0, 0) / kden, ilim) }}
Bd vin out I = {{ 0.5*L*fs*pow(V(ipk),2) / max(V(out) - V(vin), 0.5) }}
* diode conduction while Vout < Vin (the input charges the output through L and the diode): not modelled; Vout starts at Vin
Gea 0 vc value = {{ max(min(gm*(vref - V(fb)), {spice(p['isrc'])}), -{spice(p['isnk'])}) }}
.ic v(out)={spice(p['vin'] - 0.7)} v(ss)=0 v(vc)=0 v(vcr)=0
.tran {spice(tstop / 4000)} {spice(tstop)} uic
.control
run
meas tran vmax max v(out)
meas tran ipkmax max v(ipk)
meas tran vend find v(out) at={spice(tstop * 0.999)}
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
    """Duty and diode share from the operating point. DCM needs D + D2 < 1 (margin reported)."""
    ipk, vin, vout = op["ipk"], p["vin"], op["vout"]
    T = 1.0 / p["fs"]
    D = p["L"] * ipk / (vin * T)
    D2 = p["L"] * ipk / (max(vout - vin, 1e-9) * T)
    return {"duty": D, "d2": D2, "dcm_margin": 1.0 - D - D2, "valid": D + D2 < 0.98,
            "why": "discontinuous conduction holds while D + D2 < 1 (0.98 used); otherwise use a CCM model"}
