#!/bin/bash
# layout.sh sites ...  ->  place/place.sh sites (see place.sh for the arguments)
exec bash "$(dirname "$(readlink -f "$0")")/place.sh" sites "$@"
