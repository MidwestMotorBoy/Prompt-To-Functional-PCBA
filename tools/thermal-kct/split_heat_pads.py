"""split_heat_pads.py <in.kicad_pcb> <out.kicad_pcb> REF=num,num ... | REF=*small   (plain python, text edit of the S-expression)
Moves the listed pads of REF into a new footprint REF_NH (a copy of REF's footprint block that keeps only those pads;
REF loses them), so that a thermal model that spreads a part's declared heat over all of the part's pads by area
(kct heat_sources, and our thermal.py) puts it only on the pads that are left: the pins the die really dumps heat
into (power, return, exposed pad). Same idea as tools/thermal-cal/make_coupon.py (U1 = tab, U1L = leads).
REF=*small keeps only the largest pad (tab / exposed pad). Copper, nets and zone fills are unchanged. (pcbnew in KiCad 10's python returned bare SWIG objects for Pads() after a
footprint copy, so this edits the text instead.)"""
import sys, re, uuid

def block_end(s, i):
    d = 0; q = False
    for j in range(i, len(s)):
        c = s[j]
        if c == '"' and s[j - 1] != "\\": q = not q
        elif not q and c == "(": d += 1
        elif not q and c == ")":
            d -= 1
            if d == 0: return j + 1
    raise ValueError("unbalanced")

def children(s, head):
    """(start, end) of each top-level '(head ' child inside block s."""
    out = []; i = 1; d = 0; q = False; j = 0
    while j < len(s):
        c = s[j]
        if c == '"' and s[j - 1] != "\\": q = not q
        elif not q and c == "(":
            if d == 1 and s.startswith("(" + head + " ", j): e = block_end(s, j); out.append((j, e)); j = e; continue
            d += 1
        elif not q and c == ")": d -= 1
        j += 1
    return out

def pad_info(fp):
    """[(start, end, number, area mm2)] of the pads of a footprint block"""
    out = []
    for a, e in children(fp, "pad"):
        t = fp[a:e]; num = re.match(r'\(pad "([^"]*)"', t).group(1); m = re.search(r'\(size ([\d.]+) ([\d.]+)\)', t)
        out.append((a, e, num, float(m.group(1)) * float(m.group(2)) if m else 0.0))
    return out

def strip_pads(fp, keep):
    """keep(index, number, area) -> bool"""
    out = []; last = 0
    for i, (a, e, num, ar) in enumerate(pad_info(fp)):
        if not keep(i, num, ar):
            out.append(fp[last:a]); last = e
    out.append(fp[last:]); return "".join(out)

def main():
    s = open(sys.argv[1], encoding="utf-8").read()
    for arg in sys.argv[3:]:
        ref, spec = arg.split("="); nums = set(spec.split(","))
        m = re.search(r'\(property "Reference" "%s"' % re.escape(ref), s)
        if not m: print("no", ref); continue
        a = s.rfind("(footprint ", 0, m.start()); e = block_end(s, a); fp = s[a:e]
        if spec == "*small":      # keep only the largest pad (the tab / exposed pad); everything else moves
            big = max(ar for *_, ar in pad_info(fp)); move = lambda i, n, ar: ar < big - 1e-9
        else: move = lambda i, n, ar: n in nums
        kept = strip_pads(fp, lambda i, n, ar: not move(i, n, ar)); nh = strip_pads(fp, move)
        nh = nh.replace('(property "Reference" "%s"' % ref, '(property "Reference" "%s_NH"' % ref, 1)
        nh = re.sub(r'\(uuid "[^"]+"\)', lambda _: '(uuid "%s")' % uuid.uuid4(), nh)
        s = s[:a] + kept + "\n\t" + nh + s[e:]
        print(ref, "pads", spec, "moved to", ref + "_NH:", len(pad_info(nh)), "pads;", len(pad_info(kept)), "left")
    open(sys.argv[2], "w", encoding="utf-8").write(s)

if __name__ == "__main__":
    main()
