#!/bin/bash
# layout.sh yard ...  ->  place/place.sh yard (see place.sh for the arguments)
exec bash "$(dirname "$(readlink -f "$0")")/place.sh" yard "$@"
