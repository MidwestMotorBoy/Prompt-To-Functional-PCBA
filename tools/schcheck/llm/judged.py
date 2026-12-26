"""Tally hand/judge verdicts on the blind reviews.

usage: judged.py <key.json> <judge_a.json> [<judge_b.json> ...]
Each judge file: {"caseNN": {"r1": [found, index, reason], ...}}. A run counts as a catch only
when every judge says found. Prints per-run, any/2-of-3/3-of-3, held-out and per-class counts.
"""
import json, sys
from collections import defaultdict

DESIGNS = json.load(open(__import__("os").path.join(__import__("os").path.dirname(__file__), "..", "designs.json")))


def main(keyf, *judges):
    key = json.load(open(keyf))
    J = [json.load(open(f)) for f in judges]
    cases = sorted(c for c, v in key.items() if v["class"])
    runs = sorted(J[0][cases[0]].keys())
    ok = {(c, r): all(bool(j[c][r][0]) for j in J) for c in cases for r in runs}
    if len(J) > 1:
        agree = sum(len({bool(j[c][r][0]) for j in J}) == 1 for c in cases for r in runs)
        print(f"judges agree on {agree}/{len(cases) * len(runs)} verdicts")
    n = len(cases)
    for r in runs:
        print(f"{r} alone: {sum(ok[(c, r)] for c in cases)}/{n}")
    hits = {c: sum(ok[(c, r)] for r in runs) for c in cases}
    for m in range(1, len(runs) + 1):
        print(f"found in at least {m} of {len(runs)} runs: {sum(h >= m for h in hits.values())}/{n}")
    held = [c for c in cases if DESIGNS[key[c]["design"]].get("held_out")]
    for m in (1, 2):
        print(f"held-out, at least {m}: {sum(hits[c] >= m for c in held)}/{len(held)}")
    cl = defaultdict(lambda: [0, 0, 0, 0])
    for c in cases:
        x = cl[key[c]["class"]]
        x[0] += 1; x[1] += ok[(c, runs[0])]; x[2] += hits[c] >= 1; x[3] += hits[c] >= 2
    print("\n| class | n | one run | any run | 2 of 3 |\n|---|---|---|---|---|")
    for k, v in sorted(cl.items()):
        print(f"| {k} | " + " | ".join(map(str, v)) + " |")


if __name__ == "__main__":
    if len(sys.argv) < 3:
        sys.exit(__doc__)
    main(*sys.argv[1:])
