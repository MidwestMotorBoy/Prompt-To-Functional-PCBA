"""design.py <core key> vin vout iout fsw_kHz ipk_limit_A rdc80_mohm [out.json]: does this 3-turn inductor suit this buck?
Ripple, flux, saturation at the chip's current limit, copper loss (DC + AC from the window field solve) and core loss."""
import sys, json, os
import numpy as np
from inductor import core
from window import mesh, solve, stack
key, vin, vout, io, f, ilim, rdc = sys.argv[1], *map(float, sys.argv[2:8]); f *= 1e3; c = core(key); N = 3
m, r = mesh(c, stack(c["window_h"] - 1.6 - .03), c["cutout"]["centre"][0] / 2 + .35, c["cutout"]["inner_max"] / 2 - .3, .015); T = [[0], [1, 2], [3]]
L0, R0, _ = solve(m, r, T, 1e3); z = [solve(m, r, T, f * h)[:2] for h in (1, 2, 3, 4)]
eddy = z[0][0] / L0; L = c["AL"] * N * N * 1e-9; D = vout / vin
o = dict(L_uH_maker=L * 1e6, L_uH_at_fsw=L * eddy * 1e6, AL_2d_model_nH=2 * L0 * c["depth"] * 1e-3 * 1e9 / N ** 2, Rac_over_Rdc=[round(x[1] / R0, 1) for x in z])
for tag, Lx in (("", L * eddy * (1 - c["AL_tol"])),):
    dI = vout * (1 - D) / (f * Lx); o["ripple_App"] = dI; o["peak_A"] = io + dI / 2
hs = np.arange(1, 5); In = dI * abs(np.sin(hs * np.pi * D)) / (np.pi ** 2 * hs ** 2 * D * (1 - D)) / np.sqrt(2)
o["P_dc_W"] = io ** 2 * rdc * 1e-3; o["P_ac_W_upper"] = float(sum(i * i * x[1] / R0 * rdc * 1e-3 for i, x in zip(In, z)))      # window ratio applied to the whole turn
dB = vout * (1 - D) / f / (N * c["Ae"] * 1e-6); o["dB_mT_pp"] = dB * 1e3
a, b = c["loss_ref"]; beta = 2.5; al = beta * np.log(a["B"] / b["B"]) / np.log(b["f"] / a["f"]) + np.log(b["typ_kW_m3"] / a["typ_kW_m3"]) / np.log(b["f"] / a["f"])
s = (f / a["f"]) ** al * (dB / 2 / a["B"]) ** beta; o["P_core_W_typ"] = s * a["typ_kW_m3"] * c["Ve"] * 1e-6; o["P_core_W_limit"] = s * a["max_W_set"]
Lhi = L * (1 + c["AL_tol"])
for n, i in (("full_load", o["peak_A"]), ("current_limit", ilim)): o["B_T_" + n] = Lhi * i / (N * c["Amin"] * 1e-6)
o["Bmax_T_100C"] = c["Bmax_T"]; o["saturates_at_limit"] = bool(o["B_T_current_limit"] > c["Bmax_T"])
print(json.dumps({k: (round(v, 4) if isinstance(v, float) else v) for k, v in o.items()}, indent=1))
if len(sys.argv) > 8: json.dump(o, open(sys.argv[8], "w"), indent=1)
