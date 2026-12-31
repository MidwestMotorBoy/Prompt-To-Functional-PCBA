"""Seeded-fault test for tools/fab/gerber_dfm.py:  python3 tools/fab/tests/test_gerber_dfm.py [gerbers.zip]
Takes a package that passes (default fixtures/pdtap-6l-gerbers.zip, the first PD Tap, 6 layers, outline x 100..158, y 100..136),
plants one fault at a time by editing the gerber / Excellon text, and checks the gate fails on the right check
and nothing unrelated turns red. Needs gerbonara and shapely."""
import sys, os, re, json, shutil, zipfile, tempfile, subprocess
HERE = os.path.dirname(os.path.abspath(__file__)); FAB = os.path.dirname(HERE); ROOT = os.path.dirname(os.path.dirname(FAB))
SRC = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "fixtures/pdtap-6l-gerbers.zip")

def gerb_add(text, ap, cmds):
    """append strokes with a new aperture before M02 (gerber coords: 1e-6 mm, y as plotted = -KiCad y)"""
    body = "%%ADD999%s*%%\nD999*\n%s\n" % (ap, "\n".join(cmds))
    return text.replace("M02*", body + "M02*")

def c(x, y): return "X%dY%d" % (round(x * 1e6), round(-y * 1e6))

def drill_add(text, hits, tool=None):
    if tool:   # new tool in the header, before the '%' that ends it
        text = text.replace("\n%\n", "\nT99C%.3f\n%%\n" % tool, 1); sel = "T99"
    else: sel = "T1"
    return text.replace("M30", sel + "\n" + "\n".join("X%.3fY%.3f" % (x, -y) for x, y in hits) + "\nM30")

def find(names, pat): return next(n for n in names if re.search(pat, n))

FAULTS = {   # name: (expected failing check, or "check:warn" for a warning only, edit(files dict) -> None)
    "silk past edge":    ("extents:warn",   lambda f, n: f.__setitem__(find(n, r"F_Silk"), gerb_add(f[find(n, r"F_Silk")], "C,0.150000", [c(120, 101) + "D02*", c(120, 99.2) + "D01*"]))),
    "copper at edge":    ("edge",      lambda f, n: f.__setitem__(find(n, r"B_Cu"), gerb_add(f[find(n, r"B_Cu")], "C,0.300000", [c(140, 135.95) + "D02*", c(142, 135.95) + "D01*"]))),
    "overlapping holes": ("drill",     lambda f, n: f.__setitem__(find(n, r"-PTH"), drill_add(f[find(n, r"-PTH")], [(125.0, 133.5), (125.15, 133.5)]))),
    "hole at edge":      ("drill",     lambda f, n: f.__setitem__(find(n, r"-PTH"), drill_add(f[find(n, r"-PTH")], [(157.9, 118.0)]))),
    "tiny drill":        ("drill",     lambda f, n: f.__setitem__(find(n, r"-PTH"), drill_add(f[find(n, r"-PTH")], [(150.0, 133.0)], tool=0.1))),
    "bare plated hole":  ("ring",      lambda f, n: f.__setitem__(find(n, r"-PTH"), drill_add(f[find(n, r"-PTH")], [(150.0, 133.0)]))),
    "missing layer":     ("layers",    lambda f, n: f.pop(find(n, r"B_Mask"))),
    "short on F.Cu":     ("clearance", lambda f, n: f.__setitem__(find(n, r"F_Cu"), f[find(n, r"F_Cu")].replace("M02*",
                              "%TO.N,FAKE_NET*%\n%ADD998C,0.200000*%\nD998*\n" + c(110.6, 114.0) + "D02*\n" + c(110.6, 116.0) + "D01*\n%TD*%\nM02*"))),
}

def run(files, tmp, tag):
    d = os.path.join(tmp, tag); os.makedirs(d)
    for k, v in files.items(): open(os.path.join(d, k), "w").write(v)
    out = os.path.join(d, "r.json")
    subprocess.run([sys.executable, os.path.join(FAB, "gerber_dfm.py"), d, "--json", out], capture_output=True)
    return json.load(open(out))

def main():
    z = zipfile.ZipFile(SRC); base = {n: z.read(n).decode() for n in z.namelist()}
    tmp = tempfile.mkdtemp(); bad = 0
    try:
        r = run(base, tmp, "base")
        reds = [k for k, v in r["checks"].items() if v == "FAIL"]
        print("base package: %s %s" % (r["result"], reds or ""))
        if reds: print("  the base must pass; fix it first"); return 1
        for i, (name, (want, edit)) in enumerate(FAULTS.items()):
            f = dict(base); edit(f, list(f)); r = run(f, tmp, "f%d" % i)
            reds = [k for k, v in r["checks"].items() if v == "FAIL"]
            # the planted holes have no pads, so "ring" may fail too; copper over the edge is also outside the outline
            if want.endswith(":warn"): ok = not reds and r["checks"].get(want[:-5]) == "warn"   # silk past the edge warns (Logan, 2026-12-26)
            else: ok = want in reds and set(reds) <= {want, "ring" if want == "drill" else want, "extents" if want == "edge" else want}
            bad += not ok
            print("%-18s expect %-9s got %-22s %s" % (name, want, ",".join(reds) or "pass", "ok" if ok else "MISSED"))
    finally:
        shutil.rmtree(tmp)
    print("gerber_dfm: %d of %d seeded faults caught on the right check" % (len(FAULTS) - bad, len(FAULTS)))
    return 1 if bad else 0

if __name__ == "__main__":
    sys.exit(main())
