#!/usr/bin/env python3
"""close.py <run dir> [--tries=N] [--fast]       (layout.sh close <run>; route/close.sh)
The mechanical part of closing the open connections a routed board still has. Each try is a new run
<run>_c<k> made by `layout.sh fork` from the best run so far (its placement products copied, so no new place), then
`layout.sh route <new> --keep=<the old routes> --drop=<nets>` with options that grow try by try:
  1  drop the open nets only                                 (--fast: this try alone)
  2  + the nets the route logs name beside them (knot lines, pins "without a site") and the nets with routes
       within 1.5 mm of an open pad
  3  + routes within 3 mm; STALL_STOP=0, 6 passes, escapes reserved up front (EROUTE_ESC_EARLY=1), RRR seed 11
  4  as 2, then KiCad push-and-shove on what is left (ROUTE_PNS=1; only when the pns venv exists, else as 3, seed 13)
Best try: fewest unconnected, then lower loss; a try with more DRC errors than the start never counts. Stops at 0
open, or after two tries in a row with no gain on the best. Then one line per connection still open:
  ERROR OPEN <net> <pad> at x,y: <class> -> <fix>
from `layout.sh sites <best> --cu`, `layout.sh joins` (only with a routes.txt), and the route logs (escapes, knots,
rip-up rounds). Suggestions only: moves.txt and copper.txt are never written.
stdout: at most ~15 lines, last line 'CLOSE best=<run> open=<n> loss=<W> tries=<k>'. Everything else in
<run>/close/close.log, try<k>.log, sites.log, joins.log; every try in <run>/close/close.json. Exit 0 when 0 open."""
import sys, os, re, json, math, glob, shutil, subprocess, time

HERE = os.path.dirname(os.path.abspath(__file__))
LAYOUT = os.path.dirname(HERE)
LSH = os.path.join(LAYOUT, "layout.sh")
ROUTE_PRODUCTS = re.compile(r"^(r\d+|ri|rk|rq0|rq|rw0|rw|rt|pn|clean|jn)\.|^route\d+\.log$|^(improve|retree|quiet|joins|keep)[._]|^keep_.*routes\.json$|^view_|^nets.*\.png$")

# ---------------------------------------------------------------- parsing (pure functions: tests/test_close.sh)
ITEM = re.compile(r"\[([^\]]*)\]")
PAD = re.compile(r"^Pad (\S+) \[([^\]]*)\] of (\S+)")

def drc_opens(drc):
    """KiCad DRC json -> one dict per unconnected item: net, pad (REF.NUM or the item kind), x, y, other, kinds."""
    out = []
    for u in drc.get("unconnected_items", []):
        its = u.get("items", [])
        if not its: continue
        nets = [m.group(1) for it in its for m in [ITEM.search(it.get("description", ""))] if m]
        net = nets[0] if nets else "?"
        pick = next((it for it in its if it.get("description", "").startswith("Pad ")), its[0])
        m = PAD.match(pick.get("description", ""))
        pad = "%s.%s" % (m.group(3), m.group(1)) if m else pick.get("description", "").split(" [")[0]
        kinds = [it.get("description", "").split(" ")[0] for it in its]
        other = [it for it in its if it is not pick]
        out.append(dict(net=net, pad=pad, x=pick["pos"]["x"], y=pick["pos"]["y"], kinds=kinds,
                        other=[(o["pos"]["x"], o["pos"]["y"]) for o in other]))
    return out

def parse_route_log(text):
    """The lines of route<i>.log close reads: knots still open (with the local nets), pins without an escape site,
    rip-up rounds that pulled nothing, guard failures, the open nets the router itself counts."""
    R = dict(knots={}, nosite={}, walled=set(), guard=[], open=[], kept_not=[])
    for ln in text.splitlines():
        m = re.match(r"\s*knot at (\S+): (\d+) of (\d+) connections still open \((.*)\)", ln)
        if m: R["knots"][m.group(1)] = [x.strip() for x in m.group(4).split(",") if x.strip()]; continue
        m = re.match(r"escapes: .*? without a site \((.*?)\), \d+ planner vias", ln)
        if m:
            for p in re.findall(r"(\S+?)\((\d+)\)", m.group(1)): R["nosite"][p[0]] = int(p[1])
            continue
        m = re.match(r"\s*rrr iter \d+: present [\d.]+, (\d+) routes pulled, \d+ nets open \(\d+ connections\) ?(.*), [\d.]+ s$", ln)
        if m:        # a round that pulled no route: nothing loose stands in these nets' way
            if int(m.group(1)) == 0: R["walled"] |= {x.strip() for x in m.group(2).split(",") if x.strip()}
            continue
        m = re.match(r"RRR GUARD FAIL (\S+):", ln)
        if m: R["guard"].append(m.group(1)); continue
        m = re.match(r"\s*open: (\S+) \(", ln)
        if m: R["open"].append(m.group(1)); continue
        m = re.match(r"\s*not kept, routed again: (\S+) \((.*)\)", ln)
        if m: R["kept_not"].append((m.group(1), m.group(2)))
    R["open"] = sorted(set(R["open"]))
    return R

