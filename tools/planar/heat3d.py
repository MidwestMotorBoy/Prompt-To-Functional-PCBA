"""heat3d.py: temperature of a board with planar cores, in three dimensions: every copper layer as drawn, every plated hole, the
ferrite with its film and air gaps, convection and radiation from every outside face.

python3 heat3d.py <copper.json from copper_dump.py> <job.json> [--h=13.7] [--ta=25] [--cell=0.4] [--png=out.png] [--json=out.json]
job: {"core": key in cores.json, "spacer": mm, "cu": [mm per layer], "dielectric": [mm between layers], "lift": mm of mask and air between board and E half,
      "windings": optional path of a Python file with its own parts() and resistance(), for boards that are not the 6-layer pair of winding6.py; a core may carry its own "core" and "spacer",
      "cores": [{"ref","x","y","angle","kind": "T" or "L" (winding6.py) or "spec": wind.py spec file,"core_W","turns": [[pad, pad, watt], ...]}], "spots": {"REF" or "REF.pad": watt}, "spread": watt over all copper}
h: W/m2K for convection plus radiation. 13.7 is what matched makers' still-air test boards in tools/copper (lying free, open air).
Parts other than the cores are heat on their pads; their own surface does not cool. The heat inside a turn follows the solved direct current."""
import json, os, sys
import numpy as np, shapely
from shapely.geometry import Polygon, box
from shapely.ops import unary_union
import box3d
import winding6
from winding6 import core
K = dict(cu=385.0, fr4_xy=0.70, fr4_z=0.35, ferrite=4.0, film=0.16, air=0.027, lift=0.10)


