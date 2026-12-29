"""heat_job.py <folder>: the heat sources of planarllc8 for tools/planar/heat3d.py, from sim/operating.json, one file per input voltage."""
import json, os, sys
op = json.load(open("../sim/operating.json")); r = op["R_80C_mohm"]
for p in op["points"]:
    if p["iout"] != 10 or p["vin"] not in (42, 56): continue
    k = p["T_copper_W"] / p["T_copper_dc_only_W"]; pri = k * p["Ipri_rms"] ** 2 * r["primary"] * 1e-3; s = (p["T_copper_W"] - pri) / 2
    f = p["f_kHz"] * 1e3; lo = p["Isec_rms"] ** 2 * .8e-3 + 1e-3 * 100; cr = p["Ipri_rms"] ** 2 * 1e-3; sn = 2 * 1e-9 * 24 ** 2 * f      # as operating.py splits other_W
    gp, gs = p["gate_pri_W"], p["gate_sr_W"]; own = p["other_W"] - lo - cr - sn - gs - (gp / .85 - 38e-9 * 12 * f)      # own: what the chips draw for themselves
    job = dict(core="E32/PLT32-3C95", spacer=.127, windings=os.path.abspath("../windings.py"), cu=[.07] * 8, dielectric=[(1.6 - .56) / 7] * 7, lift=.03, title="Planar LLC with E32 core and 8 layers, %d V in, 12 V 10 A out: %.1f W lost, 25 °C still air (model)" % (p["vin"], p["loss_W"]), cut_dy=7.0,
        cores=[dict(ref="T1", x=150., y=110., angle=270, kind="T", core_W=p["T_core_W"], turns=[["1", "2", pri], ["3", "4", s], ["4", "5", s]]), dict(ref="L1", x=106.4, y=110., angle=270, kind="L", core="E22/PLT22-3C95", spacer=.1016, core_W=p["L_core_W"], turns=[["1", "2", p["L_copper_W"]]])],
        spots={"Q1": p["Q_pri_W_each"], "Q2": p["Q_pri_W_each"], "Q3": p["Q_sr_W_each"], "Q4": p["Q_sr_W_each"], "U3": .5 * own + gp * .15 / .85, "U2": .1 * own + gp * .1, "U1": .2 * own, "R9": gp * .2, "R10": gp * .2, "U4": .2 * own + .5 * gs, "R13": .25 * gs, "R14": .25 * gs, "C16": cr, "R15": sn / 2, "R16": sn / 2}, spread=lo)
    json.dump(job, open("%s/job%d.json" % (sys.argv[1], p["vin"]), "w"), indent=1)
