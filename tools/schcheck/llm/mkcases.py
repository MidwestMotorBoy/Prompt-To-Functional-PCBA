"""Build blind review cases from a bench run: each design's clean build plus every real
mutant that no rule gate caught, shuffled, one text packet per case, and a key file.

usage: mkcases.py <bench out dir> <packets dir> <key.json>
Needs SYMBOL_DIRS (and MONOLITH_SYMBOLS for monolith), as bench.py does.
"""
import json, os, random, subprocess, sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", "..", ".."))


def main(bench, out, keyfile):
    C = json.load(open(os.path.join(HERE, "..", "designs.json")))
    os.makedirs(out, exist_ok=True)
    cases = []
    for name, c in C.items():
        r = json.load(open(os.path.join(bench, name, "results.json")))
        good = os.path.join(ROOT, c["build"]) if c.get("build") else os.path.join(bench, name, "good")
        cases.append((name, "clean", good, None))
        for m in r["mutants"]:
            if not m["caught_by"] and not m.get("benign"):
                cases.append((name, m["id"], os.path.join(bench, name, "muts", m["id"]), m))
    random.Random(7).shuffle(cases)
    key = {}
    for i, (name, mid, path, m) in enumerate(cases):
        cid = f"case{i + 1:02d}"
        cc = C[name]
        dirs = [os.environ["SYMBOL_DIRS"]] + [os.path.join(ROOT, x) for x in cc.get("symbols", [])]
        if cc.get("monolith_symbols"):
            dirs.append(os.environ["MONOLITH_SYMBOLS"])
        env = dict(os.environ, SYMBOL_DIRS=os.pathsep.join(dirs),
                   PYTHONPATH=os.path.join(ROOT, "spikes", "01-blocks-as-code", "design"))
        subprocess.run([sys.executable, os.path.join(HERE, "packet.py"), path,
                        os.path.join(ROOT, cc["limits"]), os.path.join(ROOT, cc["limitsmap"]),
                        os.path.join(out, cid + ".md"), "--brief", os.path.join(ROOT, cc["design"], "README.md")],
                       env=env, check=True)
        key[cid] = {"design": name, "mutant": mid, "note": m and m["note"], "class": m and m["class"],
                    "ops": m and m["ops"]}
    json.dump(key, open(keyfile, "w"), indent=1)
    print(len(cases), "cases")


if __name__ == "__main__":
    if len(sys.argv) != 4:
        sys.exit(__doc__)
    main(*sys.argv[1:])
