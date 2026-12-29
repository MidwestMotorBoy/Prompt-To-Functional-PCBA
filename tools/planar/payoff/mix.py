"""mix.py: board transformer plus bought resonant inductor? Prices the planarllc inductor (1.81 uH, sine, no DC) as a bought part, and the board area question."""
import numpy as np, model as M
L, IR, IP, F = 1.81, 7.105, 10.67, 150.6e3
print("board inductor in planarllc at 42 V in: 0.62 W copper + 0.31 W core = 0.93 W, 2.20 USD of core at 100, 9.5 cm2")
rows = []
for p in M.catalogue():
    n = p["n"]
    if not .85 * L < p["L"] / n < 1.15 * L or IP / n * 1.4 > p["Isat"]: continue
    ip, ir = IP / n, IR / n; R = p["Rdc"]; et = 2 * p["L"] * ip                      # volt-microseconds of the full swing
    if p["ferrite"]: core = M.material("3C95", F, .35 * ip / p["Isat"]) * 1.5 * p["vol"] * .5e-6
    else: core = np.exp(M.FC[0] + M.FC[1] * np.log(p["L"]) + M.FC[2] * np.log(p["vol"])) * (F * .72) ** .188 * (et * 100) ** 2.118 * F * 1e-14
    k1 = np.exp(M.FK[0] + M.FK[1] * np.log(p["L"]) + M.FK[2] * np.log(p["vol"])); lo = ir ** 2 * R; hi = ir ** 2 * R * max(1, k1 * np.sqrt(F) * 8)   # K1 is per square of the peak-to-peak ripple; a sine of that ripple has 1/8 of it as rms squared
    rows.append((n * (core + hi), n * (core + lo), n * core, p["mpn"], p["area"], p["h"], p["usd"], p["ferrite"]))
for f, n in ((True, "ferrite"), (False, "moulded")):
    print(n); [print("  %.2f W (%.2f if the wire had no AC loss, core %.2f)  %-26s %.1f cm2  h %s  USD %s" % r[:7]) for r in sorted(r for r in rows if r[7] == f)[:4]]
print("board price at 100 pieces, 57 cm2 (planarllc) and 30 cm2 (planarbuck): " + "; ".join("%s %.2f / %.2f" % (k, v * 57, v * 30) for k, v in M.AREA_USD.items()))
