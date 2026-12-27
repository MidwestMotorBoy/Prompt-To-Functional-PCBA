"""rtry.py <run> <route_plan file> [--metric=loss|quiet|opens|tidy] [--keep] [--name=NEW]   (layout.sh rtry)
Try a route plan (eplan.py: per-net layer, corridor, avoid box, keepaway, price) on a routed run and keep it only
when the measured board gets better.
  1. a new run <run>_rt<N> (layout.sh fork: text inputs and the run's last routes), the run's placed board (cu.*,
     bare.*, base.*, placement.json, terms.json) copied in, the plan file as its route_plan.txt;
  2. layout.sh route <new> --keep=<the run's routes> --drop=<every net either plan names>: only those nets move;
  3. the new rt board against the run's rt board: open connections, DRC errors, routed loss (rt.score.json), quiet
     (mm of track of each keepaway line's nets within its MM of the named nets' copper, same layer, the price's own
     measure; vias of those nets within MM counted at 1 mm each; without keepaway lines: QUIET_NETS within 0.5 mm of
     QUIET_AGG), tidy (track mm + 1 per via + 0.25 per segment over the nets the plan names).
  KEEP only when opens and DRC errors are not worse and the chosen metric is better (lower; default quiet when the
  plan has keepaway lines, else loss; --metric=opens wants strictly fewer opens). One line:
      RTRY KEEP|REVERT <new run>: opens a->b, drc a->b, loss a->b W, <metric> a->b
  plus ERROR lines; <new run>/rtry.json holds every number. Exit 0 KEEP, 1 REVERT, 2 error.
  --keep: on KEEP also copy the plan into <run>/route_plan.txt (the old one, if any, to route_plan.prev.txt), so the
  next layout.sh route of the run uses it. Without it nothing in <run> changes; the new run holds the better board."""
import sys, os, json, re, math, time, shutil, glob, subprocess, fnmatch
import numpy as np
from scipy import ndimage
from PIL import Image, ImageDraw
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
LAYOUT = os.path.dirname(HERE)
G = 0.05


def fits(nm, globs):
    return any(fnmatch.fnmatchcase(x, g) for g in globs for x in (nm, nm.split("/")[-1]))


def plan_nets(entries, names):
    """board nets that take a line of the plan (first line that fits, as eplan.Plan); '*' lines name every net"""
    out = set()
    for nm in names:
        if any(fits(nm, (e["pat"],)) for e in entries): out.add(nm)
    return out


class Board:
    """an .e.json on a 0.05 mm grid: per layer the copper of chosen nets, and the tracks of chosen nets"""
    def __init__(self, path):
        self.D = D = json.load(open(path)); self.L = list(D["layers"])
        xs = [p[0] for o in D["outline"] for p in o["ring"]]; ys = [p[1] for o in D["outline"] for p in o["ring"]]
        self.X0, self.Y0 = min(xs) - 1, min(ys) - 1
        self.NX, self.NY = int((max(xs) - self.X0 + 1) / G) + 2, int((max(ys) - self.Y0 + 1) / G) + 2
        self.names = sorted({p["net"] for p in D["pads"] if p.get("net")} | {t["net"] for t in D["tracks"] if t.get("net")})

    def pix(self, x, y): return ((x - self.X0) / G + 0.5, (y - self.Y0) / G + 0.5)

    def dist(self, globs, skip=()):
        """[NL, NY, NX] mm from the copper of the nets that fit globs (not those in skip), same layer; vias every layer"""
        D = self.D; NL = len(self.L); ims = [Image.new("1", (self.NX, self.NY), 0) for _ in range(NL)]
        dr = [ImageDraw.Draw(i) for i in ims]; al = Image.new("1", (self.NX, self.NY), 0); da = ImageDraw.Draw(al)
        ok = lambda n: n and n not in skip and fits(n, globs)
        def disc(d, x, y, r):
            (px, py), rr = self.pix(x, y), r / G; d.ellipse([px - rr, py - rr, px + rr, py + rr], fill=1)
        for p in D["pads"]:
            if not ok(p.get("net")): continue
            for ln, recs in p["shapes"].items():
                if ln not in self.L: continue
                for r in recs:
                    if len(r["ring"]) >= 3: dr[self.L.index(ln)].polygon([self.pix(x, y) for x, y in r["ring"]], fill=1)
        for z in D["zones"]:
            if not ok(z.get("net")) or z["layer"] not in self.L: continue
            for pl in z.get("fill", []):
                if len(pl["ring"]) >= 3: dr[self.L.index(z["layer"])].polygon([self.pix(x, y) for x, y in pl["ring"]], fill=1)
                for h in pl.get("holes", []):
                    if len(h) >= 3: dr[self.L.index(z["layer"])].polygon([self.pix(x, y) for x, y in h], fill=0)
        for t in D["tracks"]:
            if not ok(t.get("net")) or t["layer"] not in self.L: continue
            d = dr[self.L.index(t["layer"])]; (ax, ay), (bx, by) = t["a"], t["b"]
            disc(d, ax, ay, t["w"] / 2); disc(d, bx, by, t["w"] / 2)
            d.line([self.pix(ax, ay), self.pix(bx, by)], fill=1, width=max(1, int(round(t["w"] / G))))
        for v in D["vias"]:
            if ok(v.get("net")): disc(da, v["x"], v["y"], v["size"] / 2)
        a = np.array(al, bool)
        return np.stack([ndimage.distance_transform_edt(~(np.array(i, bool) | a)).astype(np.float32) * G
                         if (np.array(i, bool) | a).any() else np.full((self.NY, self.NX), 1e3, np.float32) for i in ims])

    def close(self, vglobs, dist, mm):
        """(mm of track of the nets fitting vglobs whose centre line is within mm of that copper, vias within mm)"""
        tot = 0.0; nv = 0
        def at(L, x, y):
            cx, cy = int(round((x - self.X0) / G)), int(round((y - self.Y0) / G))
            return dist[L, min(max(cy, 0), self.NY - 1), min(max(cx, 0), self.NX - 1)]
        for t in self.D["tracks"]:
            if not t.get("net") or not fits(t["net"], vglobs) or t["layer"] not in self.L: continue
            L = self.L.index(t["layer"]); (ax, ay), (bx, by) = t["a"], t["b"]; ln = math.hypot(bx - ax, by - ay)
            k = max(1, int(math.ceil(ln / G)))
            tot += sum(1 for i in range(k) if at(L, ax + (bx - ax) * (i + .5) / k, ay + (by - ay) * (i + .5) / k) < mm) * ln / k
        for v in self.D["vias"]:
            if v.get("net") and fits(v["net"], vglobs) and min(at(L, v["x"], v["y"]) for L in range(len(self.L))) < mm + v["size"] / 2: nv += 1
        return tot, nv

    def tidy(self, nets):
        ts = [t for t in self.D["tracks"] if t.get("net") in nets]
        return round(sum(math.hypot(t["b"][0] - t["a"][0], t["b"][1] - t["a"][1]) for t in ts)
                     + sum(1 for v in self.D["vias"] if v.get("net") in nets) + 0.25 * len(ts), 2)


