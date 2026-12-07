"""parts.py <base dump.json> [--p placement.json] [WHAT ...]
The schematic as a placer needs it (netlist: BOARD_NETLIST, roles: BOARD_CONSTRAINTS), with what is placed so far.
  (nothing)        every block and section with its parts; '*' marks a part still beside the board; fixed parts '='
  a block or section name, or part of one ("Port 1", "gauge", "5 V buck")
                   that section's parts: value, courtyard size, what each pad connects to
  REF [REF ...]    one part: per pad the net and the other pads on it (up to 8, nearest first when placed), the pin
                   it serves, its hot loop, its Kelvin pair
  --unplaced       only the parts still beside the board, by section
Net names are shortened ('/USB Port 1/' -> 'P1:'). Planes and power nets with more than 14 parts are named but
their pads are not listed."""
import sys, os, json, re, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import plib

def short(n):
    n = n or "nc"
    return re.sub(r"^/?USB Port (\d)/", r"P\1:", n).lstrip("/")

def main():
    a = sys.argv[1:]
    if not a: sys.exit(__doc__)
    B = plib.Board(a[0], constraints=os.environ.get("BOARD_CONSTRAINTS"), netlist=os.environ.get("BOARD_NETLIST")); a = a[1:]
    if a and a[0] in ("--p", "-p"):
        if os.path.exists(a[1]): B.set(json.load(open(a[1])))
        a = a[2:]
    only_un = "--unplaced" in a; a = [x for x in a if x != "--unplaced"]
    comps = B.net.get("comps", {}); con = B.con; U = set(B.unplaced())
    nets = B.nets()                                   # net -> pads (dicts with ref, num, x, y)
    power = {plib.norm_net(k) for k, v in con.get("nets", {}).items() if v.get("kind") == "power"}
    plane = set(B.rules.get("plane_nets", [])) | {n for n in power if len({q["ref"] for q in nets.get(n, [])}) > 14}
    serves = con.get("serves", {}); hot = {}
    for name, h in con.get("hot_loops", {}).items():
        for i, c in enumerate(h["caps"]): hot[c] = "%s capacitor %d of %d across %s" % (name, i + 1, len(h["caps"]), " / ".join(h["switch_pins"]))
    kel = {}
    for name, k in (con.get("kelvin") or {}).items():
        if k.get("resistor"): kel[k["resistor"]] = "%s: sense pair %s / %s taps this resistor's pads from the inside" % (name, short(k.get("pos")), short(k.get("neg")))
    mark = lambda r: "=" if B.fixed(r) else ("*" if r in U else "")
    size = lambda r: "%.1fx%.1f" % (B.fp[r]["court"][2] - B.fp[r]["court"][0], B.fp[r]["court"][3] - B.fp[r]["court"][1])
    key = lambda r: (re.match(r"[A-Z]+", r).group(), int(re.search(r"\d+", r).group()))
    sect = {}
    for r in B.fp:
        c = comps.get(r); sect.setdefault((c["block"], c["section"]) if c else ("mechanical", "no schematic section"), []).append(r)
    def pads_line(r):
        out = []
        for p in B.pads(r):
            if not p["net"] or p["net"].startswith("unconnected-"): continue
            if any(o.startswith(p["num"] + "=") for o in out): continue
            n = p["net"]
            if n in plane: out.append("%s=%s" % (p["num"], short(n))); continue
            oth = sorted({q["ref"] for q in nets.get(n, []) if q["ref"] != r}, key=key)
            out.append("%s=%s(%s)" % (p["num"], short(n), ",".join(oth[:5]) + ("+%d" % (len(oth) - 5) if len(oth) > 5 else "")))
        return " ".join(out)
    def one(r):
        c = comps.get(r, {}); x, y, t, s = B.P[r]
        print("%s  %s  %s  courtyard %s mm  %s%s" % (r, B.value(r), c.get("footprint", "").split(":")[-1], size(r), B.block(r),
              "  FIXED" if B.fixed(r) else ("  not placed" if r in U else "  at (%.2f, %.2f) turn %d side %s" % (x, y, t, s))))
        if r in serves: print("  serves pin %s (keep it at that pin)" % serves[r])
        if r in hot: print("  hot loop: %s" % hot[r])
        if r in kel: print("  Kelvin %s" % kel[r])
        seen = set()
        for p in B.pads(r):
            if not p["net"] or p["num"] in seen: continue
            seen.add(p["num"]); n = p["net"]
            if n.startswith("unconnected-"): continue
            oth = [q for q in nets.get(n, []) if q["ref"] != r]
            if n in plane: print("  pad %-3s %-22s plane or wide power net, %d other pads" % (p["num"], short(n), len(oth))); continue
            if n in power: oth = list({q["ref"]: q for q in oth}.values())      # one pad per part on a power net
            d = lambda q: math.hypot(q["x"] - p["x"], q["y"] - p["y"]) if (q["ref"] not in U and r not in U) else 1e9
            oth.sort(key=lambda q: (d(q), key(q["ref"])))
            print("  pad %-3s %-22s %s%s%s" % (p["num"], short(n), "power: " if n in power else "", ", ".join("%s.%s%s%s" % (q["ref"], q["num"], mark(q["ref"]),
                  "" if d(q) > 1e8 else " %.1fmm" % d(q)) for q in oth[:8]), " +%d more" % (len(oth) - 8) if len(oth) > 8 else ""))
    if a and all(x in B.fp for x in a):
        for r in a: one(r)
        return
    want = " ".join(a).lower()
    for (blk, sec), rs in sorted(sect.items(), key=lambda kv: (kv[0][0], min(comps.get(r, {}).get("order", 1e6) for r in kv[1]))):
        rs = sorted(rs, key=key)
        if only_un: rs = [r for r in rs if r in U]
        if not rs: continue
        if want and want not in (blk + " / " + sec).lower(): continue
        print("%s / %s: %d parts%s" % (blk, sec, len(rs), "" if only_un else ", %d not placed" % sum(r in U for r in rs)))
        if want:
            for r in rs: print("  %-6s%-1s %-16s %-9s %s" % (r, mark(r), B.value(r)[:16], size(r), pads_line(r)))
        else: print("   " + " ".join(r + mark(r) for r in rs))
    if not want: print("%d parts, %d fixed (=), %d not placed (*)" % (len(B.fp), sum(B.fixed(r) for r in B.fp), len(U)))

if __name__ == "__main__":
    main()
