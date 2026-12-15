#!/bin/bash
# layout.sh block ...  ->  place/place.sh block (see place.sh for the arguments)
exec bash "$(dirname "$(readlink -f "$0")")/place.sh" block "$@"
