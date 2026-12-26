#!/bin/sh
set -eu
cd "$(dirname "$0")"
export OPENBLAS_NUM_THREADS=1
python3 charges/replay.py
python3 holdings.py
python3 annual.py
python3 diagnostics.py
python3 deletions/replay.py
python3 verify.py
python3 build.py
