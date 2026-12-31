#!/bin/bash
# sheets.sh <design dir> [folder for schematic.pdf and one PNG per page]: the only way to make a schematic that a person will see.
# hand-placed pages (designs/<b>/sheets/) -> wires against the netlist, overlaps -> readability numbers -> KiCad's own netlist must equal
# out/netlist.json -> ERC -> out/sheets/<b>.pdf and pages/. Any fault stops it. Needs SYMBOL_DIRS and Docker with kicad/kicad:10.0.
# SHEETS_SHOW=1: make the pictures even though something failed, to look at while drawing (still exits 1).
set -e
T=$(cd "$(dirname "$0")" && pwd); D=$(realpath "$1"); PUB=$2; B=$(basename "$D"); S=$D/out/sheets; export PYTHONDONTWRITEBYTECODE=1; [ -n "$SYMBOL_DIRS" ] || { [ -d /tmp/kisym ] && SYMBOL_DIRS=/tmp/kisym; }; export SYMBOL_DIRS=${SYMBOL_DIRS:?set SYMBOL_DIRS to the KiCad symbol folder}
[ -f "$D/sheets/pages.py" ] || { echo "STOP: $D/sheets/pages.py is missing. Place the pages by hand: skills/schematic-drawing/SKILL.md"; exit 1; }
rm -rf "$S.new"; mkdir -p "$S.new"; FAIL=0; step() { "$@" || { FAIL=1; [ -n "$SHEETS_SHOW" ] || { rm -rf "$S.new"; echo "STOP: no drawing written, see above"; exit 1; }; }; }
step python3 "$T/draw.py" "$D" "$S.new"
[ -f "$S.new/$B.kicad_sch" ] || { rm -rf "$S.new"; echo "STOP: a page could not be drawn, see above"; exit 1; }
step python3 "$T/readable.py" "$S.new" "$D/out/constraints.json"
step bash "$T/../../spikes/01-blocks-as-code/tools/check.sh" "$S.new" "$B" "$D/out/netlist.json"
docker run --rm -u 0 -v "$S.new":/w -w /w ${KICAD_IMAGE:-kicad/kicad:10.0} sh -c "kicad-cli sch erc --severity-all --format json -o erc.json $B.kicad_sch | tail -1; kicad-cli sch export pdf --drawing-sheet page.kicad_wks -o $B.pdf $B.kicad_sch | tail -1; rm -f $B.kicad_prl; chmod -R a+rwX ."
step python3 - "$S.new/erc.json" <<'PY'
import collections, json, sys
v = [x for s in json.load(open(sys.argv[1])).get("sheets", []) for x in s.get("violations", [])]; err = [x for x in v if x["severity"] == "error"]
for x in err: print("ERC error %s: %s" % (x["type"], "; ".join(i["description"] for i in x["items"])))
print("ERC: %d errors, %d warnings:" % (len(err), len(v) - len(err)), dict(collections.Counter(x["type"] for x in v if x["severity"] != "error"))); sys.exit(1 if err else 0)
PY
mkdir -p "$S.new/pages"; pdftoppm -r 130 -png "$S.new/$B.pdf" "$S.new/pages/page"
rm -rf "$S"; mv "$S.new" "$S"
if [ -n "$PUB" ] && [ $FAIL = 0 ]; then mkdir -p "$PUB"; rm -f "$PUB"/page-*.png; cp "$S/$B.pdf" "$PUB/schematic.pdf"; cp "$S"/pages/*.png "$PUB/"; fi
echo "pages to look at, every one: $(ls "$S"/pages/*.png | tr '\n' ' ')"; [ $FAIL = 0 ] || echo "NOT READY: something above failed"; exit $FAIL
