"""thermal.py <board.kicad_pcb, filled> <cu_dump.json> <constraints.json> <lossmap.npz from dc_score.py> [out.json] [--png=map.png]
          [--model=multilayer|sheet] [--h_top=..] [--h_bottom=..] [--h=both] [--eps=0.9] [--k_in=..] [--k_z=0.3] [--ta=25]
          [--plating=0.025] [--c_conv=..] [--nets=0]
Board temperature rise from the power copper's own loss and the parts' declared heat (constraints["heat"], written
by heat() in the circuit code), spread by the copper.

DEFAULT MODEL "multilayer" (2026-12-26, calibrated in tools/thermal-cal, see calibration.json):
- one node grid per copper layer of cu_dump's stack-up, on dc_score's loss-map grid (0.5 mm);
- in-plane conduction per layer: copper fill fraction (zones, tracks with round ends, pads, via lands; 0.1 mm raster)
  x K_CU x layer thickness, plus FR-4 in-plane (k_in) x half of each adjacent dielectric. Copper conducts across a
  cell face only when both cells' dominant net (by copper area) is the same, so a 0.2 mm clearance between a hot
  pad and another net's pour is not a copper short (--nets=0: merge all nets, as the sheet model does; it reads
  hot spots on fine-pitch parts 25-40 % low on PD Tap / Monolith);
- vertical coupling of adjacent layers: FR-4 through-plane k_z x cell area / dielectric thickness (from the
  stack-up z positions), plus plated barrels of vias and plated holes, K_CU x pi t (d + t) / layer distance,
  t = 0.025 mm;
- surface loss only from the two outer layers: convection h_top / h_bottom plus radiation
  eps sigma ((Ta + dT)^4 - Ta^4), linearised per cell and iterated to |change| < 0.05 % (edges adiabatic);
- a part's heat enters its own layer under its pads, shared by pad area (pads with no net, or on a net KiCad calls unconnected-(...), are skipped when the
  part has netted pads; constraints heat entry may name "pads": ["1", "3"] by number);
- copper loss from the loss map is split over the layers at each cell by their copper conductance.
Calibrated parameters (CAL below, fitted 2026-12-26): convection 10 / 8 W/m2K x c_conv 1.027, eps 0.9, k_in 0.963,
k_z 0.3 W/mK, plating 0.025 mm.

Error bar it supports (vendor theta-JA data, 64 boards, tools/thermal-cal/README.md): 19 % RMS on the fit set (n 30,
worst +38 %), 17.5 % on the check set (n 34: small copper over larger far-layer copper; 4-layer boards within 13 %).
Quote the rise of the board under a part's pad as model x (1 +- 0.19) (one sigma; bare board, still air, 25 C) and add
the part's own theta-JC x P for the junction. It still cannot do: enclosures / sealed boxes (Monolith is sealed:
absolute numbers there are a bare-board figure, compare boards only), forced air, board orientation, contact to a
chassis or heat sink; heat leaving through the leads or the package body (copper near pad size reads +20 to +37 %
high, 1 in2 -20 to -27 %: the curve over copper area is too steep); a die node joining several pads (heat is shared by
pad area, so the split over a leaded part's pins is an input guess); a small heated pad not joined to copper is
grid-sensitive (up to +28 % at 0.25 mm); sub-cell net detail (a thin track inside a cell dominated by another net's
pour loses its own copper path there).

LEGACY MODEL "--model=sheet": the board as one isothermal-through-thickness sheet, h = 10 both faces, no radiation,
k_FR4 0.3 over the full thickness. Kept unchanged (bit for bit) to reproduce old grades; it reads about 1.5x high
against vendor data and has no layer-to-layer drop.

Output JSON: h_W_per_m2K (top convection), heat_W, copper_loss_W, max_rise_K, at, mean_rise_K, parts (highest rise
under each heated part's pads, on its layer); multilayer adds model, params, layer_max_K, layer_mean_K,
parts_layer, surface_loss_W, energy_balance_pct, iterations, seconds."""
import sys, os, json
import numpy as np, scipy.sparse as sp, scipy.sparse.linalg as sla
from PIL import Image, ImageDraw
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from dc_score import load_copper

K_CU, K_FR4 = 385.0, 0.3

