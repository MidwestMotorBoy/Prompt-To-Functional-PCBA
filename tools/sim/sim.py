#!/usr/bin/env python3
"""Circuit simulation gate: ngspice decks generated from a design's own netlist, a controller card and sim.json.

  python3 tools/sim/sim.py gate designs/hvboost            run every check in designs/hvboost/sim.json
  python3 tools/sim/sim.py gate designs/hvboost --only loop
  python3 tools/sim/sim.py gate designs/hvboost --set R204=56k C206=27n   try part values without editing top.py
  python3 tools/sim/sim.py selftest                         known-answer tests (a broken deck or model fails here)
  python3 tools/sim/sim.py checks                           list the check kinds

Writes <design>/out/sim/results.json (one row per check and corner) and <design>/out/sim/decks/ (every deck run, with
ngspice's output). Exit 0 = every hard check passed, 1 = a check failed, 2 = the tool or a deck broke.
Nothing is sent anywhere: ngspice runs locally. See tools/sim/README.md.
"""
import argparse, importlib, json, os, sys, time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from simlib import runner                     # noqa: E402
from simlib.design import Design              # noqa: E402

CHECKS = ["loop", "startup", "spread", "stress"]


def load_check(kind):
    return importlib.import_module("checks." + kind)


def fmt(v):
    if v is None:
        return "-"
    if isinstance(v, bool):
        return "yes" if v else "no"
    if isinstance(v, float):
        return "%.4g" % v
    return str(v)


def gate(args):
    sets = dict(kv.split("=", 1) for kv in (args.set or []))
    d = Design(args.design, args.out, sets)
    if not d.spec:
        print("%s has no sim.json: nothing to simulate (a design with no regulator loop, threshold divider or stress "
              "case needs none)" % d.name)
        return 0
    outdir = os.path.join(d.out, "sim" if not sets else "sim_set")
    os.makedirs(os.path.join(outdir, "decks"), exist_ok=True)
    rows, broken = [], []
    t0 = time.time()
    for entry in d.spec["checks"]:
        kind = entry["kind"]
        if args.only and kind not in args.only:
            continue
        try:
            rows += load_check(kind).run(entry, d, os.path.join(outdir, "decks"))
        except runner.SimError as e:
            broken.append({"check": entry.get("name", kind), "error": str(e)})
    hard_fail = [r for r in rows if r.get("hard", True) and r["pass"] is False]
    soft_fail = [r for r in rows if not r.get("hard", True) and r["pass"] is False]
    res = {"design": d.name, "set": sets, "ngspice": runner.version(), "seconds": round(time.time() - t0, 1),
           "pass": not hard_fail and not broken, "hard_failures": len(hard_fail), "warnings": len(soft_fail),
           "broken": broken, "rows": rows}
    json.dump(res, open(os.path.join(outdir, "results.json"), "w"), indent=1)
    # summary: worst row per check and limit
    print("SIM %s%s (ngspice %s, %.1f s): %s" % (d.name, (" with " + " ".join("%s=%s" % kv for kv in sets.items())) if sets else "", res["ngspice"], res["seconds"],
          "PASS" if res["pass"] else "FAIL"))
    groups = {}
    for r in rows:
        groups.setdefault((r["check"], r["metric"]), []).append(r)
    for (chk, met), rs in groups.items():
        bad = [r for r in rs if r["pass"] is False]
        worst = min(rs, key=lambda r: r.get("margin", 0) if r.get("margin") is not None else 1e9)
        print("  %-4s %-22s %-14s worst %-9s limit %-12s at %s%s" % (
            "ok" if not bad else ("FAIL" if worst.get("hard", True) else "warn"), chk, met, fmt(worst["value"]),
            worst.get("limit_text", fmt(worst.get("limit"))), worst.get("corner", ""),
            ("  (%d of %d corners fail)" % (len(bad), len(rs))) if bad else ""))
    for b in broken:
        print("  BROKEN %s: %s" % (b["check"], b["error"].splitlines()[0]))
    print("  results: %s" % os.path.relpath(os.path.join(outdir, "results.json")))
    return 2 if broken else (1 if hard_fail else 0)


def selftest(args):
    import tests.known_answers as ka
    return ka.main()


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    g = sub.add_parser("gate"); g.add_argument("design"); g.add_argument("--out", default="out")
    g.add_argument("--only", nargs="*")
    g.add_argument("--set", nargs="*", metavar="REF=VALUE", help="override part values (results go to out/sim_set/)")
    sub.add_parser("selftest")
    sub.add_parser("checks")
    a = ap.parse_args()
    if a.cmd == "gate":
        sys.exit(gate(a))
    if a.cmd == "selftest":
        sys.exit(selftest(a))
    for k in CHECKS:
        try:
            print("%-8s %s" % (k, (load_check(k).__doc__ or "").strip().splitlines()[0]))
        except ImportError:
            print("%-8s (not built)" % k)


if __name__ == "__main__":
    main()
