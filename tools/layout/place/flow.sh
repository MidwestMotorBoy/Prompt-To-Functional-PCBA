#!/bin/bash
# layout.sh flow ...  ->  place/place.sh flow (see place.sh for the arguments)
exec bash "$(dirname "$(readlink -f "$0")")/place.sh" flow "$@"
