#!/bin/sh
set -eu
cd "$(dirname "$0")"
export OPENBLAS_NUM_THREADS=1
python3 capital/replay.py --check
python3 capital/independent.py
if [ "${1:-}" = "--train" ]; then python3 original.py; python3 tiny.py; fi
if [ "${1:-}" = "--factors" ]; then python3 fetch_factors.py; fi
python3 simulate.py
python3 evaluate.py "$@"
python3 verify.py
if [ "${1:-}" = "--timing" ]; then python3 speed.py; fi
python3 build.py
