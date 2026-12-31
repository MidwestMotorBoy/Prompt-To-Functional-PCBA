"""ovp.py: transient simulation of the over-voltage shutdown (D202 -> R218 -> Q202 -> SHDN/UVLO). Run from the repo root:
  python3 designs/hvboost/sim/ovp.py            exit 1 when a limit is missed; writes designs/hvboost/out/sim/ovp.json
Uses ngspice through tools/sim/simlib/runner.py and the part values in out/netlist.json. The fault: the controller sees no
feedback at all (FBX or R212 shorted, FBX joint open, feedback string or its copper open), so it runs at full current limit.
Every such fault is the same circuit here: a constant energy per cycle into the output capacitors, stopped only by SHDN.
Worst-case choices: no frequency foldback (not read from the data sheet; it could only slow the rise), current limit
120 mV / (47 mohm - 1 %), L +20 %, 110 kHz, all of the energy reaching the output, output capacitance 0.9 x 0.33 of nominal
(250 V X7R at 200 V, assumed), no load but the strings, one more switching period after SHDN crosses its threshold.
D202: breakdown at 1 mA with the maker's maximum temperature coefficient (limits/TVS.json); dynamic resistance from its clamp point.
Q202: gain at the data sheet minimum (40) or 300. SS is pulled down in shutdown and holds the restart to its soft start."""
import json, os, re, sys
H = os.path.dirname(os.path.abspath(__file__)); D = os.path.dirname(H); sys.path.insert(0, os.path.join(D, "../../tools/sim"))
from simlib import runner
N = json.load(open(os.path.join(D, "out/netlist.json")))["comps"]
def val(ref):
    m = re.match(r"([\d.]+)\s*([pnumkMR]?)", N[ref]["value"]); return float(m[1]) * {"p": 1e-12, "n": 1e-9, "u": 1e-6, "m": 1e-3, "k": 1e3, "M": 1e6, "R": 1, "": 1}[m[2]]
