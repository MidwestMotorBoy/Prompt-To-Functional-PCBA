"""analytic_ml.py [--step=0.25,0.5,1]
Known-answer cases for tools/copper/thermal.py's multilayer model (in-process thermal.Board, the CLI's code), on the
coupons analytic.py built (<work>_analytic/boards: run analytic.py --build first). 2-layer boards, copper on F.Cu
only, so the board is two coupled sheets: top g1 = k_cu t + k_in d/2, bottom g2 = k_in d/2 (per square), coupled by
c = k_z / d per area, each face losing h (radiation off, h = 10 both faces, k_in = k_z = 0.3, so only the solver and
grid are tested, not the physics). Exact answers for two coupled sheets by splitting into the two eigen-modes
(s = -m1^2, -m2^2 roots of (g1 s + h + c)(g2 s + h + c) - c^2), each a one-sheet Green's function:
  plate   uniform heat: T_top = q (h + c) / (h (h + 2 c)), board mean (both layers) = P / (2 h A)
  fin     2 mm strip, 1 mm source: T(0) = q' sum_j a_j (1 - exp(-m_j b)) / m_j^2
  disc    4 x 4 mm source on a 200 mm sheet: T(0) = q / (2 pi) sum_j a_j * integral over the pad of K0(m_j r) dA
  with a_j the residues of (g2 s + h + c) / ((g1 s + h + c)(g2 s + h + c) - c^2).
Also energy balance (surface loss / heat in - 1) and the lowest rise (must be > 0). Writes analytic_results_ml.json."""
import sys, os, json, math
import numpy as np
from scipy import integrate, special
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(HERE, "..", "copper")); sys.path.insert(0, HERE)
import thermal
from analytic import cu_area, CASES, WORK
H, P = 10.0, 10.0; PAR = dict(h_top=H, h_bottom=H, c_conv=1.0, eps=0.0, k_in=0.3, k_z=0.3)

def modes(g1, g2, c, h):
    A, Bq, Cq = g1 * g2, (g1 + g2) * (h + c), (h + c) ** 2 - c ** 2
    r = np.roots([A, Bq, Cq]); m2 = -r.real          # s = -m^2
    N = lambda s: g2 * s + h + c
    a = [N(-m2[0]) / (A * (m2[1] - m2[0])), N(-m2[1]) / (A * (m2[0] - m2[1]))]
    return list(zip(a, np.sqrt(m2)))

def exact(s, D):
    t, diel, dz, thick = thermal.stack_geometry(D); d = diel[0]; t1 = t[0]; kin, kz = PAR["k_in"], PAR["k_z"]
    W, Hh = s["board"]; A = W * Hh * 1e-6; a_cu, bb = cu_area(s["name"]); c = kz / d
    if s["name"] == "an_plate":
        q = P / A; return dict(peak=q * (H + c) / (H * (H + 2 * c)), mean=P / (2 * H * A), note=f"two sheets, c = {c:.0f} W/m2K")
    if s["name"] == "an_fin":
        wcu = (bb[1] - bb[0]) * 1e-3; w = W * 1e-3; G1 = 385.0 * t1 * wcu + kin * d / 2 * w; G2 = kin * d / 2 * w
        b = 0.5e-3; qp = P / (2 * b); M = modes(G1, G2, c * w, H * w)
        return dict(peak=qp * sum(a * (1 - math.exp(-m * b)) / m ** 2 for a, m in M), mean=P / (2 * H * A), note=f"modes 1/m = {', '.join(f'{1e3/m:.1f}' for _, m in M)} mm")
    if s["name"] == "an_disc":
        g1 = 385.0 * t1 + kin * d / 2; g2 = kin * d / 2; M = modes(g1, g2, c, H); a = 2e-3; q = P / (2 * a) ** 2; tot = 0.0
        for al, m in M:
            f = lambda th: integrate.quad(lambda r: special.k0(m * r) * r, 0, a / math.cos(th), limit=200)[0]
            tot += al * 8 * integrate.quad(f, 0, math.pi / 4)[0]
        return dict(peak=q / (2 * math.pi) * tot, mean=P / (2 * H * A), note=f"modes 1/m = {', '.join(f'{1e3/m:.1f}' for _, m in M)} mm")

def main():
    opt = dict((x[2:].split("=", 1) + [""])[:2] for x in sys.argv[1:] if x.startswith("--"))
    steps = [float(x) for x in opt.get("step", "0.5").split(",")]; out = []
    for s in CASES:
        D = json.load(open(os.path.join(WORK, "boards", s["name"] + ".json"))); e = exact(s, D)
        for st in steps:
            W, Hh = s["board"]; loss = np.zeros((int(math.ceil((Hh + 2) / st)), int(math.ceil((W + 2) / st))))
            B = thermal.Board(os.path.join(WORK, "boards", s["name"] + ".kicad_pcb"), D, {"heat": {"U1": {"w": P}}}, loss, -1.0, -1.0, st)
            T3, info = B.solve(**PAR); L, m, _ = B.heat["U1"]; ins = B.inside > 0.5
            pk = float(T3[L][m > 0].max()); mean = float(T3[:, ins].mean())
            out.append(dict(case=s["name"], step_mm=st, model_peak_K=round(pk, 2), exact_peak_K=round(e["peak"], 2), peak_err_pct=round(100 * (pk / e["peak"] - 1), 2),
                            model_mean_K=round(mean, 2), exact_mean_K=round(e["mean"], 2), energy_balance_pct=round(100 * (info["surface_loss_W"] / info["heat_in_W"] - 1), 4),
                            min_rise_K=round(float(T3[:, ins].min()), 5), note=e["note"]))
            print(json.dumps(out[-1]), flush=True)
    json.dump(out, open(os.path.join(HERE, "analytic_results_ml.json"), "w"), indent=1)

if __name__ == "__main__":
    main()
