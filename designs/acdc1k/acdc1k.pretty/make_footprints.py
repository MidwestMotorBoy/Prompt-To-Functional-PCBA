"""make_footprints.py: the magnetics. Run from this folder.
MagneticsBoard_ELP64: outline and pins of the separate transformer board (xfmr board), positions from xfmr/geom.json (y down here).
L_Wuerth_WE-TORPFC_T37: PROVISIONAL body and holes; the hole pattern is only in the drawing of the 760801403 and 760800101 data sheets, not yet read."""
import math
F = lambda s=1: f'(effects (font (size {s} {s}) (thickness 0.15)))'
U = iter(range(1, 10 ** 6)); uid = lambda: '(uuid "00000000-0000-4000-8000-%012d")' % next(U)
def fp(name, descr, items, ry):
    open(name + ".kicad_mod", "w").write(f'(footprint "{name}" (version 20241229) (generator "make_footprints.py") (layer "F.Cu") (descr "{descr}") (attr through_hole)\n'
        f'\t(property "Reference" "REF**" (at 0 {ry} 0) (layer "F.SilkS") {uid()} {F()})\n\t(property "Value" "{name}" (at 0 {-ry} 0) (layer "F.Fab") {uid()} {F()})\n' + "".join("\t" + i + "\n" for i in items) + ")\n")
pad = lambda n, x, y, s, d, shape="circle": f'(pad "{n}" thru_hole {shape} (at {x:g} {y:g}) (size {s} {s}) (drill {d}) (layers "*.Cu" "*.Mask") (remove_unused_layers no) {uid()})'
hole = lambda x, y, d: f'(pad "" np_thru_hole circle (at {x:g} {y:g}) (size {d} {d}) (drill {d}) (layers "*.Cu" "*.Mask") {uid()})'
rect = lambda x, y, layer, w: f'(fp_rect (start {-x} {-y}) (end {x} {y}) (stroke (width {w}) (type solid)) (fill no) (layer "{layer}") {uid()})'
circ = lambda r, layer, w: f'(fp_circle (center 0 0) (end {r} 0) (stroke (width {w}) (type solid)) (fill no) (layer "{layer}") {uid()})'
text = lambda s, x, y, z=1, layer="F.SilkS": f'(fp_text user "{s}" (at {x:g} {y:g} 0) (layer "{layer}") {uid()} {F(z)})'
it = []
import json, os
G = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "xfmr", "geom.json"))); first = set()
for name, num, net, x, y in G["pins"]: it.append(pad(num, x, -y, 1.9, 1.1, "circle" if name in first else "rect")); first.add(name)
for x, y in G["holes"]: it.append(hole(x, -y, 3.2))
x0, y0, x1, y1 = G["out"]
it += [f'(fp_rect (start {x0} {-y1}) (end {x1} {-y0}) (stroke (width {w}) (type solid)) (fill no) (layer "{l}") {uid()})' for w, l in ((.1, "F.Fab"), (.05, "F.CrtYd"), (.15, "F.SilkS"))] + [text("PRIMARY", 0, 95), text("SECONDARY", 0, -66)]
fp("MagneticsBoard_ELP64", "Transformer board, standing on four 2x4 pin headers; core plate drops into a cut-out of the main board", it, 103)
BODY = 30.5   # half side reserved for the choke, ESTIMATED: DigiKey lists 60 mm diameter for the largest of the family
it = [pad(1, -12, 0, 4, 2.2, "rect"), pad(2, 12, 0, 4, 2.2), hole(0, 0, 4.3), rect(BODY, BODY, "F.Fab", .1), rect(BODY + .25, BODY + .25, "F.CrtYd", .05), rect(BODY, BODY, "F.SilkS", .15)]
fp("L_Wuerth_WE-TORPFC_T37", "Wuerth WE-TORPFC size T37, 760801403 and 760800101, standing; PROVISIONAL hole pattern and body", it, -32)
