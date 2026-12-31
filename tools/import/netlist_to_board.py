"""netlist_to_board.py <netlist.json> <mech.json> <settings board.kicad_pcb> <out.kicad_pcb> [--fplib=/usr/share/kicad/footprints[:more:folders]]
(KiCad's python: needs pcbnew and the footprint libraries. --fplib may list several folders of .pretty libraries, ":"
between them: a design's own footprints beside KiCad's.)

Makes the first board of a design from the code netlist (spikes/01-blocks-as-code kernel: comps, nets, nc), which
kicad-cli cannot do ("Update PCB from Schematic" exists only in the KiCad window):
  - board setup, stack-up and design rules are taken from <settings board> (every footprint, track, zone and drawing
    of that board is dropped);
  - outline and mounting holes from mech.json: {"outline": [x0, y0, x1, y1], "holes": {"H1": [x, y]}, "hole_fp": "Lib:Name",
    "fixed": {"J101": [x, y, turn_deg]}, "park": [x, y]};
  - one footprint per part with its reference, value, LCSC and MPN fields; every pad gets the net of the pin with the
    same number; a pad of a declared NC pin gets a one-pad net "unconnected-(REF-PadN)", as KiCad itself gives it.
    Parts named in "fixed" go to their spot; the rest are lined up at "park", at 0 degrees.
Pin/pad check (stops the build): a netlist pin with no pad of that number; a pad with a number that is neither a
netlist pin nor a declared NC pin is listed as a warning (shield tabs, mounting pads)."""
import sys, json, os, pcbnew
a = [x for x in sys.argv[1:] if not x.startswith("--")]; opt = dict((x[2:].split("=", 1) + [""])[:2] for x in sys.argv[1:] if x.startswith("--"))
nl, mech, src, dst = json.load(open(a[0])), json.load(open(a[1])), a[2], a[3]
FPLIB = opt.get("fplib", "/usr/share/kicad/footprints"); FM = pcbnew.FromMM

# 1. settings board with its content dropped (by text: removing items through pcbnew crashes KiCad 10's python)
KEEP = ("version", "generator", "generator_version", "general", "paper", "layers", "setup", "embedded_fonts")
out, block, depth = [], None, 0
for line in open(src, encoding="utf-8"):
    if block is None:
        if line.startswith("\t(") and not line.startswith("\t\t"):
            name = line.strip()[1:].split()[0].rstrip(")")
            d = line.count("(") - line.count(")")
            if d == 0:
                if name in KEEP: out.append(line)
            else: block, depth, keep = [line], d, name in KEEP
        else: out.append(line)
    else:
        block.append(line); depth += line.count("(") - line.count(")")     # quoted parentheses do not occur in the kept blocks
        if depth <= 0:
            if keep: out += block
            block = None
tmp = dst + ".empty.kicad_pcb"; open(tmp, "w", encoding="utf-8").write("".join(out))
b = pcbnew.LoadBoard(tmp); os.remove(tmp)

# 2. outline
x0, y0, x1, y1 = mech["outline"]
for p, q in (((x0, y0), (x1, y0)), ((x1, y0), (x1, y1)), ((x1, y1), (x0, y1)), ((x0, y1), (x0, y0))):
    s = pcbnew.PCB_SHAPE(b); s.SetShape(pcbnew.SHAPE_T_SEGMENT); s.SetLayer(pcbnew.Edge_Cuts); s.SetWidth(FM(0.1))
    s.SetStart(pcbnew.VECTOR2I(FM(p[0]), FM(p[1]))); s.SetEnd(pcbnew.VECTOR2I(FM(q[0]), FM(q[1]))); b.Add(s)

# 3. nets
pinnet = {(r, str(p)): n for n, nodes in nl["nets"].items() for r, p in nodes}
ncpins = {(r, str(p)) for r, p in nl.get("nc", [])}
nets = {}
for n in nl["nets"]:
    ni = pcbnew.NETINFO_ITEM(b, n); b.Add(ni); nets[n] = ni

def load(fpid):
    lib, name = fpid.split(":", 1)
    for root in FPLIB.split(":"):
        d = os.path.join(root, lib + ".pretty")
        fp = pcbnew.FootprintLoad(d, name) if os.path.isdir(d) else None
        if fp is not None: return fp
    sys.exit("no footprint %s" % fpid)

# 4. parts
errs, warns = [], []; px, py = mech.get("park", [x1 + 10, y0]); k = 0
for ref, c in sorted(nl["comps"].items(), key=lambda kv: kv[1].get("order", 0)):
    if not c["footprint"]: errs.append("%s has no footprint" % ref); continue
    fp = load(c["footprint"]); fp.SetReference(ref); fp.SetValue(c["value"])
    fp.SetFPID(pcbnew.LIB_ID(*c["footprint"].split(":", 1)))
    for key in ("LCSC", "MPN"):
        v = c.get("fields", {}).get(key)
        if v:
            fp.SetField(key, v)
            for fld in fp.GetFields():                                     # BOM fields: never on the silkscreen
                if fld.GetName() == key: fld.SetVisible(False); fld.SetLayer(pcbnew.F_Fab)
    padnums = set()
    for pad in fp.Pads():
        num = pad.GetNumber(); padnums.add(num)
        if (ref, num) in pinnet: pad.SetNet(nets[pinnet[(ref, num)]])
        elif num and (ref, num) in ncpins:
            # a declared-NC pad gets its own one-pad net, named as KiCad names it. With no net at all the copper planner
            # does not see the pad (tools/copper/roles.py keeps only pads that have a net) and can drop a via on it.
            nn = "unconnected-(%s-Pad%s)" % (ref, num)
            if nn not in nets: nets[nn] = pcbnew.NETINFO_ITEM(b, nn); b.Add(nets[nn])
            pad.SetNet(nets[nn])
        elif num and (ref, num) not in ncpins: warns.append("%s pad %s has no pin in the netlist" % (ref, num))
    for (r, p), n in pinnet.items():
        if r == ref and p not in padnums: errs.append("%s pin %s (net %s) has no pad on %s" % (ref, p, n, c["footprint"]))
    if ref in mech.get("fixed", {}):
        fx, fy, turn = mech["fixed"][ref]; fp.SetOrientationDegrees(turn); fp.SetPosition(pcbnew.VECTOR2I(FM(fx), FM(fy)))
    else:
        fp.SetPosition(pcbnew.VECTOR2I(FM(px + 12 * (k % 6)), FM(py + 12 * (k // 6)))); k += 1
    b.Add(fp)
for ref, (hx, hy) in mech.get("holes", {}).items():
    fp = load(mech["hole_fp"]); fp.SetReference(ref); fp.SetValue("hole"); fp.SetPosition(pcbnew.VECTOR2I(FM(hx), FM(hy)))
    fp.Reference().SetVisible(False)   # holes sit near corners: a visible "H1" lands past the board edge (gerber_dfm.py fails it)
    fp.SetAttributes(fp.GetAttributes() | pcbnew.FP_EXCLUDE_FROM_BOM | pcbnew.FP_EXCLUDE_FROM_POS_FILES); b.Add(fp)
for w in sorted(set(warns)): print("WARN", w)
if errs:
    for e in errs: print("FAIL", e)
    sys.exit(1)
pcbnew.SaveBoard(dst, b)
print("board: %d parts, %d holes, %d nets, outline %.1f x %.1f mm -> %s" % (len(nl["comps"]), len(mech.get("holes", {})), len(nets), x1 - x0, y1 - y0, dst))
