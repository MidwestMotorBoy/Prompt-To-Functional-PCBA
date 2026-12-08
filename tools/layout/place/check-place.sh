#!/bin/bash
# layout.sh check-place ...  ->  place/place.sh check-place (see place.sh for the arguments)
exec bash "$(dirname "$(readlink -f "$0")")/place.sh" check-place "$@"
