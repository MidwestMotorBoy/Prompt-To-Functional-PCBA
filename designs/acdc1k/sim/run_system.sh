#!/bin/bash
# run_system.sh OUTDIR: the closed-loop scenarios of README, four at a time
cd "$(dirname "$0")"; O=${1:-/tmp/sys}; mkdir -p $O; gcc -O2 -o $O/system system.c -lm
printf '%s\n' "full_400V" "step_400V r1=1600 r2=160" "back_400V r1=160 r2=1600" "short_400V r1=160 r2=0.05 tend=0.72" "short_200V vset=200 r1=40 r2=0.05 tend=0.72" "cc_200V vset=400 r1=40 r2=20" "cc_24V vset=400 r1=4.8 r2=2.4" "vlow_24V vset=24 r1=48 r2=5" "nolimit_mcu mcu=0 vset=400 r1=160 r2=60" "light_400V r1=100000 r2=100000" "lowline_400V vac=108" "power_300V vset=300 r1=100 r2=80" |
xargs -P4 -I{} sh -c 'set -- {}; n=$1; shift; '$O'/system '$O'/$n.csv "$@"'
# the four traces of plots.py
T=$O/plots; mkdir -p $T
printf '%s\n' "line t0=0.76" "start t0=0.3 tend=0.66 r1=160" "step r1=1600 r2=160 tstep=0.7 tback=0.72 t0=0.69 tend=0.745" "short r1=160 r2=0.05 tstep=0.7 tback=0.703 t0=0.699 tend=0.712" |
xargs -P4 -I{} sh -c 'set -- {}; n=$1; shift; '$O'/system '$T'/$n.csv "$@"'
