#!/bin/bash
# layout.sh render-place ...  ->  place/place.sh render-place (see place.sh for the arguments)
exec bash "$(dirname "$(readlink -f "$0")")/place.sh" render-place "$@"
