#!/bin/sh
set -eu
cd "$(dirname "$0")"
python3 momentum/replay.py
python3 fresh/lock.py
python3 fresh/returns.py
python3 forward/select_pool.py
if [ "${1:-}" = "--factors" ]; then
    python3 fetch_factors.py
    python3 analyze.py
    python3 diagnostics.py
else
    echo "Offline replay uses saved regression estimates. Run sh run.sh --factors for fresh regressions."
    python3 offline.py
fi
python3 breadth.py
python3 replicate.py
python3 build.py