def parse_sites(text):
    """layout.sh sites output: FAIL SHUTIN <net>: ... and WARN NOSITE <REF.NUM> (<net>) at x,y: ...; shares the gap with A, B"""
    S = dict(shutin={}, nosite={})
    for ln in text.splitlines():
        m = re.match(r"FAIL SHUTIN\s+(\S+?): (.*)", ln)
        if m: S["shutin"][m.group(1)] = m.group(2); continue
        m = re.match(r"WARN NOSITE\s+(\S+) \((\S+)\) at ([\d.\-]+),([\d.\-]+): (.*)", ln)
        if m:
            g = re.search(r"shares the gap with (.*)$", m.group(5))
            S["nosite"][m.group(1)] = dict(net=m.group(2), x=float(m.group(3)), y=float(m.group(4)), why=m.group(5),
                                           rivals=[x.strip() for x in g.group(1).split(",")] if g else [])
    return S

def parse_joins(text):
    """layout.sh joins output: '  SHUT IN <net> (<k> pieces; pads ...): opens when lifted: <join>; ...' or no path."""
    J = {}
    for ln in text.splitlines():
        m = re.match(r"\s*SHUT IN (\S+) \((\d+) pieces; pads ([^)]*)\): (.*)", ln)
        if m: J[m.group(1)] = dict(pads=m.group(3).split(), why=m.group(4))
    return J

def short(n): return n.split("/")[-1]

def classify(o, logs, sites, joins, view, soft=("GND",)):
    """(class, fix) for one open connection, from the routing skill's table (skills/layout-power-and-routing)."""
    net, pad = o["net"], o["pad"]; sn = short(net)
    if sn in sites["shutin"] or net in sites["shutin"]:
        return "SHUTIN no path even on its own", "move a part (moves.txt); L sites <run> --cu names the pads"
    if sn in joins or net in joins:
        w = joins.get(sn) or joins.get(net)
        if w["why"].startswith("opens when lifted"):
            return "SHUT-BY-JOIN " + w["why"][len("opens when lifted: "):][:60], "lay that piece by hand (copper.txt track) or move the join's start point (routes.txt)"
    ns = sites["nosite"].get(pad)
    if ns:
        riv = (" (gap shared with %s)" % ", ".join(ns["rivals"][:3])) if ns["rivals"] else ""
        return "NOSITE neighbours use up its via sites" + riv, "move the named part 0.3-0.5 mm (moves.txt) or lay this pin's escape and via by hand first (copper.txt)"
    if pad in logs["nosite"]:
        if logs["nosite"][pad] == 0:
            return "BOXED no escape site at all (0)", "move the part in front of the pin row, or open a via site (unvia/via in copper.txt)"
        return "NOSITE escape sites taken by neighbours (%d)" % logs["nosite"][pad], "move the part in front of the row 0.3-0.5 mm, or lay this pin's escape and via by hand (copper.txt)"
    if net in logs["guard"] or sn in logs["guard"]:
        return "GUARD a pinned join could not move", "look at that join: L joins <run>; move its start point or lay it by hand"
    if all(k in ("Zone", "Via", "Track") for k in o["kinds"]) and "Zone" in o["kinds"]:
        return "POUR island of the pour without a via of its net", "join the filled island via-to-via or pad-to-via (copper.txt via/track)"
    if sn in logs["knots"] or net in logs["knots"]:
        return "KNOT with " + ",".join(logs["knots"].get(sn, logs["knots"].get(net, []))[:4]), "look: %s; usually a NOSITE / boxed pin above, or lay one of them by hand" % view
    plane = sn in soft or net in soft
    if plane and "Pad" in o["kinds"]:
        return "PLANE pad without its own way into the plane", "add 'via %s x,y' beside the pad in copper.txt (a plane net reaches its layer by via only), or move the small part that walls the pad; look: %s" % (sn, view)
    if sn in logs["walled"] or net in logs["walled"]:
        return "WALLED rip-up pulled no route", "planned copper or parts wall it in: fix the copper plan (copper.txt) or move the part; look: %s" % view
    return "CONGESTED other nets' routes in the way", "look: %s; then L route <run> --keep --drop=%s,<the nets in the way>" % (view, sn)