def quiet(B, entries, names):
    """per keepaway line: close mm (+ 1 per via); without keepaway lines the pack's QUIET_NETS / QUIET_AGG at 0.5 mm"""
    rows = []
    for e in entries:
        vic = [n for n in names if fits(n, (e["pat"],))]
        for globs, mm, _ in e["keep"]:
            agg = {n for n in names if fits(n, globs)} - set(vic)
            if not vic or not agg: continue
            d = B.dist(globs, skip=set(vic)); c, nv = B.close(tuple(vic), d, mm)
            rows.append(dict(line=e["line"], nets=e["pat"], away="|".join(globs), mm=mm, close_mm=round(c, 2), vias=nv))
    if not rows:
        qa, qn = os.environ.get("QUIET_AGG", ""), os.environ.get("QUIET_NETS", "")
        if qa and qn:
            agg = [n for n in names if re.search(qa, n.split("/")[-1])]; vic = [n for n in names if re.search(qn, n.split("/")[-1])]
            if agg and vic:
                d = B.dist(tuple(agg)); c, nv = B.close(tuple(vic), d, 0.5)
                rows.append(dict(line=0, nets="QUIET_NETS", away="QUIET_AGG", mm=0.5, close_mm=round(c, 2), vias=nv))
    return round(sum(r["close_mm"] + r["vias"] for r in rows), 2), rows


def score(run):
    s = json.load(open(run + "/rt.score.json"))
    return dict(opens=s.get("unconnected", 999), drc=s.get("drc_errors", 999), loss=s.get("loss_W", 0.0))


