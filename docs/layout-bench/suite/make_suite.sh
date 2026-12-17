#!/bin/bash
# make_suite.sh <dest dir> <round name> [git ref] [boards...]     bench checkouts for one round of the small-board test set:
# one clean-start checkout per board (make_checkout.sh --board=<pack>) at <dest>/<round>/<board>, and the subject's
# prompt at <dest>/<round>/<board>/prompt.txt (suite/prompt.txt with the folder, board and run prefix filled in).
# Boards default to the test set: pdtap hbridge sensor usbdev hvboost. The lead starts one agent per prompt, records
# start and end times and tokens in <dest>/<round>/runs.tsv, then grades with collect.py.
set -e
HERE=$(cd "$(dirname "$0")" && pwd); D=${1:?dest}; RND=${2:?round name}; REF=${3:-HEAD}; shift 2; shift || true
BOARDS=${*:-pdtap hbridge sensor usbdev hvboost}
mkdir -p "$D/$RND"
for b in $BOARDS; do
  X=$D/$RND/$b
  bash "$HERE/../make_checkout.sh" "$X" "$REF" --board=$b | tail -1
  sed -e "s|@D@|$X|g" -e "s|@B@|$b|g" -e "s|@P@|${b:0:2}${RND}_|g" "$HERE/prompt.txt" > "$X/prompt.txt"
done
[ -f "$D/$RND/runs.tsv" ] || printf 'board\tstart_utc\tend_utc\ttokens\ttool_uses\tfinal_run\n' > "$D/$RND/runs.tsv"
echo "round $RND: $BOARDS under $D/$RND (kit at $(git -C "$HERE" rev-parse --short "$REF"))"
