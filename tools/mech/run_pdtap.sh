#!/bin/sh
# PD Tap mechanical fit check, end to end: board dump, 3D model resolve, board STEP, enclosure, fit check, seeded
# faults, pictures.  Usage: tools/mech/run_pdtap.sh [WORK_DIR]   (default /home/user/work/mech)
# Needs: docker image kicad/kicad:10.0, the build123d venv at $PY, KiCad 3D models (10.0.9 tag) under $WORK/models3d
# (fetch only what the board names: see README "3D models").
set -e
REPO=$(cd "$(dirname "$0")/../.." && pwd)
T=$REPO/tools/mech
WORK=${1:-/home/user/work/mech}
PY=${PY:-/home/user/venv-mech/bin/python}
BOARD=${BOARD:-$REPO/designs/pdtap/layout/pdtap.kicad_pcb}
RUN=$WORK/run
mkdir -p "$RUN/out" "$RUN/enc"
cp "$BOARD" "$RUN/pdtap.kicad_pcb"
KI="docker run --rm -u 0:0 -e HOME=/tmp -v $RUN:/w -v $T:/t:ro -w /w kicad/kicad:10.0"

echo "== board dump, 3D models, board STEP"
$KI python3 /t/board_dump.py pdtap.kicad_pcb pdtap_dump.json
$PY "$T/model_resolve.py" "$RUN/pdtap_dump.json" "$WORK/models3d" "$RUN/models" "$RUN/model_report.json" --subst \
  "J101=3.2:HRO TYPE-C-31-M-12 shell height ~3.2 mm (datasheet nominal, not re-checked); box = F.Fab outline" \
  "L201=2.8:Bourns SRP7028A, '28' = 2.8 mm max height per Bourns part code; box = F.Fab outline 7.3x6.6"
$KI sh -c 'kicad-cli pcb export step -D KICAD10_3DMODEL_DIR=/w/models --user-origin 0x0mm -f -o out/pdtap_board.step pdtap.kicad_pcb' \
  2>&1 | tee "$RUN/out/step_export.log"
if grep -q "Could not add 3D model" "$RUN/out/step_export.log"; then echo "ERROR: kicad-cli could not add some 3D models (see step_export.log)"; fi

echo "== enclosure"
$PY "$T/enclosure_pdtap.py" --out "$RUN/enc" --board-step "$RUN/out/pdtap_board.step"
$PY "$T/enclosure_pdtap.py" --out "$RUN/enc_lowlid" --board-step "$RUN/out/pdtap_board.step" --set LID_MARGIN=-2.0

FC="$PY $T/fitcheck.py --model-report $RUN/model_report.json"
E="--enclosure-step $RUN/enc/enclosure_pdtap.step --spec $RUN/enc/enclosure_pdtap.spec.json"
B="--board-step $RUN/out/pdtap_board.step --board-dump $RUN/pdtap_dump.json"

echo "== clean"
$FC $B $E --out "$RUN/out/fit_clean.json" --save-scene "$RUN/out/scene_clean.npz" --label clean

echo "== fault 1: J101 1.5 mm back from the left edge (board edited, STEP re-exported)"
$KI python3 /t/move_fp.py pdtap.kicad_pcb f1.kicad_pcb J101=105.7,118
$KI python3 /t/board_dump.py f1.kicad_pcb f1_dump.json
$KI sh -c 'kicad-cli pcb export step -D KICAD10_3DMODEL_DIR=/w/models --user-origin 0x0mm -f -o out/f1_board.step f1.kicad_pcb' >/dev/null
$FC --board-step "$RUN/out/f1_board.step" --board-dump "$RUN/f1_dump.json" $E --out "$RUN/out/fit_f1_usb_back.json" \
  --save-scene "$RUN/out/scene_f1.npz" --label "F1 J101 +1.5 mm (re-exported)"
echo '{"J101": [105.7, 118.0, -90.0]}' > "$RUN/f1_repose.json"
$FC $B $E --placement "$RUN/f1_repose.json" --out "$RUN/out/fit_f1_repose.json" --label "F1 J101 +1.5 mm (re-posed)"
$FC $B $E --placement "$RUN/f1_repose.json" --parts J101 --out "$RUN/out/fit_f1_repose_J101only.json" \
  --label "F1 re-posed, J101 only (placer per-move mode)"

echo "== fault 2: lid 2 mm below the tallest part (LID_MARGIN=-2)"
$FC $B --enclosure-step "$RUN/enc_lowlid/enclosure_pdtap.step" --spec "$RUN/enc_lowlid/enclosure_pdtap.spec.json" \
  --out "$RUN/out/fit_f2_low_lid.json" --label "F2 low lid"

echo "== fault 3: J401 moved onto the H3 boss (pin 1 at 104.5, 133.7)"
echo '{"J401": [104.5, 133.7, 90.0]}' > "$RUN/f3_repose.json"
$FC $B $E --placement "$RUN/f3_repose.json" --out "$RUN/out/fit_f3_boss.json" --save-scene "$RUN/out/scene_f3.npz" \
  --label "F3 J401 on boss H3"

echo "== pictures"
$PY "$T/render.py" "$RUN/out/scene_clean.npz" "$RUN/out" clean
$PY "$T/render.py" "$RUN/out/scene_f3.npz" "$RUN/out" f3
