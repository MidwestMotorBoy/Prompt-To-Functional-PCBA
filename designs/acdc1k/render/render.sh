#!/bin/bash
# render.sh <work folder> <out folder>: pictures of the finished board. Needs docker (kicad/kicad:10.0), python cadquery, network to gitlab.com for KiCad's own models.
set -e; cd "$(dirname "$0")"; W=$(realpath -m "$1"); O=$(realpath -m "$2"); mkdir -p "$W/own" "$O"; K="docker run --rm -u 0 -v $W:/m -v $PWD/..:/d:ro -v $O:/o -e KICAD10_3DMODEL_DIR=/m kicad/kicad:10.0 kicad-cli"
grep -o 'KICAD10_3DMODEL_DIR}/[^"]*' ../layout/board/acdc1k.kicad_pcb | cut -d/ -f2- | sort -u | xargs -P 6 -I{} bash -c '[ -s "$0/{}" ] || { mkdir -p "$(dirname "$0/{}")"; curl -sfL -m 60 -o "$0/{}" "https://gitlab.com/kicad/libraries/kicad-packages3D/-/raw/10.0.0/{}" || echo "own body instead of {}"; }' "$W"
[ -s "$W/own/hs_rect.step" ] || python3 make_models.py "$W/own"
[ -s "$W/own/xfmr_board.step" ] || $K pcb export step /d/xfmr/three4/out/xfmr.kicad_pcb -o /m/own/xfmr_board.step --user-origin 60x100mm --include-soldermask --include-silkscreen --include-pads -f > /dev/null
sed -i -E "s/COLOUR_RGB\('',0\.(313|679)[^)]*\)/COLOUR_RGB('',0.02,0.085,0.05)/" "$W/own/xfmr_board.step"   # same dark green as the main board
# the windings: a model of their own, so that the copper under the mask gets the main board's tone and the bare pads stay gold
[ -s "$W/own/xfmr_copper.step" ] || $K pcb export step /d/xfmr/three4/out/xfmr.kicad_pcb -o /m/own/xfmr_copper.step --user-origin 60x100mm --no-board-body --include-zones -f > /dev/null
sed -i -E "s/COLOUR_RGB\('',0\.854[^)]*\)/COLOUR_RGB('',${CU:-0.50,0.34,0.13})/" "$W/own/xfmr_copper.step"
python3 render_board.py ../layout/board/acdc1k.kicad_pcb "$W/render.kicad_pcb"
shot() { n=$1; shift; $K pcb render ${PCB:-/m/render.kicad_pcb} -o /o/$n.png -w ${PX:-2400} --height ${PY:-1600} --quality ${QUAL:-high} --background opaque "$@" 2>&1 | grep -i -E "error|fail" || true; }
P="--perspective --floor"
# KiCad wants the angles inside quotes, or it reads the minus sign as an option
shot top --side top --zoom 1.12 &
shot corner-live $P --rotate "'-50,0,35'" --zoom 1.0 &
shot corner-output $P --rotate "'-50,0,-35'" --zoom 1.0 &
shot front $P --rotate "'-58,0,0'" --zoom 1.12 &
wait
# the transformer board by itself: with its cores, and bare
python3 - ../xfmr/three4/out/xfmr.kicad_pcb "$W" <<'E2'
import sys
s = open(sys.argv[1]).read(); open(sys.argv[2] + "/xf_bare.kicad_pcb", "w").write(s)
m = lambda n, z: '(model "${KICAD10_3DMODEL_DIR}/own/%s.step" (offset (xyz 0 0 %.2f)) (scale (xyz 1 1 1)) (rotate (xyz 0 0 0)))\n' % (n, z)   # this board is the top one of three
s = s[:s.rindex(")")] + '(footprint "parts" (layer "F.Cu") (uuid "00000000-0000-4000-8000-00000000abce") (at 60 100)\n' + m("transformer_parts", -16.62) + "".join(m(n, -1.54 - 2.04 * i) for i in (1, 2) for n in ("xfmr_board", "xfmr_copper")) + ")\n)\n"
open(sys.argv[2] + "/xf.kicad_pcb", "w").write(s)
E2
PCB=/m/xf.kicad_pcb shot transformer --perspective --rotate "'-45,0,60'" --zoom 1.15 &
PCB=/m/xf_bare.kicad_pcb shot transformer-bare --perspective --rotate "'-45,0,60'" --zoom 1.15 &
wait
