#!/bin/bash
# layout.sh parts ...  ->  place/place.sh parts (see place.sh for the arguments)
exec bash "$(dirname "$(readlink -f "$0")")/place.sh" parts "$@"