def run(cu, job, h=13.7, ta=25.0, cell=0.4, quiet=False):
    wm = winding6
    if job.get("windings"): import importlib.util as iu; m = iu.spec_from_file_location("board_windings", job["windings"]); wm = iu.module_from_spec(m); m.loader.exec_module(wm)
    c = core(job["core"]); poly = lambda ps: shapely.make_valid(unary_union([Polygon(p[0], p[1:]) for p in ps])); out = poly(cu["outline"]); x0, y0, x1, y1 = out.bounds
    fine = 4; nx, ny = int(round((x1 - x0) / cell)), int(round((y1 - y0) / cell)); X, Y = np.linspace(x0, x1, nx + 1), np.linspace(y0, y1, ny + 1)
    xf = x0 + (np.arange(nx * fine) + .5) * (x1 - x0) / nx / fine; yf = y0 + (np.arange(ny * fine) + .5) * (y1 - y0) / ny / fine; gx, gy = np.meshgrid(xf, yf, indexing="ij")
    ras = lambda g: shapely.contains_xy(g, gx, gy).reshape(nx, fine, ny, fine).astype(float); brd = ras(out).mean((1, 3)) > .5
    # layers from the plate's lower face up; z = 0 at the plate's top
    t, d, lift, sp, wh = job["cu"], job["dielectric"], job["lift"], job["spacer"], c["window_h"]; top = sp + wh - lift; z = top; bands = []        # bands of the board, top to bottom
    for i, a in enumerate(t):
        bands.append(("cu", i, z - a, z)); z -= a
        if i < len(d): n = 1 if d[i] < .2 else 2; bands += [("fr4", i, z - (j + 1) * d[i] / n, z - j * d[i] / n) for j in range(n)]; z -= d[i]
    low = z; Z = {q for b in bands for q in b[2:]} | {(sp + low) / 2, low}; own = []      # every core hangs with its back `lift` above the board, whatever its window height
    for m in job["cores"]: c1 = core(m.get("core", job["core"])); s1 = m.get("spacer", job["spacer"]); w1 = c1["window_h"]; z0 = sp + wh - s1 - w1; own.append((c1, s1, w1, z0)); Z |= {round(z0 + q, 6) for q in (-c1["plate"], -c1["plate"] / 2, 0, s1, s1 + w1, s1 + w1 + c1["back"] / 2, s1 + w1 + c1["back"])}
    Z = sorted(Z); Z = np.array([q for i, q in enumerate(Z) if i == 0 or q - Z[i - 1] > 1e-6]); mz = (Z[1:] + Z[:-1]) / 2; nz = len(mz)
    kx = np.zeros((nx, ny, nz)); ky, kz = kx.copy(), kx.copy(); q = kx.copy(); solid = np.zeros(kx.shape, bool); dx, dy = (x1 - x0) / nx, (y1 - y0) / ny
    barrel = np.zeros((nx, ny))
    for hx, hy, dr in cu["holes"]: barrel[min(nx - 1, int((hx - x0) / dx)), min(ny - 1, int((hy - y0) / dy))] += np.pi * (dr + .018) * .018 / dx / dy
    vol = lambda k: dx * dy * (Z[k + 1] - Z[k]); lay = {}
    for kind, i, a, b in bands:
        k = np.argmin(abs(mz - (a + b) / 2)); solid[:, :, k] = brd
        if kind == "cu":
            f = ras(poly(cu["copper"][cu["layers"][i]])); kk = np.where(f > 0, K["cu"], K["fr4_xy"]); lay[i] = k
            kx[:, :, k] = (1 / (1 / kk).mean(1)).mean(2); ky[:, :, k] = (1 / (1 / kk).mean(3)).mean(1); kz[:, :, k] = np.maximum(f.mean((1, 3)) * K["cu"], K["fr4_z"]); fm = f.mean((1, 3)); q[:, :, k] += job.get("spread", 0) * fm * t[i]
        else: kx[:, :, k] = ky[:, :, k] = K["fr4_xy"]; kz[:, :, k] = K["fr4_z"] + barrel * K["cu"]
    q *= job.get("spread", 0) / max(q.sum(), 1e-30) if job.get("spread") else 0
    mx, my = (X[1:] + X[:-1]) / 2, (Y[1:] + Y[:-1]) / 2; cx, cy = np.meshgrid(mx, my, indexing="ij"); ferr = np.zeros(kx.shape, bool); inner = np.zeros(kx.shape, bool)
    P = wm.parts(c) if any("spec" not in m for m in job["cores"]) else None; total = q.sum(); probe = {}
    for m, (c, sp, wh, z0) in zip(job["cores"], own):
        zz = mz - z0; a = np.radians(m["angle"]); ux = (cx - m["x"]) * np.cos(a) - (cy - m["y"]) * np.sin(a); uy = (cx - m["x"]) * np.sin(a) + (cy - m["y"]) * np.cos(a)      # back into the footprint's own frame
        foot = (abs(ux) < c["outer"] / 2) & (abs(uy) < c["depth"] / 2); leg = foot & ((abs(ux) < c["leg"] / 2) | (abs(ux) > c["inner"] / 2)); me = np.zeros(kx.shape, bool)
        for k in range(nz):
            if zz[k] < 0 or zz[k] > sp + wh: s = foot; s = s if -c["plate"] < zz[k] < sp + wh + c["back"] else np.zeros_like(foot); kf = K["ferrite"]
            elif zz[k] < sp: s = leg; kf = K["film"]
            else: s = leg; kf = K["ferrite"]
            for g in (kx, ky, kz): g[:, :, k][s] = kf
            solid[:, :, k] |= s; q[:, :, k][s] = 0
            if kf == K["ferrite"]: me[:, :, k] = s
            gap = foot & ~solid[:, :, k] & (0 < zz[k] < sp + wh); inner[:, :, k] |= gap
            for g in (kx, ky, kz): g[:, :, k][gap] = K["air"] if not (top - 1e-6 < mz[k]) else K["lift"]
        v = np.array([vol(k) for k in range(nz)])[None, None, :] * me; q += m["core_W"] * v / v.sum(); ferr |= me; total += m["core_W"]; probe[m["ref"] + " core"] = me
        w = np.zeros(kx.shape, bool)
        for a1, b1, watt in m["turns"]:
            if "spec" in m: from wind import Wind; _, xs, ys, pw = Wind(m["spec"]).resistance((a1, b1), power=True)      # a wind.py spec, or the path of one
            else: _, xs, ys, pw = wm.resistance(P[m["kind"]], (a1, b1), cu=t, power=True)
            XS, YS = np.meshgrid(xs, ys)
            wx = XS * np.cos(a) + YS * np.sin(a) + m["x"]; wy = -XS * np.sin(a) + YS * np.cos(a) + m["y"]; ii = np.clip(((wx - x0) / dx).astype(int), 0, nx - 1); jj = np.clip(((wy - y0) / dy).astype(int), 0, ny - 1)
            for i in range(len(t)): np.add.at(q[:, :, lay[i]], (ii, jj), watt * pw[i]); np.logical_or.at(w[:, :, lay[i]], (ii, jj), pw[i] > 0)
            total += watt
        probe[m["ref"] + " winding"] = w & ~me
    for n, watt in job["spots"].items():
        ref, _, num = n.partition("."); s = np.zeros((nx, ny), bool)
        for pn, a1, b1, a2, b2 in cu["parts"][ref]:
            if not num or pn == num: s |= (cx > a1) & (cx < a2) & (cy > b1) & (cy < b2)
        q[:, :, lay[0]][s] += watt / s.sum(); total += watt; e = np.zeros(kx.shape, bool); e[:, :, lay[0]] = s; probe[n] = e
    act = solid | inner; film = np.zeros(kx.shape); D = [np.full(nx, dx), np.full(ny, dy), np.diff(Z)]
    for ax in range(3):
        o = [i for i in range(3) if i != ax]; A = np.ones([1, 1, 1])
        for i in o: s = [1, 1, 1]; s[i] = -1; A = A * D[i].reshape(s)
        A = np.broadcast_to(A, [1 if i == ax else kx.shape[i] for i in range(3)]) * 1e-6; pad = [(1, 1) if i == ax else (0, 0) for i in range(3)]; ext = np.pad(~act, pad, constant_values=True)
        for s in (slice(0, -2), slice(2, None)): film += solid * ext[tuple(s if i == ax else slice(None) for i in range(3))] * A * h
    g = [X * 1e-3, Y * 1e-3, Z * 1e-3]; tiny = 1e-9; A, G = box3d.matrix(g, tuple(np.where(act, k, tiny) for k in (kx, ky, kz)), film)
    id_ = np.where(act.ravel())[0]; T = np.full(kx.size, np.nan); T[id_] = box3d.solve(A[id_][:, id_], [q.ravel()[id_]], tol=1e-7)[0]; T = T.reshape(kx.shape)
    r = {n: dict(max=float(np.nanmax(T[m])) + ta, mean=float(np.nanmean(T[m])) + ta) for n, m in probe.items() if m.any()}; b = np.where(brd, T[:, :, lay[0]], np.nan)
    r["board"] = dict(max=float(np.nanmax(T[:, :, sorted(lay.values())][solid[:, :, sorted(lay.values())]])) + ta, mean=float(np.nanmean(b)) + ta); r["watts"] = round(float(q.sum()), 3); r["out_watts"] = round(float(np.nansum(T * film)), 3)
    if abs(q.sum() - total) > .01 * total: raise SystemExit("heat put in %.3f W, wanted %.3f W" % (q.sum(), total))
    return r, dict(T=T + ta, X=X, Y=Y, Z=Z, lay=lay, ferr=ferr, solid=solid, out=out)


