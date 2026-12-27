#!/bin/bash
# fetch_data.sh [data dir]: get the offline JLC/LCSC catalogue snapshot the sourcing gate reads, then build parts.db.
# Two public git repos, no JLC API calls (keeps Logan's API use near zero):
#   Averyy/pcbparts-mcp (MIT) data/: every JLC part with stock >= 10, stock and price, monthly sold-out lists,
#     daily stock-change history (new / gone / reappear events). Scraped daily; about 380 MB checked out.
#   CDFER/jlcpcb-parts-database (MIT) scraped/: basic/preferred list with first/last-seen dates and attrition.
# Re-run to refresh (git pull). Default dir: $SOURCING_DATA or ~/.cache/pcb-sourcing.
# Pin a pcbparts commit with PCBPARTS_REV=<sha> for a repeatable run.
set -e
HERE=$(cd "$(dirname "$0")" && pwd)
D=${1:-${SOURCING_DATA:-$HOME/.cache/pcb-sourcing}}; mkdir -p "$D"; cd "$D"
get() { # url dir paths...
  local url=$1 dir=$2; shift 2
  if [ ! -d "$dir/.git" ]; then
    git clone -q --depth 1 --filter=blob:none --sparse "$url" "$dir"
    (cd "$dir" && git sparse-checkout set --no-cone "$@")
  else
    (cd "$dir" && git pull -q --depth 1 --rebase=false origin HEAD || echo "warning: pull failed in $dir, using the copy on disk")
  fi
}
get https://github.com/Averyy/pcbparts-mcp.git pcbparts '/data/manifest.json' '/data/catalog/' '/data/history/' '/data/subcategories.json'
if [ -n "$PCBPARTS_REV" ]; then (cd pcbparts && git fetch -q --depth 1 origin "$PCBPARTS_REV" && git checkout -q FETCH_HEAD); fi
get https://github.com/CDFER/jlcpcb-parts-database.git cdfer '/scraped/ComponentList.csv' '/scraped/assembly-details.csv'
python3 "$HERE/build_db.py" "$D"