def nets_near(routes, pts, r, skip=()):
    """Nets with a loose route (track or via) within r mm of any point."""
    out = set()
    def d_seg(px, py, x1, y1, x2, y2):
        dx, dy = x2 - x1, y2 - y1; L2 = dx * dx + dy * dy
        t = 0 if L2 == 0 else max(0, min(1, ((px - x1) * dx + (py - y1) * dy) / L2))
        return math.hypot(px - x1 - t * dx, py - y1 - t * dy)
    for rt in routes:
        n = rt.get("net")
        if not n or n in out or n in skip: continue
        m = rt.get("meta", {})
        if m.get("pin") or m.get("tap") or m.get("join") or m.get("power"): continue
        for it in rt.get("items", []):
            if it[0] == "T": d = min(d_seg(px, py, it[2], it[3], it[4], it[5]) for px, py in pts) - it[6] / 2
            else: d = min(math.hypot(px - it[2], py - it[3]) for px, py in pts) - it[4] / 2
            if d <= r: out.add(n); break
    return out

def resolve(names, words):
    """Short or full net names -> full board names; ambiguous or unknown ones are left out (never a failed --drop)."""
    out = set()
    for w in words:
        m = [x for x in names if x == w] or [x for x in names if x.endswith("/" + w)]
        if len(m) == 1: out.add(m[0])
    return out

# ---------------------------------------------------------------- the run folders
def rundir(a, runs):
    return os.path.abspath(a) if "/" in a else os.path.join(runs, a)

def routed_board(R):
    """layout.sh latest, routed boards only: clean, pn (when newer than rt), rt."""
    for b in ("clean", "pn", "rt"):
        if os.path.exists("%s/%s.kicad_pcb" % (R, b)) and os.path.exists("%s/%s.score.json" % (R, b)):
            if b == "pn" and os.path.exists(R + "/rt.kicad_pcb") and os.path.getmtime(R + "/pn.kicad_pcb") < os.path.getmtime(R + "/rt.kicad_pcb"): continue
            return b
    return None

def board_state(R):
    b = routed_board(R)
    if not b: return None
    S = json.load(open("%s/%s.score.json" % (R, b)))
    try: opens = drc_opens(json.load(open("%s/%s.drc.json" % (R, b))))
    except (OSError, ValueError): opens = []
    return dict(board=b, unconnected=S.get("unconnected", len(opens)), loss=S.get("loss_W"), drc=S.get("drc_errors", 0),
                opens=opens, nets=sorted({o["net"] for o in opens}))

def logs_of(R):
    t = ""
    for f in sorted(glob.glob(R + "/route[0-9]*.log"), key=lambda p: int(re.findall(r"\d+", os.path.basename(p))[0])): t += open(f, errors="replace").read()
    return parse_route_log(t)

def fork_run(old, new, log):
    """layout.sh fork, then the old run's placement products (cu board, dumps, terms, current map) beside it, so the
    route needs no new place. Route results are not copied."""
    p = run([LSH, "fork", old, new], log)
    if p != 0 or not os.path.exists(new + "/moves.txt"): return None
    keep = new + "/keep_%s.routes.json" % os.path.basename(old)
    for f in os.listdir(old):
        s = os.path.join(old, f)
        if not os.path.isfile(s) or ROUTE_PRODUCTS.search(f) or os.path.exists(os.path.join(new, f)): continue
        shutil.copy2(s, os.path.join(new, f))
    return keep if os.path.exists(keep) else None

def run(cmd, log, env=None):
    with open(log, "a") as fh:
        fh.write("$ %s\n" % " ".join(cmd)); fh.flush()
        return subprocess.call(cmd, stdout=fh, stderr=subprocess.STDOUT, env=env)