def picture(f, r, png, cu, title):
    import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
    fig, ax = plt.subplots(2, 1, figsize=(11, 8.6), height_ratios=(5.2, 1.5), constrained_layout=True); T = f["T"]; X, Y, Z = f["X"], f["Y"], f["Z"]; x0, y0 = X[0], Y[0]
    top = np.full(T.shape[:2], np.nan)
    for k in range(T.shape[2]): top = np.where(f["solid"][:, :, k], T[:, :, k], top)
    vm = np.nanmin(top), np.nanmax(T[f["solid"]]); im = ax[0].pcolormesh(X - x0, Y - y0, top.T, cmap="inferno", vmin=vm[0], vmax=vm[1]); ax[0].invert_yaxis(); ax[0].set_aspect("equal"); ax[0].set_title(title, loc="left", fontsize=11)
    for n, v in r.items():
        if n.endswith("core") or n in cu["parts"]:
            ref = n.split()[0]; p = cu["parts"][ref]; x, y = np.mean([[(a[1] + a[3]) / 2, (a[2] + a[4]) / 2] for a in p], 0)
            if n.endswith("core"): m = np.where(f["ferr"].any(2)); s = [(X[i], Y[j]) for i, j in zip(*m)]; near = [q for q in s if abs(q[0] - v["x"]) < 9 and abs(q[1] - v["y"]) < 12]; x, y = np.mean(near, 0); n = ref + " ferrite"
            ax[0].text(x - x0, y - y0, "%s\n%.0f °C" % (n, v["max"]), color="w", ha="center", va="center", fontsize=8, bbox=dict(fc="k", ec="none", alpha=.55, pad=1.5))
    ax[0].set_xlabel("mm"); ax[0].set_ylabel("mm"); fig.colorbar(im, ax=ax[0], label="°C, top surface")
    j = np.argmin(abs((Y[1:] + Y[:-1]) / 2 - r["cut_y"])); S = np.ma.masked_invalid(np.where(np.isfinite(T[:, j]), T[:, j], np.nan)); im = ax[1].pcolormesh(X - x0, Z, S.T, cmap="inferno", vmin=vm[0], vmax=vm[1]); ax[1].set_title("Section through both cores, %.0f mm from the top edge (height drawn 3 times larger)" % (r["cut_y"] - y0), loc="left", fontsize=10); ax[1].set_aspect(3); ax[1].set_ylabel("mm"); fig.savefig(png, dpi=170); plt.close(fig)


if __name__ == "__main__":
    a = [x for x in sys.argv[1:] if not x.startswith("--")]; o = dict((x[2:].split("=", 1)) for x in sys.argv[1:] if x.startswith("--")); cu, job = json.load(open(a[0])), json.load(open(a[1])); ta = float(o.get("ta", 25))
    r, f = run(cu, job, float(o.get("h", 13.7)), ta, float(o.get("cell", 0.4)))
    for n, v in r.items(): print("%-12s %s" % (n, "max %.1f C, mean %.1f C" % (v["max"], v["mean"]) if isinstance(v, dict) else v))
    if "json" in o: json.dump(r, open(o["json"], "w"), indent=1)
    if "png" in o:
        for m in job["cores"]: r[m["ref"] + " core"].update(x=m["x"], y=m["y"])
        r["cut_y"] = job["cores"][0]["y"] + job.get("cut_dy", 0); picture(f, r, o["png"], cu, job.get("title", ""))
