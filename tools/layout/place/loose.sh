#!/bin/bash
# layout.sh loose ...  ->  place/place.sh loose (see place.sh for the arguments)
exec bash "$(dirname "$(readlink -f "$0")")/place.sh" loose "$@"
