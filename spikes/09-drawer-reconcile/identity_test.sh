#!/bin/bash
# identity_test.sh <scratch> <reference drawer dir>: without DRAW_KEEP the drawer must write the same bytes as the
# reference drawer (e.g. main's draw.py) for all designs and the 3V3 rail. PYTHONHASHSEED is fixed because main's
# draw.py names power symbols with Python's salted hash().
set -e
SCR=$1; REF=$(realpath "$2"); HERE=$(dirname "$(realpath "$0")"); R=$(realpath "$HERE/../.."); D=$R/spikes/01-blocks-as-code/design
export PYTHONHASHSEED=0; unset DRAW_KEEP
mkdir -p $SCR; fail=0
run() {   # name build-dir project symbol-dirs
  local n=$1 b=$2 p=$3
  rm -rf $SCR/$n; mkdir -p $SCR/$n
  (cd $D && SYMBOL_DIRS=$4 python3 draw.py $b $SCR/$n/new $p >/dev/null)
  (cd $REF && SYMBOL_DIRS=$4 python3 draw.py $b $SCR/$n/ref $p >/dev/null)
  if diff -r -q $SCR/$n/ref $SCR/$n/new >/dev/null; then echo "$n: identical ($(ls $SCR/$n/new | wc -l) files, $(cat $SCR/$n/new/* | wc -c) bytes)"
  else echo "$n: DIFFERENT"; diff -r -q $SCR/$n/ref $SCR/$n/new; fail=1; fi
}
for d in hbridge hvboost pdtap sensor usbdev; do
  SD=$SYMBOL_DIRS; [ -d $R/designs/$d/symbols ] && SD=$SD:$R/designs/$d/symbols
  (cd $R/designs/$d && SYMBOL_DIRS=$SD PYTHONPATH=$D python3 top.py $SCR/$d.build >/dev/null)
  run $d $SCR/$d.build $d $SD
done
python3 $HERE/variants/rail_top.py $SCR/rail.build base >/dev/null
run rail $SCR/rail.build rail $SYMBOL_DIRS
exit $fail
