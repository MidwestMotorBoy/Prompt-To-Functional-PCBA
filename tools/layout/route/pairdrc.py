"""pairdrc.py <board.kicad_pcb> [--pairs=P:N,P:N] [--gap-tol=0.02] [--uncoupled=3] [--skew=1] [--keep=DIR]
KiCad's own differential-pair checks on a routed board: diff_pair_gap, diff_pair_uncoupled and skew.

KiCad finds a pair only by its net names (a P/N, +/- or _P/_N ending); USB_DP / USB_DM do not qualify, so its DRC
never checks them. This script copies the board (and its .kicad_pro / .kicad_dru) into a scratch folder, renames each
pair to <P>_P / <P>_N there (the net class assignment follows), adds three rules for each pair to the .kicad_dru:
  diff_pair_gap        the class gap (diff_pair_gap in the .kicad_pro) -0.01 / +gap-tol mm
  diff_pair_uncoupled  at most --uncoupled mm (default 3) of the pair run uncoupled
  skew                 at most --skew mm (default 1) between the two nets
runs kicad-cli DRC there (KICAD_MODE as for the kit, docker by default) and prints the violations of those three kinds
and the totals of the copy's DRC. The board itself is not changed. Pairs: --pairs, else as the router finds them
(route/pairs.py: nets of a pair net class whose names differ by _P/_N, +/-, DP/DM or P/N).
Exit 0 when the three kinds report nothing, 1 otherwise, 2 when the files are unusable."""
import sys, os, re, json, shutil, subprocess, tempfile, collections
HERE = os.path.dirname(os.path.abspath(__file__))
KINDS = ("diff_pair_gap_out_of_range", "diff_pair_uncoupled_length_too_long", "skew_out_of_range")


def pairs_from_pro(pro, pcb_text):
    """(P, N, gap) for each pair: nets of a pair class (route/pairs.py rules) found in the board file"""
    sys.path.insert(0, HERE)
    import pairs as _p
    P = json.load(open(pro)); ns = P.get("net_settings", {})
    cls = {c["name"]: c for c in ns.get("classes", [])}
    names = sorted(set(re.findall(r'\(net "([^"]+)"\)', pcb_text)) | set(re.findall(r'\(net \d+ "([^"]+)"\)', pcb_text)))
    of = {}
    for pat in ns.get("netclass_patterns", []) or []:
        for n in names:
            if re.fullmatch(re.escape(pat["pattern"]).replace(r"\*", ".*").replace(r"\?", "."), n): of.setdefault(n, pat["netclass"])
    for n, c in (ns.get("netclass_assignments") or {}).items():
        of[n] = c if isinstance(c, str) else (c[0] if c else "Default")
    out = []
    for a, b in _p.match_names(names, lambda n: of.get(n, "Default"), lambda c: c not in _p.SKIP_CLASSES and c in cls and cls[c].get("diff_pair_width")):
        out.append((a, b, float(cls[of[a]].get("diff_pair_gap", 0.2))))
    return out, cls, of


