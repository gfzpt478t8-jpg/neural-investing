#!/bin/sh
set -eu
cd "$(dirname "$0")"
export OPENBLAS_NUM_THREADS=1
python3 providers.py
python3 invest/replay.py
python3 invest/check.py
python3 fresh/replay.py
python3 model.py
if [ "${1:-}" = "--factors" ]; then python3 fetch_factors.py; fi
python3 test09.py "$@"
python3 challenges.py "$@"
python3 verify.py
python3 build.py
