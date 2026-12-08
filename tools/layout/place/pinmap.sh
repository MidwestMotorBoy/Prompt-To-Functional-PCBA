#!/bin/bash
# layout.sh pinmap ...  ->  place/place.sh pinmap (see place.sh for the arguments)
exec bash "$(dirname "$(readlink -f "$0")")/place.sh" pinmap "$@"
