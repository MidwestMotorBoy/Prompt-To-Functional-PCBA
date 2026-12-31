#!/bin/bash
# fab.sh <out dir>: gerbers and drill of the 4-layer transformer board, used three times per supply, zipped. It makes files only and contacts nobody.
set -e
L=$(cd "$(dirname "$0")" && pwd); mkdir -p "$1/gerbers"; O=$(cd "$1" && pwd); cp $L/out/xfmr.kicad_pcb $O/
docker run --rm -u 0 -v $O:/w -w /w ${KICAD_IMAGE:-kicad/kicad:10.0} sh -c "kicad-cli pcb export gerbers -o gerbers/ --layers F.Cu,In1.Cu,In2.Cu,B.Cu,F.Mask,B.Mask,F.SilkS,B.SilkS,Edge.Cuts xfmr.kicad_pcb | tail -1; kicad-cli pcb export drill -o gerbers/ --format excellon --excellon-units mm --excellon-separate-th xfmr.kicad_pcb | tail -1; chmod -R a+rwX ."
rm -f $O/xfmr-gerbers.zip; (cd $O/gerbers && python3 -m zipfile -c ../xfmr-gerbers.zip *); cp $L/ORDER-NOTES.md $L/out/film.dxf $O/