def sheet_main():
    a = [x for x in sys.argv[1:] if not x.startswith("--")]; opt = dict(x[2:].split("=", 1) for x in sys.argv[1:] if x.startswith("--"))
    pcb, dump, cons, lm = a[:4]; outf = a[4] if len(a) > 4 else None; h = float(opt.get("h", 10.0))
    D = json.load(open(dump)); C = json.load(open(cons)); M = np.load(lm); st = float(M["step"]); x0, y0 = float(M["x0"]), float(M["y0"])
    Hh, Ww = M["loss"].shape; Z, T, V = load_copper(pcb); fine = 5      # fill fractions from a 0.1 mm raster
    P = lambda x, y: ((x - x0) / st * fine, (y - y0) / st * fine)
    thick = {s["layer"]: s["t_mm"] for s in D["stackup"]}; board_t = sum(s["t_mm"] for s in D["stackup"]) + 1.4
    out_im = Image.new("L", (Ww * fine, Hh * fine), 0); ImageDraw.Draw(out_im).polygon([P(*q) for q in D["outline"][0]["ring"]], fill=1)
    inside = np.array(out_im, bool).reshape(Hh, fine, Ww, fine).mean(axis=(1, 3))
    gs = K_FR4 * board_t * 1e-3 * inside      # W/K per square
    for L in D["layers"]:
        im = Image.new("L", (Ww * fine, Hh * fine), 0); d = ImageDraw.Draw(im)
        for z in Z:
            if z["layer"] == L and len(z["pts"]) > 2: d.polygon([P(*q) for q in z["pts"]], fill=1)
        for t in T:
            if t["layer"] == L: d.line([P(*t["a"]), P(*t["b"])], fill=1, width=max(1, int(t["w"] / st * fine)))
        for p in D["pads"]:
            for r in p["shapes"].get(L, []): d.polygon([P(*q) for q in r["ring"]], fill=1)
        frac = np.array(im, float).reshape(Hh, fine, Ww, fine).mean(axis=(1, 3))
        gs = gs + K_CU * thick.get(L, 0.035) * 1e-3 * frac * inside
    # heat sources
    q = M["loss"].copy(); parts = {}
    for ref, hv in C.get("heat", {}).items():
        fp = next((f for f in D["fps"] if f["ref"] == ref), None)
        if fp is None: continue
        pads = [r for p in D["pads"] if p["ref"] == ref for r in p["shapes"].get(fp["layer"], [])]
        im = Image.new("L", (Ww * fine, Hh * fine), 0); d = ImageDraw.Draw(im)
        for r in pads: d.polygon([P(*qq) for qq in r["ring"]], fill=1)
        m = np.array(im, float).reshape(Hh, fine, Ww, fine).mean(axis=(1, 3))
        if m.sum() > 0: q += hv["w"] * m / m.sum(); parts[ref] = m > 0
    n = Hh * Ww; idx = np.arange(n).reshape(Hh, Ww); rows, cols, vals = [], [], []
    for (a1, b1) in ((idx[:, :-1], idx[:, 1:]), (idx[:-1, :], idx[1:, :])):
        ga, gb = gs.ravel()[a1.ravel()], gs.ravel()[b1.ravel()]; g = np.where((ga > 0) & (gb > 0), 2 * ga * gb / (ga + gb + 1e-30), 0.0)
        rows += [a1.ravel(), b1.ravel(), a1.ravel(), b1.ravel()]; cols += [b1.ravel(), a1.ravel(), a1.ravel(), b1.ravel()]; vals += [-g, -g, g, g]
    conv = 2 * h * (st * 1e-3) ** 2 * inside.ravel() + 1e-12
    G = sp.coo_matrix((np.concatenate(vals), (np.concatenate(rows), np.concatenate(cols))), shape=(n, n)).tocsr() + sp.diags(conv)
    dT = sla.spsolve(G.tocsc(), q.ravel()).reshape(Hh, Ww) * (inside > 0)
    k = int(np.argmax(dT)); res = dict(h_W_per_m2K=h, heat_W=round(float(q.sum()), 2), copper_loss_W=round(float(M["loss"].sum()), 2),
                                        max_rise_K=round(float(dT.max()), 1), at=(round(x0 + (k % Ww + 0.5) * st, 1), round(y0 + (k // Ww + 0.5) * st, 1)),
                                        mean_rise_K=round(float(dT[inside > 0.5].mean()), 1), parts={r: round(float(dT[m].max()), 1) for r, m in sorted(parts.items())})
    print(json.dumps(res))
    if outf: json.dump(res, open(outf, "w"), indent=1)
    if "png" in opt:
        v = np.clip(dT / max(dT.max(), 1e-9), 0, 1); rgb = np.stack([v * 255, (1 - abs(v - 0.5) * 2) * 200, (1 - v) * 255], -1).astype(np.uint8)
        rgb[inside < 0.5] = 250; Image.fromarray(rgb).resize((Ww * 6, Hh * 6), Image.NEAREST).save(opt["png"])

# ---------------------------------------------------------------- multilayer model (default since 2026-12-26)
SIGMA = 5.670e-8
MODEL_ML = "multilayer 2026-12-26"
CAL = dict(h_top=10.0, h_bottom=8.0, c_conv=1.027, eps=0.9, k_in=0.963, k_z=0.3, plating=0.025, ta=25.0)   # see tools/thermal-cal/calibration.json
FIT_RMS = 0.19          # fit-set RMS of the calibration (fraction, n = 30); check set 0.175 (n = 34)

def raster_layers(D, Z, T, V, x0, y0, st, Hh, Ww, fine=5, nets=False):
    """inside fraction of each cell, copper fill fraction per layer, via / plated-hole list (x, y, drill, layer span);
    with nets=True also the dominant net of each cell per layer (0 = no copper)."""
    P = lambda x, y: ((x - x0) / st * fine, (y - y0) / st * fine)
    out_im = Image.new("L", (Ww * fine, Hh * fine), 0); dr = ImageDraw.Draw(out_im)
    for o in D["outline"]:
        dr.polygon([P(*q) for q in o["ring"]], fill=1)
        for hole in o.get("holes", []): dr.polygon([P(*q) for q in hole], fill=0)
    red = lambda im: np.array(im, float).reshape(Hh, fine, Ww, fine).mean(axis=(1, 3))
    inside = red(out_im); Ls = D["layers"]; li = {L: i for i, L in enumerate(Ls)}
    barrels = []
    for v in V:
        span = [li[L] for L in v["layers"] if L in li]
        if len(span) >= 2: barrels.append((v["x"], v["y"], v["drill"], min(span), max(span), v["size"]))
    for p in D["pads"]:
        if p.get("drill", 0) and not p.get("npth"): barrels.append((p["x"], p["y"], float(p["drill"]), 0, len(Ls) - 1, 0.0))
    frac, dom = [], []
    nid = {}
    if nets:
        for n in sorted({z["net"] for z in Z} | {t["net"] for t in T} | {p["net"] for p in D["pads"]} | {v["net"] for v in V}): nid[n] = len(nid) + 1
    vnet = [v["net"] for v in V if len([L for L in v["layers"] if L in li]) >= 2]
    for i, L in enumerate(Ls):
        im = Image.new("I" if nets else "L", (Ww * fine, Hh * fine), 0); d = ImageDraw.Draw(im); col = (lambda n: nid[n]) if nets else (lambda n: 1)
        for z in Z:
            if z["layer"] == L and len(z["pts"]) > 2: d.polygon([P(*q) for q in z["pts"]], fill=col(z["net"]))
        for t in T:
            if t["layer"] == L:
                a, b = P(*t["a"]), P(*t["b"]); w = t["w"] / st * fine; d.line([a, b], fill=col(t["net"]), width=max(1, int(round(w))))
                for q in (a, b): d.ellipse([q[0] - w / 2, q[1] - w / 2, q[0] + w / 2, q[1] + w / 2], fill=col(t["net"]))
        for p in D["pads"]:
            for r in p["shapes"].get(L, []): d.polygon([P(*q) for q in r["ring"]], fill=col(p["net"]))
        for j, (x, y, dd, a0, a1, size) in enumerate(barrels):
            if a0 <= i <= a1 and size > 0:
                c = P(x, y); w = size / st * fine; d.ellipse([c[0] - w / 2, c[1] - w / 2, c[0] + w / 2, c[1] + w / 2], fill=col(vnet[j]))
        a = np.array(im)
        frac.append(red(a > 0) * inside)
        if nets:
            b = np.sort(a.reshape(Hh, fine, Ww, fine).transpose(0, 2, 1, 3).reshape(Hh * Ww, fine * fine), axis=1)
            best = np.zeros(Hh * Ww, np.int64); bc = np.zeros(Hh * Ww, np.int64)
            for v in np.unique(b):
                if v == 0: continue
                c = (b == v).sum(1); k = c > bc; best[k] = v; bc[k] = c[k]
            dom.append(best.reshape(Hh, Ww))
    return inside, np.array(frac), barrels, (np.array(dom) if nets else None)

def stack_geometry(D):
    """per copper layer: thickness, centre z; dielectric thickness between adjacent layers (from z, else even split)."""
    st = {s["layer"]: s for s in D["stackup"]}; Ls = D["layers"]
    t = np.array([st.get(L, {}).get("t_mm", 0.035) for L in Ls]) * 1e-3
    if all("z_mm" in st.get(L, {}) for L in Ls) and len(Ls) > 1:
        z = np.array([st[L]["z_mm"] for L in Ls]) * 1e-3; thick = z[-1] + t[-1] / 2
        diel = np.maximum(np.diff(z) - (t[:-1] + t[1:]) / 2, 1e-5); dz = np.diff(z)
    else:
        thick = 1.6e-3; n = max(len(Ls) - 1, 1); diel = np.full(len(Ls) - 1, (thick - t.sum()) / n); dz = diel + (t[:-1] + t[1:]) / 2
    return t, diel, dz, thick

def heat_masks(D, C, x0, y0, st, Hh, Ww, fine=5):
    """per heated part: (layer index, pad mask by area fraction, watts)."""
    P = lambda x, y: ((x - x0) / st * fine, (y - y0) / st * fine); li = {L: i for i, L in enumerate(D["layers"])}; out = {}
    for ref, hv in C.get("heat", {}).items():
        fp = next((f for f in D["fps"] if f["ref"] == ref), None)
        if fp is None or fp["layer"] not in li: continue
        mine = [p for p in D["pads"] if p["ref"] == ref and p["shapes"].get(fp["layer"])]
        if hv.get("pads"): mine = [p for p in mine if str(p["num"]) in {str(x) for x in hv["pads"]}]
        else: mine = [p for p in mine if p.get("net") and not p["net"].startswith("unconnected-(")] or mine      # no heat into open pads
        im = Image.new("L", (Ww * fine, Hh * fine), 0); d = ImageDraw.Draw(im)
        for p in mine:
            for r in p["shapes"][fp["layer"]]: d.polygon([P(*qq) for qq in r["ring"]], fill=1)
        m = np.array(im, float).reshape(Hh, fine, Ww, fine).mean(axis=(1, 3))
        if m.sum() > 0: out[ref] = (li[fp["layer"]], m, float(hv["w"]))
    return out

class Board:
    """geometry of one board on the loss-map grid; solve() can be called for many parameter sets."""
    def __init__(self, pcb, D, C, loss, x0, y0, st, nets=True):
        self.D, self.st, self.x0, self.y0 = D, st, x0, y0; self.loss = np.asarray(loss, float); Hh, Ww = self.loss.shape
        Z, T, V = load_copper(pcb) if isinstance(pcb, str) else pcb
        self.inside, self.frac, self.barrels, self.dom = raster_layers(D, Z, T, V, x0, y0, st, Hh, Ww, nets=nets)
        self.t, self.diel, self.dz, self.thick = stack_geometry(D); self.heat = heat_masks(D, C, x0, y0, st, Hh, Ww)
        self.nL = len(D["layers"]); self.shape = (Hh, Ww)

    def solve(self, h_top=None, h_bottom=None, c_conv=None, eps=None, k_in=None, k_z=None, plating=None, ta=None, tol=5e-4, itmax=40):
        p = dict(CAL); p.update({k: v for k, v in dict(h_top=h_top, h_bottom=h_bottom, c_conv=c_conv, eps=eps, k_in=k_in, k_z=k_z,
                                                         plating=plating, ta=ta).items() if v is not None})
        Hh, Ww = self.shape; nL = self.nL; n = Hh * Ww; N = n * nL; A = (self.st * 1e-3) ** 2; ins = self.inside
        # in-plane sheet conductance per layer, W/K per square
        half = np.zeros(nL); half[:-1] += self.diel / 2; half[1:] += self.diel / 2
        if nL == 1: half[0] = self.thick - self.t[0]
        gcu = [(K_CU * self.t[i] * self.frac[i]).ravel() for i in range(nL)]; gfr = [(p["k_in"] * half[i] * ins).ravel() for i in range(nL)]
        idx = np.arange(n).reshape(Hh, Ww); R, Cc, Vv = [], [], []
        def link(a, b, g):
            R.extend([a, b, a, b]); Cc.extend([b, a, a, b]); Vv.extend([-g, -g, g, g])
        for i in range(nL):
            for (a1, b1) in ((idx[:, :-1].ravel(), idx[:, 1:].ravel()), (idx[:-1, :].ravel(), idx[1:, :].ravel())):
                ga, gb = gcu[i][a1] + gfr[i][a1], gcu[i][b1] + gfr[i][b1]
                if self.dom is not None:      # copper conducts across a cell face only within one net (dominant net of each cell)
                    dn = self.dom[i].ravel(); same = dn[a1] == dn[b1]
                    ga = np.where(same, ga, gfr[i][a1]); gb = np.where(same, gb, gfr[i][b1])
                g = np.where((ga > 0) & (gb > 0), 2 * ga * gb / (ga + gb + 1e-30), 0.0); k = g > 0
                link(a1[k] + i * n, b1[k] + i * n, g[k])
        gv = np.zeros((max(nL - 1, 0), n))
        for i in range(nL - 1): gv[i] = p["k_z"] * A / self.diel[i] * ins.ravel()
        tp = p["plating"] * 1e-3
        for (x, y, d, a0, a1, _) in self.barrels:
            ix, iy = int((x - self.x0) / self.st), int((y - self.y0) / self.st)
            if not (0 <= ix < Ww and 0 <= iy < Hh): continue
            ab = np.pi * tp * (d * 1e-3 + tp)
            for i in range(a0, a1): gv[i, iy * Ww + ix] += K_CU * ab / self.dz[i]
        for i in range(nL - 1):
            k = gv[i] > 0; c = np.nonzero(k)[0]; link(c + i * n, c + (i + 1) * n, gv[i][k])
        G0 = sp.coo_matrix((np.concatenate(Vv), (np.concatenate(R), np.concatenate(Cc))), shape=(N, N)).tocsr()
        # sources
        q = np.zeros((nL, n)); cu = np.array([K_CU * self.t[i] * self.frac[i].ravel() for i in range(nL)]); s = cu.sum(0)
        w = np.where(s > 0, cu / np.where(s > 0, s, 1), 1.0 / nL); q += w * self.loss.ravel()
        for ref, (L, m, W) in self.heat.items(): q[L] += W * m.ravel() / m.sum()
        q = q.ravel()
        # surfaces: outer layers only
        Ta = p["ta"] + 273.15; aS = A * ins.ravel(); hc = [p["h_top"] * p["c_conv"], p["h_bottom"] * p["c_conv"]]
        surf = [0, nL - 1]; dT = np.zeros(N); it = 0
        while True:
            diag = np.zeros(N) + 1e-12 * A
            hr = []
            for j, L in enumerate(surf):
                Ts = Ta + np.maximum(dT[L * n:(L + 1) * n], 0); h = p["eps"] * SIGMA * (Ts ** 2 + Ta ** 2) * (Ts + Ta); hr.append(h)
                diag[L * n:(L + 1) * n] += (hc[j] + h) * aS
            Ak = (G0 + sp.diags(diag)).tocsc()
            if it == 0: lu = sla.splu(Ak, permc_spec="MMD_AT_PLUS_A"); new = lu.solve(q)      # factor once
            else:       # later passes change only the surface diagonal: CG preconditioned by the first factor
                new, info = sla.cg(Ak, q, x0=dT, rtol=1e-11, maxiter=500, M=sla.LinearOperator(Ak.shape, lu.solve))
                if info != 0: lu = sla.splu(Ak, permc_spec="MMD_AT_PLUS_A"); new = lu.solve(q)
            it += 1
            ch = np.abs(new - dT).max() / max(np.abs(new).max(), 1e-12); dT = new
            if ch < tol or it >= itmax: break
        T3 = dT.reshape(nL, Hh, Ww) * (ins > 0)
        loss_s = 0.0
        for j, L in enumerate(surf):
            x = np.maximum(T3[L].ravel(), 0); loss_s += float(np.sum(aS * (hc[j] * x + p["eps"] * SIGMA * ((Ta + x) ** 4 - Ta ** 4))))
        return T3, dict(p, iterations=it, heat_in_W=float(q.sum()), surface_loss_W=loss_s)

def ml_main():
    import time
    t0 = time.time()
    a = [x for x in sys.argv[1:] if not x.startswith("--")]; opt = dict(x[2:].split("=", 1) for x in sys.argv[1:] if x.startswith("--"))
    pcb, dump, cons, lm = a[:4]; outf = a[4] if len(a) > 4 else None
    D = json.load(open(dump)); C = json.load(open(cons)); M = np.load(lm); st = float(M["step"]); x0, y0 = float(M["x0"]), float(M["y0"])
    kw = {k: float(opt[k]) for k in ("h_top", "h_bottom", "c_conv", "eps", "k_in", "k_z", "plating", "ta") if k in opt}
    if "h" in opt: kw["h_top"] = kw["h_bottom"] = float(opt["h"]); kw.setdefault("c_conv", 1.0)
    B = Board(pcb, D, C, M["loss"], x0, y0, st, nets=opt.get("nets", "1") == "1"); T3, info = B.solve(**kw); Hh, Ww = B.shape; ins = B.inside > 0.5; Ls = D["layers"]
    mx = T3.max(axis=0); k = int(np.argmax(mx)); parts, parts_layer = {}, {}
    for ref, (L, m, W) in sorted(B.heat.items()):
        parts[ref] = round(float(T3[L][m > 0].max()), 1); parts_layer[ref] = Ls[L]
    hin, hs = info["heat_in_W"], info["surface_loss_W"]
    res = dict(h_W_per_m2K=round(info["h_top"] * info["c_conv"], 2), heat_W=round(hin, 2), copper_loss_W=round(float(M["loss"].sum()), 2),
               max_rise_K=round(float(mx.max()), 1), at=(round(x0 + (k % Ww + 0.5) * st, 1), round(y0 + (k // Ww + 0.5) * st, 1)),
               mean_rise_K=round(float(T3[:, ins].mean()), 1), parts=parts, model=MODEL_ML,
               params={k2: round(float(info[k2]), 4) for k2 in ("h_top", "h_bottom", "c_conv", "eps", "k_in", "k_z", "plating", "ta")} | {"nets": B.dom is not None},
               layer_max_K={L: round(float(T3[i].max()), 1) for i, L in enumerate(Ls)},
               layer_mean_K={L: round(float(T3[i][ins].mean()), 1) for i, L in enumerate(Ls)}, parts_layer=parts_layer,
               surface_loss_W=round(hs, 3), energy_balance_pct=round(100 * (hs / hin - 1), 3) if hin else 0.0,
               min_rise_K=round(float(T3[:, ins].min()), 3), iterations=info["iterations"],
               error_bar=(f"board under pad: model x (1 +- {FIT_RMS:.2f}) (1 sigma, bare board, still air); add theta-JC x P for a junction" if FIT_RMS else None),
               seconds=round(time.time() - t0, 2))
    print(json.dumps(res))
    if outf: json.dump(res, open(outf, "w"), indent=1)
    if "png" in opt:
        v = np.clip(mx / max(mx.max(), 1e-9), 0, 1); rgb = np.stack([v * 255, (1 - abs(v - 0.5) * 2) * 200, (1 - v) * 255], -1).astype(np.uint8)
        rgb[~ins] = 250; Image.fromarray(rgb).resize((Ww * 6, Hh * 6), Image.NEAREST).save(opt["png"])

def main():
    model = next((x.split("=", 1)[1] for x in sys.argv[1:] if x.startswith("--model=")), "multilayer")
    if model == "sheet": return sheet_main()
    if model != "multilayer": sys.exit("--model must be multilayer or sheet")
    return ml_main()

if __name__ == "__main__":
    main()