# ---------------------------------------------------------------- main
def main():
    a = [x for x in sys.argv[1:] if not x.startswith("--")]
    if not a: print(__doc__); sys.exit(2)
    opt = dict(x[2:].split("=", 1) if "=" in x else (x[2:], "1") for x in sys.argv[1:] if x.startswith("--"))
    runs = os.environ.get("RUNS") or os.environ.get("LAYOUT_RUNS") or "."
    R0 = rundir(a[0], runs); name0 = os.path.basename(R0)
    fast = opt.get("fast") == "1"; ntry = 1 if fast else int(opt.get("tries", "4"))
    if not os.path.isdir(R0): print("ERROR CLOSE no run folder %s" % R0); sys.exit(2)
    st0 = board_state(R0)
    if st0 is None: print("ERROR CLOSE no routed board in %s: run layout.sh route %s first" % (R0, a[0])); sys.exit(2)
    if st0["unconnected"] == 0:
        print("CLOSE ok 0 open (%s)" % st0["board"]); sys.exit(0)
    if not os.path.exists(R0 + "/cu.kicad_pcb"): print("ERROR CLOSE no cu.kicad_pcb in %s: run layout.sh place first" % R0); sys.exit(2)
    CD = R0 + "/close"; os.makedirs(CD, exist_ok=True); LOG = CD + "/close.log"
    out = open(LOG, "w")
    def say(s, quiet=False):
        out.write(s + "\n"); out.flush()
        if not quiet: print(s, flush=True)
    names = sorted({p["net"] for p in json.load(open(R0 + "/cu.e.json"))["pads"] if p.get("net")})
    power = set(json.load(open(R0 + "/terms.json"))) if os.path.exists(R0 + "/terms.json") else set()
    soft = set(x for x in os.environ.get("LAYOUT_SOFTNETS", "GND").split(",") if x)
    protect = power | soft | resolve(names, soft)
    pns_ok = os.path.exists(os.path.expanduser(os.environ.get("PNS_VENV", "~/.cache/layout-pns/venv")) + "/bin/python") and shutil.which("Xvfb")
    say("CLOSE start %s (%s): %d open on %s, loss %s W, DRC errors %d" % (name0, st0["board"], st0["unconnected"], " ".join(short(n) for n in st0["nets"][:6]) + (" ..." if len(st0["nets"]) > 6 else ""), st0["loss"], st0["drc"]))
    best = dict(run=R0, **st0); tries = []; stale = 0
    k0 = 1
    while os.path.exists("%s_c%d" % (R0, k0)): k0 += 1        # an earlier close's runs stay as they are
    for t in range(1, ntry + 1):
        B = best["run"]; Rn = "%s_c%d" % (R0, k0 + t - 1); lg = "%s/try%d.log" % (CD, t)
        open(lg, "w").close()
        lv = 1 if fast else t
        if lv == 4 and not pns_ok: lv = 5           # no pns here: one more mechanical variant instead
        Lg = logs_of(B); bst = board_state(B)
        drop = set(bst["nets"]) & set(names)
        pts = [(o["x"], o["y"]) for o in bst["opens"]] + [p for o in bst["opens"] for p in o["other"]]
        if lv >= 2:
            near = set(resolve(names, [n for k in bst["nets"] for n in Lg["knots"].get(short(k), [])]))
            pad_net = {"%s.%s" % (p["ref"], p["num"]): p["net"] for p in json.load(open(B + "/cu.e.json"))["pads"] if p.get("net")}
            near |= {pad_net[p] for p in Lg["nosite"] if p in pad_net}
            try: routes = json.load(open(B + "/rt.routes.json"))["routes"]
            except (OSError, ValueError): routes = []
            near |= nets_near(routes, pts, 3.0 if lv in (3, 5) else 1.5, skip=protect)
            drop |= near - protect
        env = dict(os.environ); args = []
        if lv in (3, 5): env.update(STALL_STOP="0", EROUTE_ESC_EARLY="1", EROUTE_RRR_SEED="11" if lv == 3 else "13"); args = ["6"]
        if lv == 4: env["ROUTE_PNS"] = "1"
        desc = "drop %d (%s)%s" % (len(drop), ",".join(short(n) for n in sorted(drop))[:60], {1: "", 2: " +near 1.5mm", 3: " +near 3mm, 6 passes, esc early, seed 11", 4: " +near 1.5mm, pns", 5: " +near 3mm, 6 passes, esc early, seed 13"}[lv])
        t0 = time.time()
        keep = fork_run(B, Rn, lg)
        if not keep:
            say("ERROR CLOSE try %d: fork %s -> %s failed or the old run has no routes (%s)" % (t, os.path.basename(B), os.path.basename(Rn), lg)); break
        cmd = [LSH, "route", Rn] + args + ["--keep=" + keep] + (["--drop=" + ",".join(sorted(drop))] if drop else [])
        rc = run(cmd, lg, env)
        st = board_state(Rn); dt = time.time() - t0
        rec = dict(run=os.path.basename(Rn), level=lv, options=" ".join(cmd[2:]) + "".join(" %s=%s" % (k, env[k]) for k in ("STALL_STOP", "EROUTE_ESC_EARLY", "EROUTE_RRR_SEED", "ROUTE_PNS") if k in env and os.environ.get(k) != env[k]),
                   base=os.path.basename(B), dropped=sorted(drop), seconds=round(dt), rc=rc)
        if st is None:
            rec.update(opens=None); tries.append(rec)
            say("ERROR CLOSE try %d %s: route gave no scored board (rc %d), see %s" % (t, rec["run"], rc, lg)); stale += 1
        else:
            rec.update(board=st["board"], opens=st["unconnected"], open_nets=st["nets"], loss=st["loss"], drc_errors=st["drc"]); tries.append(rec)
            ok = st["drc"] <= st0["drc"]
            gain = ok and (st["unconnected"], st["loss"] or 0) < (best["unconnected"], best["loss"] or 0)
            say("CLOSE try %d %s: %s -> open %d, loss %s W, DRC errors %d, %.1f min%s" % (t, rec["run"], desc, st["unconnected"], st["loss"], st["drc"], dt / 60,
                "" if ok else " (more DRC errors than the start: not counted)"))
            if gain:
                stale = 0 if st["unconnected"] < best["unconnected"] else stale + 1
                best = dict(run=Rn, **st)
            else: stale += 1
        out.write("  log: %s\n" % lg)
        json.dump(dict(start=dict(run=name0, **{k: st0[k] for k in ("board", "unconnected", "loss", "drc", "nets")}), tries=tries,
                       best=os.path.basename(best["run"])), open(CD + "/close.json", "w"), indent=1)
        if best["unconnected"] == 0 or stale >= 2: break
    # ---- diagnosis of what is still open on the best board
    B = best["run"]; nB = os.path.basename(B); errs = []
    if best["unconnected"]:
        sl = CD + "/sites.log"; open(sl, "w").close(); run([LSH, "sites", B, "--cu"], sl)
        S = parse_sites(open(sl, errors="replace").read())
        J = {}
        if os.path.exists(B + "/routes.txt") and os.path.getsize(B + "/routes.txt") > 0:
            jl = CD + "/joins.log"; open(jl, "w").close(); e2 = dict(os.environ, JOINS_TRIAL="0"); run([LSH, "joins", B], jl, e2)
            J = parse_joins(open(jl, errors="replace").read())
        Lg = logs_of(B); seen = set()
        for o in best["opens"]:
            key = (o["net"], o["pad"])
            if key in seen: continue
            seen.add(key)
            view = "L view %s %.1f %.1f %.1f %.1f %s" % (nB, o["x"] - 3, o["y"] - 3, o["x"] + 3, o["y"] + 3, short(o["net"]))
            c, f = classify(o, Lg, S, J, view, soft)
            errs.append("ERROR OPEN %s %s at %.2f,%.2f: %s -> %s" % (short(o["net"]), o["pad"], o["x"], o["y"], c, f))
        if best["opens"] == [] and best["unconnected"]:
            errs.append("ERROR OPEN ? (the board's DRC lists none; see %s/%s.drc.json)" % (B, best["board"]))
    for i, e in enumerate(errs): say(e, quiet=i >= 8)
    if len(errs) > 8: print("... %d more ERROR OPEN lines in %s" % (len(errs) - 8, LOG))
    json.dump(dict(start=dict(run=name0, **{k: st0[k] for k in ("board", "unconnected", "loss", "drc", "nets")}), tries=tries,
                   best=nB, diagnosis=errs), open(CD + "/close.json", "w"), indent=1)
    if best["unconnected"] == 0: say("next: layout.sh clean %s" % nB)
    say("logs: %s (close.log, try<k>.log, close.json)" % CD)
    say("CLOSE best=%s open=%d loss=%s tries=%d" % (nB, best["unconnected"], best["loss"], len(tries)))
    sys.exit(0 if best["unconnected"] == 0 else 1)

if __name__ == "__main__":
    main()
