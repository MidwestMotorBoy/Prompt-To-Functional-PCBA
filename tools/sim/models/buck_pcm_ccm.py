"""Buck converter, peak current mode, continuous conduction: averaged model with Ridley's sampled-data correction.

Power stage: averaged switch with the inductor current as a state; the diode interval follows Sun et al. 2001,
d2 = min(1-d, 2*L*fs*iL/((Vin-Vout)*d) - d). In CCM: v(sw) = d*Vin, i(in) = d*iL (Erickson ch. 7); in DCM the switch
node idles at Vout and i(in) = iL*d/(d+d2), so the large-signal model never runs negative inductor current.
Modulator (Ridley 1991), as boost_pcm_ccm with the buck slopes:
  d = min(vcs - Ri*iL*He + Ri*m1*Dss*Ts/2, vcs) / ((Sn+Se)*Ts)   m1 = (Vin-Vout)/L, Sn = Ri*m1, Dss = Vout/Vin
Linearised: Fm = 1/((Sn+Se)Ts), kf = (D*Ts*Ri/L)*(1-D/2), kr = Ts*Ri/(2L): Ridley's buck gains (his sign convention
puts the minus inside kf, kr). He(s) = 1 - s*Ts/2 + s^2/wn^2, wn = pi*fs; Qp = 1/(pi*(mc*D' - 0.5)), mc = 1 + Se/Sn.
Error amplifier: gm with Ro and Rc + Cc (+Cp) on VC; T = -V(fb)/V(fbx); plant.txt = V(out)/V(vc).
Soft start: by default SS clamps VC as boost_pcm_dcm (ss_mode 'vc'); ss_mode 'ref' makes SS the EA reference instead
(most buck controllers). Startup leaves He out and clamps vcs at the current limit vlim.
"""
from simlib.values import spice
from models.boost_pcm_ccm import g, ea_and_output, sampling, soft_start, tstop, pcm_validity

# a floor on the inductor resistance: with none, the loop Vin - L - averaged switch is a loop of voltage sources
# and the DCM operating point does not converge (ngspice then falls back to a transient "op" that is not one)
DCR_MIN = 1e-4

NAME = "buck_pcm_ccm"

PARAMS = {
    "vin": "V input", "vout_target": "V (for checks only; also the solver's starting guess)", "L": "H",
    "dcr": "ohm inductor resistance (default and floor DCR_MIN = 0.1 mohm)", "fs": "Hz", "rs": "ohm sense resistor (Ri)",
    "A": "V/V VC-to-SENSE gain", "vc0": "V VC at zero current", "sramp": "V/s sense-referred slope compensation ramp",
    "gm": "S", "ro": "ohm", "vref": "V", "rc": "ohm", "cc": "F", "cp": "F (0 = none)",
    "cout": "F", "esr": "ohm", "rload": "ohm (everything on the output except the divider)",
    "rtop": "ohm", "rbot": "ohm", "isrc": "A EA source limit", "isnk": "A EA sink limit",
    "vlim": "V SENSE current limit", "ovlo": "fraction above vref where switching stops",
    "css": "F soft-start cap", "iss": "A soft-start current", "vss_full": "V", "vclamp_off": "V",
    "ss_mode": "'vc' (SS clamps VC, default) or 'ref' (SS is the EA reference, scaled vref*V(ss)/vss_full)",
    "dmax": "max duty (default 0.95)", "he": "1 = Ridley sampling term He(s) in (default), 0 = plain averaged",
    "tstop": "s startup length (default max(3*tss, 20 ms))",
}


def deck(p, analysis="loop", fstart=1, fstop=None):
    fstop = fstop or p["fs"] / 2
    ts = 1.0 / p["fs"]
    ri, se, L, fs = p["rs"], p["sramp"], p["L"], p["fs"]
    vt = p.get("vout_target") or p["vref"] * (1 + p["rtop"] / p["rbot"])
    dmax = g(p, "dmax", 0.95)
    loop = analysis == "loop"
    q = dict(p, he=g(p, "he", 1) if loop else 0)
    vcs = f"max(V(vc) - {spice(p['vc0'])}, 0)/{spice(p['A'])}"
    if not loop:
        vcs = f"min({vcs}, {spice(p['vlim'])})"
    dv = "max(V(vin) - V(out), 1e-3)"
    d = f"""* {NAME}: Vin {p['vin']} V, L {L}, fs {fs}, Rs {ri}, Se {se} V/s, Cout {p['cout']}, Rload {p['rload']}
Vin vin 0 {spice(p['vin'])}
Vil sw nl1 0
L1 nl1 nl2 {spice(L)}
Rdcr nl2 out {spice(max(g(p, 'dcr', 0), DCR_MIN))}
""" + sampling(q, "nl1", "nl2") + f"""* modulator: d = min(vcs - Ri*iL*He + Ri*m1*Dss*Ts/2, vcs)/((Sn+Se)*Ts) (second term: DCM, valley 0), m1 = (Vin-Vout)/L, Dss = Vout/Vin
Bdn dn 0 V = {{ {'V(fb) > ' + spice(p['vref'] * (1 + p['ovlo'])) + ' ? 0 : ' if not loop else ''}max(min(min({vcs} - {spice(ri)}*V(ihe) + {spice(ri * ts / 2 / L)}*{dv}*max(V(out), 0)/V(vin), {vcs}) / ({spice(ri * ts / L)}*{dv} + {spice(se * ts)}), {spice(dmax)}), 0) }}
* diode interval: CCM d2 = 1-d; DCM d2 = 2*L*fs*iL/((Vin-Vout)*d) - d (Sun et al. 2001)
Bd2 d2n 0 V = {{ min(1 - V(dn), max({spice(2 * L * fs)}*max(i(Vil), 0)/({dv}*max(V(dn), 1e-3)) - V(dn), 0)) }}
Bsw sw 0 V = {{ V(vin)*V(dn) + V(out)*(1 - V(dn) - V(d2n)) }}
Bin vin 0 I = {{ i(Vil)*V(dn)/max(V(dn) + V(d2n), 1e-3) }}
Bipk ipk 0 V = {{ max(i(Vil) + {spice(ts / 2 / L)}*{dv}*V(dn), {spice(ts / L)}*{dv}*V(dn)) }}
""" + ea_and_output(p)
    if loop:
        d += f"""Vinj fb fbx dc 0 ac 1
Gea 0 vc value = {{ {spice(p['gm'])}*({spice(p['vref'])} - V(fbx)) }}
.nodeset v(out)={spice(vt)} v(dn)={spice(min(vt / p['vin'], dmax))}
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
        isrc, isnk = spice(p["isrc"]), spice(p["isnk"])
        if g(p, "ss_mode", "vc") == "ref":
            ref = f"min({spice(p['vref'])}, {spice(p['vref'] / p['vss_full'])}*V(ss))"
            ss = f"""Iss 0 ss {spice(p['iss'])}
Css ss 0 {spice(p['css'])}
Dss ss ssclamp dmod
Vssc ssclamp 0 {spice(p['vss_full'] * 1.2)}
.model dmod d(n=0.01)
"""
        else:
            ref, ss = spice(p["vref"]), soft_start(p)
        d += ss + f"""Gea 0 vc value = {{ max(min({spice(p['gm'])}*({ref} - V(fb)), {isrc}), -{isnk}) }}
.ic v(out)=0 v(ss)=0 v(vc)=0 v(vcr)=0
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
    return pcm_validity(p, op, max(p["vin"] - op["vout"], 1e-9) / p["L"], "CCM model not valid")
