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
for i in (0, 1):
    f = bx(-26.2, -58, 0, 26.2, 45, .2).cut(bx(-5.5, -25.9, -1, 5.5, 25.9, 1)); f = f.union(bx(-20, -89, 0, 20, -64, .2).cut(bx(-10.65, -80.05, -1, 10.65, -72.95, 1)).cut(bx(-10.65, -92.7, -1, 10.65, -88.95, 1)).cut(bx(-10.65, -64.05, -1, 10.65, -60.3, 1)))
    A.add(f.translate((0, 0, -S * i - S / 2)), color=KA)
A.export(W + "/own/exploded.step")
s = open("../xfmr/three4/out/xfmr.kicad_pcb").read(); m = lambda n, z: '(model "${KICAD10_3DMODEL_DIR}/own/%s.step" (offset (xyz 0 0 %.2f)) (scale (xyz 1 1 1)) (rotate (xyz 0 0 0)))\n' % (n, z)
s = s[:s.rindex(")")] + '(footprint "parts" (layer "F.Cu") (uuid "00000000-0000-4000-8000-00000000abce") (at 60 100)\n' + m("exploded", 0) + "".join(m(n, z - 1.54) for z in Z[1:] for n in ("xfmr_board", "xfmr_copper")) + ")\n)\n"; open(W + "/ex.kicad_pcb", "w").write(s)
P
docker run --rm -u 0 -v $W:/m -v $O:/o -e KICAD10_3DMODEL_DIR=/m kicad/kicad:10.0 kicad-cli pcb render /m/ex.kicad_pcb -o /o/exploded.png -w ${PX:-1800} --height ${PY:-1500} --quality ${QUAL:-high} --background opaque --perspective --rotate "${ROT:--74,0,40}" --zoom ${ZOOM:-0.9} 2>&1 | tail -1
