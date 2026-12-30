#!/bin/bash
# build_sheets.sh [outdir [folder for the PDF and one PNG per page]]: hand-placed sheets -> own wiring and overlap check -> KiCad's netlist of the sheets
# must equal out/netlist.json -> ERC -> PDF with the power path picture (docs/power_path.pdf) as page 1
# needs SYMBOL_DIRS (KiCad symbols folder), Docker with kicad/kicad:10.0 and python's pypdf; does not run top.py
set -e
cd "$(dirname "$0")/.."; OUT=${1:-out}; PUB=$2; S=../../spikes/01-blocks-as-code
case ":${SYMBOL_DIRS:?set SYMBOL_DIRS to the KiCad symbol folder}:" in *":$PWD/symbols:"*) ;; *) export SYMBOL_DIRS=$SYMBOL_DIRS:$PWD/symbols;; esac
export PYTHONPATH=$PWD/$S/design PYTHONDONTWRITEBYTECODE=1
rm -rf "$OUT/sheets"; mkdir -p "$OUT/sheets"
python3 sheets/build.py "$OUT/sheets"
bash $S/tools/check.sh "$OUT/sheets" acdc1k "$OUT/netlist.json"
# The sheets carry no power flags, so "power pin not driven" (every net fed through a fuse, filter or module) is a warning in the project file. Every other ERC error stops the build.
docker run --rm -u 0 -v "$(realpath "$OUT/sheets")":/w -w /w ${KICAD_IMAGE:-kicad/kicad:10.0} sh -c "kicad-cli sch erc --severity-all --format json -o erc.json acdc1k.kicad_sch | tail -1; kicad-cli sch export pdf --drawing-sheet acdc1k.kicad_wks -o kicad.pdf acdc1k.kicad_sch | tail -1; rm -f acdc1k.kicad_prl; chmod a+rw *"
python3 - "$OUT/sheets" docs/power_path.pdf <<'PY'
import collections, json, os, sys
from pypdf import PdfReader, PdfWriter
d = sys.argv[1]; v = [x for s in json.load(open(d + "/erc.json")).get("sheets", []) for x in s.get("violations", [])]
err = [x for x in v if x["severity"] == "error"]
for x in err: print("ERC error %s: %s" % (x["type"], "; ".join(i["description"] for i in x["items"])))
print("ERC: %d errors, %d warnings:" % (len(err), len(v) - len(err)), dict(collections.Counter(x["type"] for x in v if x["severity"] != "error")))
w = PdfWriter()
for f in (sys.argv[2], d + "/kicad.pdf"):
    for p in PdfReader(f).pages: w.add_page(p)
w.write(d + "/acdc1k.pdf"); os.remove(d + "/kicad.pdf"); print("wrote %s/acdc1k.pdf, %d pages" % (d, len(w.pages)))
sys.exit(1 if err else 0)
PY
if [ -n "$PUB" ]; then mkdir -p "$PUB"; rm -f "$PUB"/page-*.png; cp "$OUT/sheets/acdc1k.pdf" "$PUB/schematic.pdf"; pdftoppm -r 130 -png "$PUB/schematic.pdf" "$PUB/page"; ls "$PUB"; fi
