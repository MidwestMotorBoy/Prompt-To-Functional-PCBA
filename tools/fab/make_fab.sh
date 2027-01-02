#!/bin/bash
# make_fab.sh <board.kicad_pcb> <netlist.json> <outdir> [name]
# Fab package for JLCPCB from one saved board: pre-fab gate (DRC on a refilled copy, board pads against the code
# netlist), gerbers + drill (zipped), BOM and CPL built from the board's position file and the netlist's LCSC / MPN
# fields (confirmed per-LCSC rotation fixes applied, likely-wrong rotations flagged: cpl_rot.py), an offline DFM gate
# on the zip itself (gerber_dfm.py, rule set chosen from the board's own stack-up), the sourcing gate, and ORDER-NOTES.md:
# gate results (NOT RUN when one was skipped), the board options for the order form, the board file's hash. Exit 1 if the
# board or DFM gate fails or the DFM did not run; a sourcing FAIL is in the notes, not in the exit code. It makes files
# only: it never contacts a fab, and nobody but the owner places an order. Needs Docker with kicad/kicad:10.0 (the .kicad_pro / .kicad_dru beside the board are used).
set -e
PCB=$(readlink -f "$1"); NL=$(readlink -f "$2"); OUT=$(mkdir -p "$3" && cd "$3" && pwd); NAME=${4:-$(basename "$PCB" .kicad_pcb)}
HERE=$(cd "$(dirname "$0")" && pwd); W=$OUT/work; rm -rf "$W" "$OUT/gerbers"; mkdir -p "$W" "$OUT/gerbers"
rm -f "$OUT/$NAME-dfm.json" "$OUT/sourcing.json" "$OUT/sourcing.md" "$OUT/ORDER-NOTES.md"   # no result of an earlier run may pass for this one
for e in kicad_pcb kicad_pro kicad_dru; do [ -f "${PCB%.kicad_pcb}.$e" ] && cp "${PCB%.kicad_pcb}.$e" "$W/$NAME.$e"; done
cp "$HERE/../layout/route/edump.py" "$W/"
LAYERS=$(grep -oE '\([0-9]+ "(F|In[0-9]+|B)\.Cu"' "$PCB" | grep -oE '(F|In[0-9]+|B)\.Cu' | tr '\n' ',')
# kicad-cli on KICAD_IMAGE; the board dump (pcbnew python, which KiCad 11 does not ship) on KICAD_PY_IMAGE, default
# KICAD_IMAGE, or kicad/kicad:10.0 when KICAD_IMAGE is KiCad 11. No step here saves the board.
KI=${KICAD_IMAGE:-kicad/kicad:10.0}; KP=$KICAD_PY_IMAGE
[ -n "$KP" ] || case ${KI##*:} in 1[1-9]*|[2-9][0-9]*) KP=kicad/kicad:10.0;; *) KP=$KI;; esac
docker run --rm -u 0 -v "$W":/w -w /w $KP sh -c "python3 edump.py $NAME.kicad_pcb board.e.json 2>&1 | grep -v swig | tail -1; chmod -R a+rwX /w"
docker run --rm -u 0 -v "$W":/w -v "$OUT":/o -w /w $KI sh -c "
  kicad-cli pcb drc --refill-zones --schematic-parity=false --severity-all --format json -o drc.json $NAME.kicad_pcb >/dev/null 2>&1 || kicad-cli pcb drc --refill-zones --severity-all --format json -o drc.json $NAME.kicad_pcb >/dev/null 2>&1
  kicad-cli pcb export gerbers -o /o/gerbers/ --layers ${LAYERS}F.Mask,B.Mask,F.Paste,B.Paste,F.SilkS,B.SilkS,Edge.Cuts $NAME.kicad_pcb | tail -1
  kicad-cli pcb export drill -o /o/gerbers/ --format excellon --excellon-units mm --excellon-separate-th $NAME.kicad_pcb | tail -1
  kicad-cli pcb export pos -o pos.csv --format csv --units mm --side both $NAME.kicad_pcb | tail -1
  kicad-cli pcb render --side top --width 2000 --height 1300 -o /o/$NAME-top.png $NAME.kicad_pcb | tail -1
  chmod -R a+rwX /w /o"
# zip: inner-layer names lose KiCad's "(GND)" / "(signal V + 3V3)" layer names (spaces, brackets and + upset some
# fab uploaders), and the job file is rewritten to the new names so it still lists every file
(cd "$OUT" && rm -f "$NAME-gerbers.zip" && python3 -c "
import zipfile, os, re, json
safe = lambda f: re.sub(r'[^A-Za-z0-9._-]', '_', re.sub(r'_*\(.*\)', '', f.replace(' ', '_')))
names = {f: safe(f) for f in sorted(os.listdir('gerbers'))}
z = zipfile.ZipFile('$NAME-gerbers.zip', 'w', zipfile.ZIP_DEFLATED)
for f, n in names.items():
    data = open(os.path.join('gerbers', f), 'rb').read()
    if f.endswith('.gbrjob'):
        j = json.loads(data)
        for a in j.get('FilesAttributes', []): a['Path'] = names.get(a['Path'], safe(a['Path']))
        data = json.dumps(j, indent=2).encode()
    z.writestr(n, data)
print('$NAME-gerbers.zip:', len(z.namelist()), 'files')")
set +e
python3 "$HERE/bom_cpl.py" "$W" "$NL" "$OUT" "$NAME" "$PCB"; G1=$?
# offline gerber DFM gate on the zip that would be uploaded. The rule set comes from the board file (layer count and outer
# copper weight, order_notes.py); DFM_STACKUP forces another one and the notes say so.
read -r ST KIND < <(python3 "$HERE/order_notes.py" rules "$PCB")
python3 "$HERE/gerber_dfm.py" "$OUT/$NAME-gerbers.zip" --stackup "${DFM_STACKUP:-$ST}" --json "$OUT/$NAME-dfm.json" --md "$W/dfm.md" > "$W/dfm.log" 2>&1; G2=$?
# the report exists only when the check ran; a crash is "did not run" (2; 3 = python module missing), not a fault of the board
if [ -f "$W/dfm.md" ]; then { echo; cat "$W/dfm.md"; } >> "$OUT/ORDER-NOTES.md"; grep -E '^- \*\*FAIL' "$W/dfm.md" | head -8
else [ $G2 -eq 3 ] || G2=2; echo "gerber DFM DID NOT RUN:"; tail -3 "$W/dfm.log"; fi
# Sourcing gate (tools/sourcing): stock, part class, sold-out history, wrong codes and an assembly-fee estimate, offline.
# NOT RUN when the catalogue snapshot has not been fetched (tools/sourcing/fetch_data.sh); the notes say so at the top.
SRC=notrun
if [ -f "${SOURCING_DATA:-$HOME/.cache/pcb-sourcing}/parts.db" ]; then
  SRC=ran; python3 "$HERE/../sourcing/gate.py" "$NL" --out "$OUT" --name "$NAME" --boards "${BOARDS:-5}" || echo "sourcing gate FAIL: read $OUT/sourcing.md before ordering"
else echo "sourcing gate NOT RUN: run bash tools/sourcing/fetch_data.sh first"; fi
python3 "$HERE/order_notes.py" finish "$OUT" "$NAME" "$PCB" $G1 $G2 "${DFM_STACKUP:--}" $SRC || G2=2
# What people must know before ordering, kept beside the design so that remaking the files cannot lose it: <design>/order-hold.md goes to the top of the notes
HOLD=$OUT/../order-hold.md; [ -f "$HOLD" ] && python3 - "$OUT/ORDER-NOTES.md" "$HOLD" <<'PY'
import sys
s = open(sys.argv[1]).read(); i = s.index("\n## "); open(sys.argv[1], "w").write(s[:i] + "\n" + open(sys.argv[2]).read().rstrip() + "\n" + s[i:])
PY
exit $(( G1 || G2 ))
