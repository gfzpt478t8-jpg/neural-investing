#!/bin/sh
set -eu
cd "$(dirname "$0")"
export OPENBLAS_NUM_THREADS=1
export OMP_NUM_THREADS=1
python3 ratings/verify.py
python3 management/replay.py
python3 features.py
python3 model.py
python3 portfolio.py
python3 reaction.py
python3 checks.py
python3 build.py
