#!/bin/bash
# layout.sh apply-place ...  ->  place/place.sh apply (see place.sh for the arguments)
exec bash "$(dirname "$(readlink -f "$0")")/place.sh" apply "$@"