TC = 0.00108; RDYN = (275 - 209) / 1.5
def deck(vbr, bf, tj, cder, ilim, lx, f, tstop, thr=1.17, d202=True, v0=171.0, v3=3.4, trips=True):
    p = 0.5 * val("L201") * lx * ilim ** 2 * f                      # W into the output at the current limit
    cout = sum(val(r) for r in ("C208", "C209", "C210")) * cder
    strings = 1 / (1 / (2 * val("R213")) + 1 / (2 * val("R215") + val("R217")) + 1 / (3 * val("R401") + val("R404")))   # feedback string open
    return f"""* over-voltage shutdown, P {p:.2f} W, Cout {cout * 1e6:.2f} uF, VBR {vbr:.1f} V
Cout hv 0 {cout:.4g}
Rstr hv 0 {strings:.4g}
{'Bz hv ova I = { max(V(hv) - V(ova) - %.3f, 0) / %.2f + 1u*(V(hv)-V(ova))/170 }' % (vbr, RDYN) if d202 else 'Rz hv ova 1e12'}
R218 ova ovb {val('R218') * 1.01:.5g}
R219 ovb 0 {val('R219') * 0.99:.5g}
C211 ovb 0 {val('C211') * 1.1:.4g}
Q202 shdn ovb 0 qn
.model qn npn(is=6.7f bf={bf} vaf=74 ikf=66m rb=10 rc=1 re=0.3 cje=4.5p cjc=3.6p tf=0.3n tr=240n)
Ven en 0 {v3}
R201 en shdn {val('R201') * 0.99:.5g}
R202 shdn 0 {val('R202') * 1.01:.5g}
C204 shdn 0 {val('C204') * 1.1:.4g}
* run = 1 while SHDN is above its threshold (lowest), 0 below: smooth 5 mV step
Brun run 0 V = {{ 0.5*(1 + tanh((V(shdn) - {thr})/5m)) }}
* SS: 10 uA charge while running, pulled down in shutdown (100 ohm assumed); peak current follows SS up to 1.25 V
Bss 0 ss I = {{ 10u*V(run)*(V(ss) < 2.2 ? 1 : 0) - (1 - V(run))*V(ss)/100 }}
Css ss 0 {val('C205'):.4g}
Bhv 0 hv I = {{ {p:.5g}*V(run)*pow(min(max(V(ss),0)/1.25, 1), 2)/max(V(hv), 5) }}
.options temp={tj}
.ic v(hv)={v0} v(ss)=2.2 v(shdn)={v3 * val('R202') / (val('R201') + val('R202')):.4g} v(ovb)=0 v(ova)=0
.tran 1u {tstop} 0 {'0.5u' if tstop < 0.02 else '5u'} uic
.control
run
meas tran vmax max v(hv)
meas tran vlast min v(hv) from={tstop * 0.5}
{'meas tran ttrip when v(shdn)=%g fall=1' % thr if trips else ''}
meas tran shmin min v(shdn)
echo "RESULT vmax=$&vmax"
echo "RESULT vmin2=$&vlast"
{'echo "RESULT ttrip=$&ttrip"' if trips else ''}
echo "RESULT shmin=$&shmin"
.endc
.end
""", p, cout
def main():
    keep = os.path.join(D, "out/sim/decks"); rows = []; ok = True
    ilim = 0.120 / (val("R207") * 0.99)
    # D202 heats nothing itself: 75 C = 40 C ambient + 35 K, more than the layout's thermal model gives at its place (README)
    cases = [("worst high: VBR max, D202 at 75 C", 209 * (1 + TC * 50), 40, 75, .3, ilim, 1.2, 110e3, .006),
             ("information: the same with D202 at 85 C", 209 * (1 + TC * 60), 40, 85, .3, ilim, 1.2, 110e3, .006),
             ("VBR max, 25 C", 209, 40, 25, .3, ilim, 1.2, 110e3, .006),
             ("nominal, 25 C", 199, 100, 25, 1.0, 0.110 / val("R207"), 1.0, 100e3, .02),
             ("lowest trip: VBR min, D202 at 0 C, high gain", 189 * (1 - TC * 25), 300, 0, 1.0, 0.1 / val("R207"), .8, 90e3, .02),
             ("hiccup for 0.4 s, nominal", 199, 100, 25, 1.0, 0.110 / val("R207"), 1.0, 100e3, .4)]
    for name, vbr, bf, tj, cd, il, lx, f, t in cases:
        dk, p, c = deck(vbr, bf, tj, cd, il, lx, f, t); r, _ = runner.run(dk, timeout=300, keep=os.path.join(keep, "ovp_%d.cir" % len(rows)))
        extra = p / f / (c * r["vmax"])                                # one more switching period after the threshold
        row = dict(case=name, vbr=round(vbr, 1), p_w=round(p, 2), cout_uf=round(c * 1e6, 2), trip_peak_v=round(r["vmax"] + extra, 1), low_v=round(r["vmin2"], 1), shdn_min=r["shmin"], t_trip_ms=round((r["ttrip"] or 0) * 1e3, 3))
        row["ok"] = r["ttrip"] is not None and 178 < row["trip_peak_v"] <= (230 if name.startswith("info") else 225); ok &= row["ok"]; rows.append(row)
    dk, p, c = deck(199, 100, 25, .3, ilim, 1.2, 110e3, .003, d202=False, trips=False); r, _ = runner.run(dk, timeout=300, keep=os.path.join(keep, "ovp_none.cir"))
    rows.append(dict(case="control: D202 missing, 3 ms", trip_peak_v=round(r["vmax"], 1), ok=r["vmax"] > 250)); ok &= rows[-1]["ok"]
    # no false trip: 178 V with D202 at its coldest and lowest, SHDN must stay high
    dk, p, c = deck(189 * (1 - TC * 25), 300, 0, 1.0, 0.0001, 1, 1e5, .01, v0=178, v3=3.2, trips=False); r, _ = runner.run(dk, timeout=300, keep=os.path.join(keep, "ovp_quiet.cir"))
    rows.append(dict(case="no trip at 178 V, VBR lowest", shdn_min=r["shmin"], ok=r["shmin"] > 2.7)); ok &= rows[-1]["ok"]
    # D202 failed short with HV down at 9 V input less a diode: Q202 must still hold SHDN under 0.4 V
    dk, p, c = deck(0.0, 40, 0, 1.0, 0.0001, 1, 1e5, .0005, v0=8.3); r, _ = runner.run(dk, timeout=300, keep=os.path.join(keep, "ovp_short.cir"))
    rows.append(dict(case="D202 shorted, HV 8.3 V: stays off", shdn_min=r["shmin"], ok=r["shmin"] < 0.4)); ok &= rows[-1]["ok"]
    for r in rows: print(("ok  " if r["ok"] else "FAIL"), json.dumps({k: v for k, v in r.items() if k != "ok"}))
    json.dump(rows, open(os.path.join(D, "out/sim/ovp.json"), "w"), indent=1); print("OVP", "pass" if ok else "FAIL"); return 0 if ok else 1
if __name__ == "__main__": sys.exit(main())
