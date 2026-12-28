#!/usr/bin/env python3
"""Score the table reader against hand-read limits files: draft every part whose PDF is present, compare per pin, run
the row-level check, and (optionally) promote with a second reader's answers.

usage: eval_hand.py <hand limits dir> <pdf dir> [--answers DIR] [--parts real_parts.json] [--pcbparts DIR] [--stpins DIR] [--out DIR]
  The symbol pin names given to the reader are the pins the hand file names (rows and no_limit), since the symbol
  libraries are not all in the repo; that tells the reader the names, not which row each pin belongs to.
  --answers: <DIR>/<PART>.json, answers to `ds_limits.py packet` from a second reader (an LLM or a person).
Prints one line per part and the totals: match / differ / hand only / draft only, row-check failures, and with
--answers the promote counts (verified / draft / check)."""
import argparse, glob, json, os, sys
from collections import Counter
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ds_limits as D

ap = argparse.ArgumentParser(); ap.add_argument("hand"); ap.add_argument("pdfs"); ap.add_argument("--answers")
ap.add_argument("--parts"); ap.add_argument("--pcbparts", default=os.environ.get("SS_PCBPARTS"))
ap.add_argument("--stpins", default=os.environ.get("SS_STPINS")); ap.add_argument("--out")
x = ap.parse_args()
parts = json.load(open(x.parts)) if x.parts else {}
tot, ptot, diffs = Counter(), Counter(), []
for f in sorted(glob.glob(os.path.join(x.hand, "*.json"))):
    h, n = json.load(open(f)), os.path.basename(f)[:-5]
    pdf = os.path.join(x.pdfs, str(h.get("pdf", "")))
    if "pdf" not in h or not os.path.exists(pdf): print(f"skip {n}: {'waiver' if 'waiver' in h else 'no pdf'}"); continue
    pins = sorted({p for k in ("abs_max", "rec_max", "no_limit", "tested_max") for r in h.get(k, []) for p in r["pins"]})
    d = D.draft(pdf, n, pins)
    c = Counter(r[4] for r in D.compare(d, h)); tot += c
    diffs += [(n,) + r for r in D.compare(d, h) if r[4] == "differ"]
    fails = sum(not v.startswith("ok") for *_, v in D.check(d, pdf))
    line = f"{n:14} " + "  ".join(f"{k} {c[k]}" for k in ("match", "differ", "hand only", "draft only")) + f"  row-check fails {fails}"
    if x.answers:
        a = os.path.join(x.answers, n + ".json")
        mpn, lcsc = next((v for k, v in parts.items() if k.endswith(f"/{n}.json")), [None, None])
        L = D.promote(d, pdf, mpn, lcsc, x.pcbparts, x.stpins, None, True, json.load(open(a)) if os.path.exists(a) else None)
        ptot += Counter(L["_draft"]["promote"]); line += "  promote " + json.dumps(L["_draft"]["promote"])
        d = L
    if x.out:
        os.makedirs(x.out, exist_ok=True); json.dump(d, open(os.path.join(x.out, n + ".json"), "w"), indent=1, ensure_ascii=False)
    print(line)
print("total", dict(tot)); [print("  differ", r) for r in diffs]
if x.answers: print("promote", dict(ptot))
