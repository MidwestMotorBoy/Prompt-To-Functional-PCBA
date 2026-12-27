#!/bin/bash
# make_fab.sh <board.kicad_pcb> <netlist.json> <outdir> [name]
# Fab package for JLCPCB from one saved board: pre-fab gate (DRC on a refilled copy, board pads against the code
# netlist), gerbers + drill (zipped), BOM and CPL built from the board's position file and the netlist's LCSC / MPN
# fields (confirmed per-LCSC rotation fixes applied, likely-wrong rotations flagged: cpl_rot.py), an offline DFM gate
# on the zip itself (gerber_dfm.py), and ORDER-NOTES.md with the board file's hash. Exit 1 if either gate fails. It makes files only: it never contacts a fab, and nobody
# but the owner places an order. Needs Docker with kicad/kicad:10.0 (the .kicad_pro / .kicad_dru beside the board are used).
set -e
PCB=$(readlink -f "$1"); NL=$(readlink -f "$2"); OUT=$(mkdir -p "$3" && cd "$3" && pwd); NAME=${4:-$(basename "$PCB" .kicad_pcb)}
HERE=$(cd "$(dirname "$0")" && pwd); W=$OUT/work; rm -rf "$W" "$OUT/gerbers"; mkdir -p "$W" "$OUT/gerbers"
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
# offline gerber DFM gate on the zip that would be uploaded (tools/fab/jlc_rules.json; --stackup via DFM_STACKUP)
python3 "$HERE/gerber_dfm.py" "$OUT/$NAME-gerbers.zip" ${DFM_STACKUP:+--stackup $DFM_STACKUP} --json "$OUT/$NAME-dfm.json" --md "$W/dfm.md" > "$W/dfm.log" 2>&1; G2=$?
[ -f "$W/dfm.md" ] && { echo; cat "$W/dfm.md"; } >> "$OUT/ORDER-NOTES.md" || { echo "gerber DFM did not run:"; tail -5 "$W/dfm.log"; G2=2; }
[ $G2 -ne 0 ] && sed -i 's/^## Pre-fab gate: pass$/## Pre-fab gate: FAIL (gerber DFM, see the end of this file)/' "$OUT/ORDER-NOTES.md"
echo "gerber DFM gate: $(head -1 "$W/dfm.md" 2>/dev/null | sed 's/.*: //') ($NAME-dfm.json)"
grep -E '^- \*\*FAIL' "$W/dfm.md" | head -8
# Sourcing gate (tools/sourcing): stock, part class, sold-out history, wrong codes and an assembly-fee estimate, offline.
# Skipped with a note when the catalogue snapshot has not been fetched (tools/sourcing/fetch_data.sh).
if [ -f "${SOURCING_DATA:-$HOME/.cache/pcb-sourcing}/parts.db" ]; then
  python3 "$HERE/../sourcing/gate.py" "$NL" --out "$OUT" --name "$NAME" --boards "${BOARDS:-5}" || echo "sourcing gate FAIL: read $OUT/sourcing.md before ordering"
else echo "sourcing gate skipped: run tools/sourcing/fetch_data.sh first"; fi
exit $(( G1 || G2 ))
