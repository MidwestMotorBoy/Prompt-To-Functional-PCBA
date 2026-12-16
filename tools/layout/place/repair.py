"""repair.py <run> <tool moves file> [--rounds=4] [--r=1.2] [passives.py options...]
Router-in-the-loop clean-up of tool-placed parts. Each round:
  1. layout.sh place <run> (planned copper, LOSS sum) and layout.sh sites <run> --trial --cu (trial route);
  2. from the trial's FAIL / WARN lines: every pin it names gets a no-part disc of --r mm; tool-placed parts named
     as blocking that pin's via sites, or standing within --r of a pin it reports boxed, are taken up;
  3. passives.py places only those parts again, with every disc so far as a keep-out;
  4. the round is kept only if boxed + shut-in nets drop and the planned loss does not rise by more than 0.005 W;
     otherwise the run goes back to the round before and the loop stops.
The run's moves.txt must be the agent's lines followed by the tool lines of <tool moves file> (absolute REF x y rN
lines, as passives.py --moves writes). Prints one line per round and 'repair: kept <n> rounds, boxed <a> -> <b>,
loss <x> -> <y> W'."""
import sys, os, re, json, subprocess, shutil
HERE = os.path.dirname(os.path.abspath(__file__))
LAYOUT = os.path.dirname(HERE)

def sh(cmd):
    return subprocess.run(cmd, shell=True, capture_output=True, text=True).stdout

def measure(run, rdir):
    out = sh("bash %s/layout.sh place %s %s/moves.txt 2>&1" % (LAYOUT, run, rdir))
    m = re.search(r"LOSS sum ([\d.]+) W", out); loss = float(m.group(1)) if m else 9.9
    sh("bash %s/layout.sh sites %s --trial --cu 2>&1" % (LAYOUT, run))
    S = json.load(open(os.path.join(rdir, "sites.json")))
    items = [("fail", f) for f in S.get("fail", [])] + [("warn", w) for w in S.get("warn", [])]
    nbad = sum(1 for k, f in items if f.get("kind") in ("SHUTIN", "BOXED"))
    return loss, nbad, items

def main():
    a = [x for x in sys.argv[1:] if not x.startswith("--")]
    opt = dict((x[2:].split("=", 1) + [""])[:2] for x in sys.argv[1:] if x.startswith("--"))
    run, toolf = a[0], a[1]
    rdir = os.path.join(os.environ.get("LAYOUT_RUNS", ""), run) if not os.path.isdir(run) else run
    rounds = int(opt.pop("rounds", 4)); rad = float(opt.pop("r", 1.2))
    pv_opts = " ".join("--%s=%s" % kv for kv in opt.items())
    tool = [l for l in open(toolf) if l.strip() and not l.startswith("#")]
    toolrefs = {l.split()[0] for l in tool}
    agent = [l for l in open(os.path.join(rdir, "moves.txt"))]
    n_agent = len(agent) - len(tool) - 1                       # agent lines, then '# passives.py' header + tool lines
    agent = agent[:max(n_agent, 0)]
    loss0, bad0, items = measure(run, rdir)
    print("repair: start  loss %.3f W, boxed/shut-in %d" % (loss0, bad0), flush=True)
    discs = []; best = (loss0, bad0); kept = 0
    for k in range(rounds):
        take = set(); new = []
        for kind, f in items:
            if f.get("kind") not in ("SHUTIN", "BOXED"): continue
            t = f.get("what", "")
            for m in re.finditer(r"at \(?([\d.]+),\s*([\d.]+)\)?", t):
                new.append([float(m.group(1)), float(m.group(2)), rad])
            for m in re.finditer(r"blocked by ([^;]+)", t):
                for r in re.findall(r"([A-Z]+\d+) \(", m.group(1)):
                    if r in toolrefs: take.add(r)
        if not new: break
        discs += new
        # parts near the new discs
        P = json.load(open(os.path.join(rdir, "placement.json")))
        sys.path.insert(0, HERE); import plib
        B = plib.Board(os.path.join(rdir, "base.e.json")); B.set(P)
        for x, y, r0 in new:
            for r in toolrefs:
                c = B.court(r)
                if plib.box_gap(c, [x, y, x, y]) < r0: take.add(r)
        if not take: break
        json.dump(discs, open(os.path.join(rdir, "avoid.json"), "w"))
        shutil.copy(os.path.join(rdir, "moves.txt"), os.path.join(rdir, "moves.repair%d.bak" % k))
        sh("%s %s/passives.py %s/base.e.json %s/placement.json %s/rp.json --refs=%s --avoid=%s/avoid.json --moves=%s/rp.moves --copper=%s/copper.txt %s"
           % (sys.executable, HERE, rdir, rdir, rdir, ",".join(sorted(take)), rdir, rdir, rdir, pv_opts))
        rp = [l for l in open(os.path.join(rdir, "rp.moves")) if l.strip() and not l.startswith("#")]
        moved = {l.split()[0]: l for l in rp}
        tool = [moved.get(l.split()[0], l) for l in tool]
        with open(os.path.join(rdir, "moves.txt"), "w") as f:
            f.write("".join(agent) + "# passives.py + repair round %d\n" % (k + 1) + "".join(tool))
        loss, bad, items2 = measure(run, rdir)
        print("repair: round %d  moved %d parts, loss %.3f W, boxed/shut-in %d" % (k + 1, len(moved), loss, bad), flush=True)
        if bad < best[1] and loss <= best[0] + 0.005:
            best = (loss, bad); items = items2; kept += 1
            open(toolf, "w").write("# passives.py + repair\n" + "".join(tool))
        else:
            shutil.copy(os.path.join(rdir, "moves.repair%d.bak" % k), os.path.join(rdir, "moves.txt"))
            measure(run, rdir)
            break
    print("repair: kept %d rounds, boxed/shut-in %d -> %d, loss %.3f -> %.3f W" % (kept, bad0, best[1], loss0, best[0]))

if __name__ == "__main__":
    main()
