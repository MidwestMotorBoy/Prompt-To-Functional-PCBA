#!/bin/bash
# copper.sh <work folder> <out folder>: the copper of one transformer board, its four layers pulled apart. Red = mains, orange = series inductor and its links, blue = output.
set -e; cd "$(dirname "$0")"; W=$(realpath "$1"); O=$(realpath "$2"); mkdir -p $W/own
python3 - "$W" <<'P'
import sys, json, cadquery as cq
from shapely.geometry import Polygon, box
from shapely.ops import unary_union as U
W = sys.argv[1]; G = json.load(open("../xfmr/three4/geom.json")); A = cq.Assembly(); Z = {1: 118., 2: 84., 3: 50., 4: 16.}
RED, ORA, BLU, GOLD, OFF = cq.Color(.75, .07, .05), cq.Color(.95, .42, .03), cq.Color(.04, .25, .65), cq.Color(.95, .75, .15), cq.Color(.35, .35, .37)
wire = lambda c: cq.Wire.makePolygon([cq.Vector(x, y, 0) for x, y in c[:-1]], close=True)
def solid(g, z, t=.9): return [cq.Solid.extrudeLinear(wire(list(p.exterior.coords)), [wire(list(i.coords)) for i in p.interiors], cq.Vector(0, 0, t)).moved(cq.Location(cq.Vector(0, 0, z))) for p in getattr(g, "geoms", [g]) if p.area > .05]
def put(o, c): A.add(cq.Workplane(obj=cq.Compound.makeCompound(o)), color=c)
ind = box(-20, -100, 19.75, -60).union(box(19.7, -88.2, 23.4, -65))
for l in Z:
    for net, pol in G["cu"][str(l)].items():
        g = U([Polygon(p[0], p[1:]) for p in pol]).simplify(.01)
        if net == "SEC": put(solid(g, Z[l]), BLU); continue
        a = g.intersection(ind); put(solid(a, Z[l]), ORA); put(solid(g.difference(ind), Z[l]), RED)
at = {"L1-L4 inner": (1, 4), "tab 1": (1, 2), "tab 2": (2, 3), "tab 3": (3, 4), "middle": (1, 4)}
for t, (a, b) in at.items(): put([cq.Solid.makeBox(.5, .5, Z[a] - Z[b], cq.Vector(v[1] - .25, v[2] - .25, Z[b])) for v in G["vias"] if v[5] == t], {"middle": BLU, "L1-L4 inner": RED}.get(t, ORA))
put([cq.Solid.makeBox(.64, .64, Z[1] + 9 - 2, cq.Vector(p[3] - .32, p[4] - .32, 2)) for p in G["pins"]], GOLD)
A.export(W + "/own/layers.step")
L = "".join('(gr_line (start %g %g) (end %g %g) (stroke (width 0.1) (type solid)) (layer "Edge.Cuts") (uuid "00000000-0000-4000-8000-0000000000%d%d"))\n' % (*a, *b, i, i) for i, (a, b) in enumerate(zip([(23.5, 22), (96.5, 22), (96.5, 201), (23.5, 201)], [(96.5, 22), (96.5, 201), (23.5, 201), (23.5, 22)])))
open(W + "/layers.kicad_pcb", "w").write('(kicad_pcb (version 20241229) (generator "copper") (general (thickness 1.6)) (paper "A3") (layers (0 "F.Cu" signal) (2 "B.Cu" signal) (1 "F.Mask" user) (3 "B.Mask" user) (5 "F.SilkS" user) (7 "B.SilkS" user) (25 "Edge.Cuts" user))\n' + L + '(footprint "parts" (layer "F.Cu") (uuid "00000000-0000-4000-8000-00000000abce") (at 60 100) (model "${KICAD10_3DMODEL_DIR}/own/layers.step" (offset (xyz 0 0 0)) (scale (xyz 1 1 1)) (rotate (xyz 0 0 0))))\n)\n')
P
docker run --rm -u 0 -v $W:/m -v $O:/o -e KICAD10_3DMODEL_DIR=/m kicad/kicad:10.0 kicad-cli pcb render /m/layers.kicad_pcb -o /o/copper.png -w ${PX:-2400} --height ${PY:-3000} --quality ${QUAL:-basic} --background opaque --perspective --rotate "${ROT:-"'-66,0,40'"}" --zoom ${ZOOM:-0.55} 2>&1 | tail -1