def main():
    a = [x for x in sys.argv[1:] if not x.startswith("--")]; o = dict(x[2:].partition("=")[::2] for x in sys.argv[1:] if x.startswith("--"))
    if len(a) != 2: print(__doc__); sys.exit(2)
    import eplan
    runs = os.environ.get("RUNS", "")
    P = a[0] if "/" in a[0] else os.path.join(runs, a[0]); P = os.path.abspath(P); plan = os.path.abspath(a[1])
    for f in ("rt.score.json", "rt.e.json", "cu.kicad_pcb", "cu.e.json"):
        if not os.path.exists(os.path.join(P, f)): print("ERROR rtry: %s has no %s: route the run first (layout.sh route)" % (P, f)); sys.exit(2)
    E = eplan.parse(plan)                                 # a bad word stops here, before anything is made
    old = eplan.parse(P + "/route_plan.txt") if os.path.exists(P + "/route_plan.txt") else []
    if any(e["pat"] == "*" for e in E + old):
        print("ERROR rtry: a '*' line names every net: that is a full route (layout.sh route), not a try"); sys.exit(2)
    names = sorted({p["net"] for p in json.load(open(P + "/cu.e.json"))["pads"] if p.get("net")})
    drop = sorted(plan_nets(E, names) | plan_nets(old, names))
    if not drop: print("ERROR rtry: the plan names no net of this board"); sys.exit(2)
    metric = o.get("metric") or ("quiet" if any(e["keep"] for e in E) else "loss")
    if metric not in ("loss", "quiet", "opens", "tidy"): print("ERROR rtry: --metric=loss|quiet|opens|tidy"); sys.exit(2)
    base = os.path.basename(P); N = o.get("name")
    if not N:
        k = 1
        while os.path.exists(os.path.join(os.path.dirname(P), "%s_rt%d" % (base, k))): k += 1
        N = "%s_rt%d" % (base, k)
    NR = N if "/" in N else os.path.join(os.path.dirname(P), N); NR = os.path.abspath(NR)
    L = ["bash", os.path.join(LAYOUT, "layout.sh")]; t0 = time.time()
    r = subprocess.run(L + ["fork", P, NR], capture_output=True, text=True)
    if r.returncode or not os.path.exists(NR + "/moves.txt"): print(r.stdout + r.stderr); print("ERROR rtry: fork failed"); sys.exit(2)
    keep = NR + "/keep_%s.routes.json" % base
    if not os.path.exists(keep): print("ERROR rtry: the fork found no routes in %s" % P); sys.exit(2)
    pats = ["cu.*", "bare.*", "base.*", "placement.json", "placecheck.json", "terms.json", "edump.py", "cu_dump.py"]
    for f in sorted({g for p in pats for g in glob.glob(os.path.join(P, p))}):
        if os.path.isfile(f): shutil.copy2(f, NR)
    shutil.copy(plan, NR + "/route_plan.txt")
    print("rtry: %s -> %s, plan %s, %d nets move: %s" % (base, os.path.basename(NR), plan, len(drop), ",".join(n.split("/")[-1] for n in drop)), flush=True)
    log = NR + "/rtry_route.log"
    with open(log, "w") as f:
        rc = subprocess.run(L + ["route", NR, "--keep=" + keep, "--drop=" + ",".join(drop)], stdout=f, stderr=subprocess.STDOUT).returncode
    troute = time.time() - t0
    txt = open(log).read()
    errs = [ln for ln in txt.splitlines() if re.search(r"Traceback|Error\b|ERROR|REFUSED|names no net|pass \d+ failed|GUARD FAIL|no rt\.kicad_pcb", ln)]
    for g in sorted(glob.glob(NR + "/route[0-9].log")):
        errs += ["%s: %s" % (os.path.basename(g), ln) for ln in open(g) if "keepaway" in ln and "names no net" in ln]
    if rc or not os.path.exists(NR + "/rt.score.json"):
        for e in errs[-6:] or txt.splitlines()[-6:]: print("ERROR " + e)
        print("RTRY REVERT %s: route failed (exit %d), see %s" % (os.path.basename(NR), rc, log)); sys.exit(2)
    a0, a1 = score(P), score(NR)
    B0, B1 = Board(P + "/rt.e.json"), Board(NR + "/rt.e.json")
    q0, rq0 = quiet(B0, E, names); q1, rq1 = quiet(B1, E, names)
    ds = set(drop); t_0, t_1 = B0.tidy(ds), B1.tidy(ds)
    m0, m1 = dict(loss=a0["loss"], quiet=q0, opens=a0["opens"], tidy=t_0)[metric], dict(loss=a1["loss"], quiet=q1, opens=a1["opens"], tidy=t_1)[metric]
    ok = a1["opens"] <= a0["opens"] and a1["drc"] <= a0["drc"] and m1 < m0 - (1e-4 if metric == "loss" else 1e-6)
    v = "KEEP" if ok else "REVERT"
    why = [] if ok else [w for w, c in (("more opens", a1["opens"] > a0["opens"]), ("more DRC errors", a1["drc"] > a0["drc"]),
                                         ("%s not better" % metric, not m1 < m0)) if c]
    J = dict(verdict=v, parent=P, run=NR, plan=plan, metric=metric, nets=drop, route_s=round(troute, 1),
             before=dict(a0, quiet=q0, tidy=t_0, quiet_rows=rq0), after=dict(a1, quiet=q1, tidy=t_1, quiet_rows=rq1), why=why)
    json.dump(J, open(NR + "/rtry.json", "w"), indent=1)
    for rw0, rw1 in zip(rq0, rq1):
        print("  line %d %s keepaway %s:%g: %.1f mm + %d vias -> %.1f mm + %d vias" % (rw1["line"], rw1["nets"], rw1["away"], rw1["mm"], rw0["close_mm"], rw0["vias"], rw1["close_mm"], rw1["vias"]))
    for e in errs[-6:]: print("ERROR " + e)
    adopt = ""
    if ok and "keep" in o:
        if os.path.exists(P + "/route_plan.txt"): shutil.copy(P + "/route_plan.txt", P + "/route_plan.prev.txt")
        shutil.copy(plan, P + "/route_plan.txt"); adopt = "; plan copied to %s/route_plan.txt" % P
    print("RTRY %s %s: opens %d->%d, drc %d->%d, loss %.3f->%.3f W, %s %s->%s%s (%d s)%s" % (
        v, os.path.basename(NR), a0["opens"], a1["opens"], a0["drc"], a1["drc"], a0["loss"], a1["loss"], metric, m0, m1,
        " [" + "; ".join(why) + "]" if why else "", troute, adopt))
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