def main():
    a = [x for x in sys.argv[1:] if not x.startswith("--")]
    O = dict(x[2:].split("=", 1) if "=" in x else (x[2:], "1") for x in sys.argv[1:] if x.startswith("--"))
    if not a: print(__doc__); sys.exit(2)
    pcb = os.path.abspath(a[0]); base = pcb[:-len(".kicad_pcb")]
    pro, dru = base + ".kicad_pro", base + ".kicad_dru"
    if not os.path.exists(pro): print("no %s beside the board" % pro); sys.exit(2)
    txt = open(pcb, encoding="utf-8").read()
    found, cls, of = pairs_from_pro(pro, txt)
    if "pairs" in O:
        gaps = {p: g for p, n, g in found}
        found = []
        for w in O["pairs"].split(","):
            p, n = w.split(":")
            g = gaps.get(p) or float(cls.get(of.get(p, "Default"), {}).get("diff_pair_gap", 0.2))
            found.append((p, n, g))
    if not found: print("pairdrc: no pair on this board (give --pairs=P:N)"); sys.exit(2)
    tol = float(O.get("gap-tol", 0.02)); unc = float(O.get("uncoupled", 3.0)); skew = float(O.get("skew", 1.0))
    work = O.get("keep") or tempfile.mkdtemp(prefix="pairdrc.")
    os.makedirs(work, exist_ok=True)
    P = json.load(open(pro)); ns = P.setdefault("net_settings", {}); pats = ns.setdefault("netclass_patterns", []) or []
    rules = ["", "# pairdrc.py: KiCad's differential-pair checks on renamed copies of the pairs"]
    for k, (p, n, g) in enumerate(found):
        np_, nn_ = p + "_P", p + "_N"
        for old, new in ((p, np_), (n, nn_)):
            txt = re.sub(r'\(net "%s"\)' % re.escape(old), '(net "%s")' % new, txt)
            txt = re.sub(r'\(net (\d+) "%s"\)' % re.escape(old), r'(net \1 "%s")' % new, txt)
            c = of.get(old)
            if c: pats.append(dict(netclass=c, pattern=new))
        rules += ['(rule "pair %d gap and uncoupled length (%s / %s)"' % (k, p, n),
                  "\t(condition \"A.inDiffPair('%s_*')\")" % p,
                  "\t(constraint diff_pair_gap (min %.3fmm) (opt %.3fmm) (max %.3fmm))" % (max(g - 0.01, 0.0), g, g + tol),
                  "\t(constraint diff_pair_uncoupled (max %.3fmm)))" % unc,
                  '(rule "pair %d skew (%s / %s)"' % (k, p, n),
                  "\t(condition \"A.inDiffPair('%s_*')\")" % p,
                  "\t(constraint skew (max %.3fmm)))" % skew]
    ns["netclass_patterns"] = pats
    open(os.path.join(work, "t.kicad_pcb"), "w", encoding="utf-8").write(txt)
    json.dump(P, open(os.path.join(work, "t.kicad_pro"), "w"), indent=2)
    old = open(dru).read() if os.path.exists(dru) else "(version 1)\n"
    open(os.path.join(work, "t.kicad_dru"), "w").write(old.rstrip() + "\n" + "\n".join(rules) + "\n")
    env = os.environ.copy()
    cmd = "kicad-cli pcb drc --severity-all --format json -o t.drc.json t.kicad_pcb >/dev/null 2>&1"
    subprocess.run(["bash", "-c", '. "%s/../env.sh"; kicad_run "%s" "%s"' % (HERE, work, cmd)], env=env, check=False)
    try: d = json.load(open(os.path.join(work, "t.drc.json")))
    except Exception as e: print("pairdrc: KiCad DRC gave no report (%s); files in %s" % (e, work)); sys.exit(2)
    V = d.get("violations", [])
    bad = [v for v in V if v["type"] in KINDS]
    errs = collections.Counter(v["type"] for v in V if v["severity"] == "error")
    for p, n, g in found: print("pair %s / %s: gap %.3f (+%.3f / -0.01), uncoupled max %.1f mm, skew max %.1f mm" % (p, n, g, tol, unc, skew))
    for v in bad:
        print("  %s %s: %s" % (v["severity"].upper(), v["type"], v.get("description", "")))
        for it in v.get("items", [])[:2]: print("      %s" % it.get("description", ""))
    print("pairdrc: %d pair violations (%s); copy's DRC: %d errors %s, %d unconnected%s" % (
        len(bad), ", ".join("%s %d" % kv for kv in collections.Counter(v["type"] for v in bad).items()) or "none",
        sum(errs.values()), dict(errs), len(d.get("unconnected_items", [])), "" if "keep" in O else ""))
    if "keep" not in O: shutil.rmtree(work, ignore_errors=True)
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
