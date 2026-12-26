#!/bin/sh
set -eu
cd "$(dirname "$0")"
export OPENBLAS_NUM_THREADS=1
python3 study.py
python3 breakdown.py
python3 payoff.py
python3 horizon.py
python3 verify.py
