#!/usr/bin/env python3
"""Bring-up stage: plan the first power-up of a design-as-code board and keep its measurements against the predictions.

usage:
  bringup.py plan    <design dir> [--grade <layout grade dir>]   write bringup/plan.json, plan.md, log.csv
  bringup.py gate    <design dir>                                check the stored plan (exit 1 on errors)
  bringup.py record  <design dir> --board <serial> [--rev A] <check id> <value> [unit]
                     [--instrument ..] [--note ..] [--ring f1_hz,f2_hz,cadd_pF]
  bringup.py import  <design dir> --board <serial> [--rev A] <filled log.csv>
  bringup.py compare <design dir> [--board <serial>]            measured against predicted, per board
  bringup.py calib   [repo root]                               ratio measured / predicted per model, all boards
  bringup.py all     [repo root]                               plan + gate for every designs/* that has a netlist

No instrument is driven from here: the person at the bench reads the meters and records the values.
"""
import argparse, glob, os, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))


def num(x):
    try:
        return float(x)
    except ValueError:
        return x


def main(argv):
    ap = argparse.ArgumentParser(prog="bringup.py", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    a = sub.add_parser("plan"); a.add_argument("design"); a.add_argument("--grade"); a.add_argument("--out")
    a = sub.add_parser("gate"); a.add_argument("design")
    a = sub.add_parser("record"); a.add_argument("design"); a.add_argument("--board", required=True); a.add_argument("--rev", default="A")
    a.add_argument("check"); a.add_argument("value", nargs="?"); a.add_argument("unit", nargs="?")
    a.add_argument("--instrument", default=""); a.add_argument("--note", default=""); a.add_argument("--conditions", default="")
    a.add_argument("--ring"); a.add_argument("--by", default="")
    a = sub.add_parser("import"); a.add_argument("design"); a.add_argument("--board", required=True); a.add_argument("--rev", default="A")
    a.add_argument("csv"); a.add_argument("--by", default="")
    a = sub.add_parser("compare"); a.add_argument("design"); a.add_argument("--board")
    a = sub.add_parser("calib"); a.add_argument("root", nargs="?", default=ROOT)
    a = sub.add_parser("all"); a.add_argument("root", nargs="?", default=ROOT)
    o = ap.parse_args(argv)

    if o.cmd == "plan":
        import plan
        p, out = plan.main(o.design, o.grade, o.out)
        print(f"{p['board']}: {len(p['checks'])} checks in {len(p['stages'])} stages, {len(p['states'])} power states, "
              f"{len(p['findings'])} findings -> {out}/plan.md")
        for f in p["findings"]:
            print(f"  {f['level']}: {f['text']}")
    elif o.cmd == "gate":
        import gate
        err, warn = gate.gate(o.design)
        for w in warn:
            print("warn:", w)
        for e in err:
            print("ERROR:", e)
        print(f"gate: {'FAIL' if err else 'pass'} ({len(err)} errors, {len(warn)} warnings)")
        return 1 if err else 0
    elif o.cmd == "record":
        import measure
        ring = tuple(float(x) for x in o.ring.split(",")) if o.ring else None
        if o.value is None and not ring:
            raise SystemExit("give a value, or --ring f1,f2,cadd_pF")
        rec, vd = measure.record(o.design, o.board, o.check, num(o.value) if o.value is not None else None, o.unit, o.rev,
                                 o.instrument, o.note, o.conditions, ring, o.by)
        extra = f" (L {rec['ring']['L_nH']} nH, C_par {rec['ring']['Cpar_pF']} pF)" if ring else ""
        print(f"{o.check} = {rec['value']} {rec['unit'] or ''}{extra}: {vd}")
    elif o.cmd == "import":
        import measure
        print(f"{measure.import_csv(o.design, o.board, o.csv, o.rev, o.by)} readings recorded")
    elif o.cmd == "compare":
        import measure
        print(measure.compare(o.design, o.board))
    elif o.cmd == "calib":
        import measure
        print(measure.calib(o.root))
    elif o.cmd == "all":
        import plan, gate
        bad = 0
        for nl in sorted(glob.glob(os.path.join(o.root, "designs", "*", "out", "netlist.json"))):
            dd = os.path.dirname(os.path.dirname(nl))
            p, out = plan.main(dd)
            err, warn = gate.gate(dd)
            bad += bool(err)
            print(f"{p['board']:10s} {len(p['checks']):3d} checks  {len(p['findings'])} findings  gate {'FAIL' if err else 'pass'} "
                  f"({len(err)} errors, {len(warn)} warnings)")
            for e in err:
                print("   ERROR:", e)
        return 1 if bad else 0
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]) or 0)
