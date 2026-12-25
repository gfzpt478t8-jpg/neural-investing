#!/bin/sh
set -eu
cd "$(dirname "$0")"
export OPENBLAS_NUM_THREADS=1
python3 universe/link.py
python3 motion/replay.py
python3 providers.py
if [ "${1:-}" = "--factors" ]; then
 python3 fetch_factors.py
 python3 study.py --factors
else
 python3 study.py
fi
python3 verify.py
python3 build.py
