#!/bin/bash
# close.sh <run> [--tries=N] [--fast]     layout.sh close: the mechanical part of closing a routed board's open
#   connections (forks <run>_c<k>, route --keep --drop with growing options, keeps the best try, then one
#   'ERROR OPEN <net> <pad> at x,y: <class> -> <fix>' line per connection still open). Head of close.py for the rest.
HERE=$(cd "$(dirname "$0")" && pwd); . "$HERE/../env.sh"
[ -n "$1" ] || { sed -n '2,20p' "$HERE/close.py"; exit 2; }
exec python3 "$HERE/close.py" "$@"
