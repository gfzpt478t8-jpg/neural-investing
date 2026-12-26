#!/bin/sh
set -eu
cd "$(dirname "$0")"
export OPENBLAS_NUM_THREADS=1
python3 analysts/verify.py
python3 guidance/replay.py
python3 guidance/check.py
python3 score.py
python3 robustness.py
python3 verify.py
python3 build.py
