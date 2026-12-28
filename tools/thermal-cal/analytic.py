"""analytic.py [--build]
Known-answer cases for tools/copper/thermal.py, to separate solver/grid error from physics error. Each case is a real
.kicad_pcb (make_coupon.py), dumped by cu_dump.py and solved by thermal.py's own command line, 10 W on U1.
  plate   100 x 100 mm, 1 oz copper over the whole top, heat over a 98 x 98 mm pad: rise = P / (2 h A)
  fin     2 mm x 160 mm strip, 1 oz copper full width, heat over a 2 x 1 mm pad at the middle: infinite-fin solution
          for a source of half-length b: T0 = q'/(H') (1 - exp(-m b)), q' = P/(2b), H' = 2 h w, m = sqrt(H'/G')
  disc    200 x 200 mm, 1 oz copper all over, heat over a 4 x 4 mm pad at the centre: convecting sheet,
          T(0) = q/(2 pi g) * integral over the pad of K0(m r) dA, g = k_cu t + k_fr4 t_b, m = sqrt(2h/g)
For every case also the energy balance: the mean rise must be P / (2 h A_board).
The analytic answers use the copper as filled by KiCad (read back from the board), so the zone filler's edge
clearance does not count as model error. Grid: --step=0.25,0.5,1 for the sensitivity check (default 0.5)."""
import sys, os, json, math, subprocess
import numpy as np
from scipy import integrate, special
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import run_cal
from run_cal import COPPER
sys.path.insert(0, COPPER); from dc_score import load_copper
WORK = os.environ.get("THERMAL_CAL_WORK", "/home/user/work/thermal-cal/run") + "_analytic"
run_cal.WORK = WORK
T1 = 0.035; KCU, KFR4 = 385.0, 0.3; H = 10.0; P = 10.0
L2 = [{"name": "F.Cu", "t_mm": T1}, {"name": "B.Cu", "t_mm": T1}]
TB = (2 * T1 + 1.4) * 1e-3          # thermal.py's board thickness: copper of every layer + 1.4 mm
CASES = [dict(name="an_plate", board=[100, 100], thick_mm=1.6, layers=L2, pad=[98, 98], copper=[{"layer": "F.Cu", "w": 100, "h": 100}]),
         dict(name="an_fin", board=[2, 160], thick_mm=1.6, layers=L2, pad=[2, 1], copper=[{"layer": "F.Cu", "w": 2, "h": 160}]),
         dict(name="an_disc", board=[200, 200], thick_mm=1.6, layers=L2, pad=[4, 4], copper=[{"layer": "F.Cu", "w": 200, "h": 200}])]

def cu_area(name):
    Z, _, _ = load_copper(os.path.join(WORK, "boards", name + ".kicad_pcb")); a = 0.0; xs = []; ys = []
    for z in Z:
        x = np.array([q[0] for q in z["pts"]]); y = np.array([q[1] for q in z["pts"]]); xs += list(x); ys += list(y)
        a += 0.5 * abs(np.dot(x, np.roll(y, 1)) - np.dot(y, np.roll(x, 1)))
    return a, (min(xs), max(xs), min(ys), max(ys))

def exact(c):
    W, Hh = c["board"]; A = W * Hh * 1e-6; a_cu, bb = cu_area(c["name"])
    mean = P / (2 * H * A)
    if c["name"] == "an_plate": return dict(peak=P / (2 * H * A), mean=mean, note=f"copper {a_cu:.0f} mm2 of {W*Hh:.0f}")
    if c["name"] == "an_fin":
        wcu = (bb[1] - bb[0]) * 1e-3; w = W * 1e-3; G = KCU * T1 * 1e-3 * wcu + KFR4 * TB * w; Hp = 2 * H * w; m = math.sqrt(Hp / G)
        b = 0.5e-3; q = P / (2 * b); return dict(peak=q / Hp * (1 - math.exp(-m * b)), mean=mean, note=f"copper width {wcu*1e3:.2f} mm, 1/m = {1e3/m:.1f} mm")
    if c["name"] == "an_disc":
        g = KCU * T1 * 1e-3 + KFR4 * TB; m = math.sqrt(2 * H / g); a = 2e-3; q = P / (2 * a) ** 2
        # integral of K0 over the square, by symmetry 8 x the triangle 0 <= y <= x <= a, in polar form
        f = lambda th: integrate.quad(lambda r: special.k0(m * r) * r, 0, a / math.cos(th))[0]
        I = 8 * integrate.quad(f, 0, math.pi / 4)[0]
        return dict(peak=q / (2 * math.pi * g) * I, mean=mean, note=f"1/m = {1e3/m:.1f} mm")

def main():
    opt = dict((x[2:].split("=", 1) + [""])[:2] for x in sys.argv[1:] if x.startswith("--"))
    cases = [dict(spec=s, curve="analytic") for s in CASES]
    if "build" in opt: run_cal.build(cases)
    steps = [float(x) for x in opt.get("step", "0.5").split(",")]; out = []
    for c in cases:
        e = exact(c["spec"])
        for st in steps:
            _, r = run_cal.run_one(c, H, 0.3, 385.0, st)
            out.append(dict(case=c["spec"]["name"], step_mm=st, model_peak_K=round(r["rise_per_W"] * P, 2), exact_peak_K=round(e["peak"], 2),
                            peak_err_pct=round(100 * (r["rise_per_W"] * P / e["peak"] - 1), 2), model_mean_K=round(r["mean_per_W"] * P, 2),
                            exact_mean_K=round(e["mean"], 2), note=e["note"]))
            print(json.dumps(out[-1]))
    json.dump(out, open(os.path.join(WORK, "analytic.json"), "w"), indent=1)

if __name__ == "__main__":
    main()
