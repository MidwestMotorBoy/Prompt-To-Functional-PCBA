#!/bin/bash
# kicad.sh <dir> <shell command>     run a command with KiCad's python / kicad-cli in <dir> (see env.sh, kicad_run)
. "$(dirname "$(readlink -f "$0")")/env.sh"; kicad_run "$@"
