"""courtyards.py <board.kicad_pcb>... [--table=out.json]

Courtyard area of every footprint on KiCad boards (bounding box of its F.CrtYd / B.CrtYd shapes, mm2), with no
KiCad needed. Prints per board: parts, courtyard sum, outline area, utilisation. With --table, writes the median
courtyard area per footprint name and per package class (the table `area_table.json` that `req.py` uses to
estimate board area from a parts list before a schematic exists).
"""
import json, re, statistics, sys

def sexp(text):
    tok = re.findall(r'\(|\)|"(?:[^"\\]|\\.)*"|[^\s()]+', text)
    stack, cur = [], []
    for t in tok:
        if t == "(":
            stack.append(cur); cur = []
        elif t == ")":
            done = cur; cur = stack.pop(); cur.append(done)
        else:
            cur.append(t[1:-1] if t.startswith('"') else t)
    return cur[0]

def find(node, key):
    return [c for c in node if isinstance(c, list) and c and c[0] == key]

def pts(shape):
    out = []
    for k in ("start", "end", "center", "mid"):
        for c in find(shape, k):
            out.append((float(c[1]), float(c[2])))
    for p in find(shape, "pts"):
        for xy in find(p, "xy"):
            out.append((float(xy[1]), float(xy[2])))
    return out

def courtyard(fp):
    xs, ys = [], []
    for c in fp:
        if isinstance(c, list) and c and c[0] in ("fp_line", "fp_rect", "fp_poly", "fp_circle", "fp_arc"):
            lay = find(c, "layer")
            if lay and lay[0][1] in ("F.CrtYd", "B.CrtYd"):
                p = pts(c)
                if c[0] == "fp_circle" and len(p) == 2:
                    (cx, cy), (ex, ey) = p; r = ((ex - cx) ** 2 + (ey - cy) ** 2) ** 0.5
                    p = [(cx - r, cy - r), (cx + r, cy + r)]
                xs += [q[0] for q in p]; ys += [q[1] for q in p]
    if not xs:
        return None
    return (max(xs) - min(xs)) * (max(ys) - min(ys))

def outline_area(board):
    xs, ys = [], []
    for c in board:
        if isinstance(c, list) and c and c[0] in ("gr_line", "gr_rect", "gr_arc", "gr_poly"):
            lay = find(c, "layer")
            if lay and lay[0][1] == "Edge.Cuts":
                p = pts(c); xs += [q[0] for q in p]; ys += [q[1] for q in p]
    return (max(xs) - min(xs)) * (max(ys) - min(ys)) if xs else None

def pkg_class(name):
    n = name.split(":")[-1]
    m = re.match(r"(?:R|C|L|D|LED|Fuse)_(\d{4})_", n)
    if m: return "chip_" + m.group(1)
    for pat, cls in [(r"SC-70|SOT-363|SOT-323", "sc70"), (r"SOT-23-6|SOT-23-5", "sot23_5_6"), (r"SOT-23", "sot23"), (r"SOT-223", "sot223"),
                     (r"SOT-89", "sot89"), (r"TO-252", "dpak"), (r"TO-263", "d2pak"), (r"D_SMA\b|SMA", "sma"),
                     (r"SMB", "smb"), (r"SMC", "smc"), (r"SOD-123", "sod123"), (r"SOD-323", "sod323"),
                     (r"TSSOP-(\d+)", "tssop"), (r"SSOP", "ssop"), (r"PowerPAK|LFPAK|SO-8FL", "power_so8"), (r"MSOP", "msop"), (r"SOIC", "soic"), (r"QFN|DFN|SON", "qfn_dfn"),
                     (r"LQFP|TQFP", "qfp"), (r"MountingHole", "hole"), (r"TerminalBlock|MKDS", "screw_terminal"),
                     (r"PinHeader|PinSocket", "pin_header"), (r"JST", "jst"), (r"USB_C", "usb_c"),
                     (r"Crystal", "crystal"), (r"CP_Elec|Elec", "electrolytic"), (r"Button|SW_", "button"),
                     (r"^Inductor|^L_", "inductor"), (r"SolderJumper|Jumper", "jumper")]:
        if re.search(pat, n): return cls
    return "other"

def main(a):
    files = [x for x in a if not x.startswith("--")]
    opt = dict(x[2:].split("=", 1) for x in a if x.startswith("--") and "=" in x)
    by_name, by_cls = {}, {}
    for f in files:
        b = sexp(open(f).read()); tot = 0; n = 0
        for fp in find(b, "footprint"):
            name = fp[1]; ar = courtyard(fp)
            if ar is None or pkg_class(name) == "hole": continue
            tot += ar; n += 1
            by_name.setdefault(name, []).append(ar); by_cls.setdefault(pkg_class(name), []).append(ar)
        oa = outline_area(b)
        print("%s: %d parts, courtyards %.0f mm2, outline %.0f mm2, utilisation %.2f" % (f, n, tot, oa or 0, tot / oa if oa else 0))
    if "table" in opt:
        tab = {"_doc": "median courtyard bounding-box area (mm2) per package class and per KiCad footprint, measured by "
                       "tools/requirements/courtyards.py on the start boards of the five test designs",
               "class": {k: round(statistics.median(v), 1) for k, v in sorted(by_cls.items())},
               "footprint": {k: round(statistics.median(v), 1) for k, v in sorted(by_name.items())}}
        json.dump(tab, open(opt["table"], "w"), indent=1); print("table ->", opt["table"])

if __name__ == "__main__":
    main(sys.argv[1:])
