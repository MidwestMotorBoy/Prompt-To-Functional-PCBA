#!/bin/bash
# exploded.sh <work folder of render.sh> <out folder>: the transformer pulled apart: core halves, film, three boards.
set -e; cd "$(dirname "$0")"; W=$(realpath "$1"); O=$(realpath "$2")
python3 - "$W" <<'P'
import sys, cadquery as cq, os
W = sys.argv[1]; bx = lambda x0, y0, z0, x1, y1, z1: cq.Workplane("XY").box(x1 - x0, y1 - y0, z1 - z0, centered=False).translate((x0, y0, z0)); A = cq.Assembly(); FE, KA = cq.Color(.13, .13, .15), cq.Color(.85, .45, .05); S = 34.
Z = [0, -S, -2 * S]                                     # undersides of the boards, top one first (its top face is z = 0 in KiCad's model frame + 1.54)
def half(cx, cy, w, d, back, leg, legs, turn, zface, up):
    z = lambda a, b: (min(zface + up * a, zface + up * b), max(zface + up * a, zface + up * b)); a, b = z(leg, leg + back); h = bx(-w / 2, -d / 2, a, w / 2, d / 2, b)
    for p, q in legs: a, b = z(0, leg); h = h.union(bx(p, -d / 2, a, q, d / 2, b))
    A.add(h.rotate((0, 0, 0), (0, 0, 1), turn).translate((cx, cy, 0)), color=FE)
for zf, up in ((20., 1), (-2 * S - 20., -1)):
    half(0, 0, 64, 50.8, 5.1, 5.1, [(-32, -26.9), (-5.1, 5.1), (26.9, 32)], 0, zf, up); half(0, -76.5, 32, 20.3, 3.18, 3.18, [(-16, -12.7), (-3.2, 3.2), (12.7, 16)], 90, zf, up)
import json; R = json.load(open("../xfmr/three4/out/film.json")); wr = lambda c: cq.Wire.makePolygon([cq.Vector(x, y, 0) for x, y in c[:-1]], close=True)
for i in (0, 1): A.add(cq.Workplane(obj=cq.Solid.extrudeLinear(wr(R[0]), [wr(c) for c in R[1:]], cq.Vector(0, 0, .2))).translate((0, 0, -S * i - S / 2)), color=KA)
G = json.load(open("../xfmr/three4/geom.json")); BLK, PIN, SOC, PCB = cq.Color(.05, .05, .06), cq.Color(.95, .75, .15), cq.Color(.16, .16, .18), cq.Color(.05, .22, .13); B0 = -2 * S - 44; many = lambda o: cq.Workplane(obj=cq.Compound.makeCompound([q.val() for q in o]))
box = lambda n, u, v: bx(min(p[3] for p in G["pins"] if p[0] == n) - 1.27, min(p[4] for p in G["pins"] if p[0] == n) - 1.27, u, max(p[3] for p in G["pins"] if p[0] == n) + 1.27, max(p[4] for p in G["pins"] if p[0] == n) + 1.27, v); N = ["P1", "P2", "S1", "S2", "S3", "S4"]
A.add(many([bx(x - .32, y - .32, B0 - 6, x + .32, y + .32, 9) for *_, x, y in G["pins"]]), color=PIN)      # pins, stretched
A.add(many([box(n, B0, B0 + 2.5) for n in N]), color=BLK); A.add(many([box(n, B0 - 26.5, B0 - 18) for n in N]), color=SOC); A.add(bx(-44, -108, B0 - 28.1, 44, 85, B0 - 26.5), color=PCB)
A.add(many([bx(x - .5, y - .5, B0 - 18, x + .5, y + .5, B0 - 17.9) for *_, x, y in G["pins"]]), color=PIN)
A.export(W + "/own/exploded.step")
s = open("../xfmr/three4/out/xfmr.kicad_pcb").read(); m = lambda n, z: '(model "${KICAD10_3DMODEL_DIR}/own/%s.step" (offset (xyz 0 0 %.2f)) (scale (xyz 1 1 1)) (rotate (xyz 0 0 0)))\n' % (n, z)
s = s[:s.rindex(")")] + '(footprint "parts" (layer "F.Cu") (uuid "00000000-0000-4000-8000-00000000abce") (at 60 100)\n' + m("exploded", 0) + "".join(m(n, z - 1.54) for z in Z[1:] for n in ("xfmr_board", "xfmr_copper")) + ")\n)\n"; open(W + "/ex.kicad_pcb", "w").write(s)
P
docker run --rm -u 0 -v $W:/m -v $O:/o -e KICAD10_3DMODEL_DIR=/m kicad/kicad:10.0 kicad-cli pcb render /m/ex.kicad_pcb -o /o/exploded.png -w ${PX:-2400} --height ${PY:-3000} --quality ${QUAL:-basic} --background opaque --perspective --rotate "${ROT:--74,0,40}" --zoom ${ZOOM:-0.5} 2>&1 | tail -1
