"""try.py <run dir> <snippet moves file> [--window=x0,y0,x1,y1] [--margin=4] [--keep]
The what-if of layout.sh try: what a few move lines would do, in under a minute, before you commit them.

Takes the run's moves.txt as it stands, adds the snippet's lines after it, and compares before / after:
  - a local trial route (sites.py --trial --noalone) of every signal net with a pad in the window (default: the
    courtyards of the parts the snippet moves, before and after, plus --margin mm): nets left boxed in, by name;
  - the room check (room.py): fan-out bands, plane-stitched ends without a via spot, parts in power-pin mouths;
  - the placement check (pcheck.py): FAIL lines that appear, and the change in each WARN count.
--keep appends the snippet to moves.txt when nothing got worse (no new FAIL, no more boxed nets, no new room warn).
The trial route is deterministic: the same placement gives the same answer, so a difference is the move's doing.
Last line: 'TRY boxed <a> -> <b> | room warns <c> -> <d> | check fails <e> -> <f> | <verdict>'."""
import sys, os, json, re, subprocess, tempfile, collections
from concurrent.futures import ThreadPoolExecutor
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import plib

def run(cmd):
    return subprocess.run(cmd, capture_output=True, text=True)

def main():
    a = [x for x in sys.argv[1:] if not x.startswith("--")]
    opt = dict((x[2:].split("=", 1) + [""])[:2] for x in sys.argv[1:] if x.startswith("--"))
    R, snip = a[0], a[1]
    base = os.path.join(R, "base.e.json"); moves = os.path.join(R, "moves.txt")
    tmp = tempfile.mkdtemp(prefix="try_", dir=R)
    m_new = os.path.join(tmp, "moves.txt")
    open(m_new, "w").write(open(moves).read().rstrip("\n") + "\n# ---- try\n" + open(snip).read())
    p_old, p_new = os.path.join(tmp, "old.json"), os.path.join(tmp, "new.json")
    for m, p in ((moves, p_old), (m_new, p_new)):
        r = run([sys.executable, os.path.join(HERE, "eplace.py"), base, m, p])
        if r.returncode: print(r.stdout[-1500:], r.stderr[-1500:]); sys.exit(1)
    P0, P1 = json.load(open(p_old)), json.load(open(p_new))
    changed = sorted(r for r in set(P0) | set(P1) if P0.get(r) != P1.get(r))
    if not changed: print("TRY: the snippet moves nothing"); sys.exit(0)
    if opt.get("window"): win = list(map(float, opt["window"].split(",")))
    else:
        mg = float(opt.get("margin", 4.0)); bx = []
        for P in (P0, P1):
            B = plib.Board(base); B.set(P)
            bx += [B.court(r) for r in changed]
        win = [min(b[0] for b in bx) - mg, min(b[1] for b in bx) - mg, max(b[2] for b in bx) + mg, max(b[3] for b in bx) + mg]
    ws = ",".join("%.2f" % v for v in win)
    def trial(p, tag):
        j = os.path.join(tmp, tag + ".sites.json")
        run([sys.executable, os.path.join(HERE, "sites.py"), base, p, "--trial", "--noalone", "--window=" + ws, "--json=" + j, "--quiet", "--jobs=1"])
        S = json.load(open(j))
        return {re.match(r"([^:]+):", w["what"]).group(1): w["what"] for w in S["warn"] + S["fail"] if w["kind"] in ("BOXED", "SHUTIN")}
    def room(p, tag):
        j = os.path.join(tmp, tag + ".room.json")
        run([sys.executable, os.path.join(HERE, "room.py"), base, p, "--json=" + j, "--quiet"])
        return {w["what"] for w in json.load(open(j))["warn"]}
    def check(p, tag):
        j = os.path.join(tmp, tag + ".check.json")
        run([sys.executable, os.path.join(HERE, "pcheck.py"), base, p, "--json=" + j, "--quiet"])
        C = json.load(open(j)); return {f["kind"] + " " + f["what"] for f in C["fail"]}, collections.Counter(C["counts"])
    with ThreadPoolExecutor(4) as ex:
        f = [ex.submit(trial, p_old, "old"), ex.submit(trial, p_new, "new"), ex.submit(room, p_old, "old"), ex.submit(room, p_new, "new"),
             ex.submit(check, p_old, "old"), ex.submit(check, p_new, "new")]
        t0, t1, r0, r1, (f0, c0), (f1, c1) = [x.result() for x in f]
    print("TRY %d parts moved: %s" % (len(changed), " ".join(changed[:20]) + (" ..." if len(changed) > 20 else "")))
    print("window %s" % ws)
    for n in sorted(set(t1) - set(t0)): print("  NEW BOXED   " + t1[n])
    for n in sorted(set(t0) - set(t1)): print("  FREED       " + t0[n])
    for n in sorted(set(t0) & set(t1)): print("  still boxed " + t1[n])
    for w in sorted(r1 - r0): print("  new room    " + w)
    for w in sorted(r0 - r1): print("  room gone   " + w)
    for w in sorted(f1 - f0): print("  NEW FAIL    " + w)
    for w in sorted(f0 - f1): print("  fail gone   " + w)
    dk = sorted(k for k in set(c0) | set(c1) if c0[k] != c1[k] and k not in ("OVERLAP",))
    if dk: print("  check counts: " + ", ".join("%s %d -> %d" % (k, c0[k], c1[k]) for k in dk))
    worse = bool(set(t1) - set(t0)) or bool(f1 - f0) or len(r1 - r0) > len(r0 - r1)
    better = (len(t1) < len(t0) or len(r0 - r1) > len(r1 - r0)) and not worse
    verdict = "better" if better else "worse" if worse else "no change the checks can see"
    print("TRY boxed %d -> %d | room warns %d -> %d | check fails %d -> %d | %s" % (len(t0), len(t1), len(r0), len(r1), len(f0), len(f1), verdict))
    if "keep" in opt and not worse:
        open(moves, "a").write("\n# ---- kept from layout.sh try\n" + open(snip).read())
        print("kept: snippet appended to %s (run layout.sh moves to refresh the picture)" % moves)

if __name__ == "__main__":
    main()
