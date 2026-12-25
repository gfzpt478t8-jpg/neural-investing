#!/bin/sh
set -eu
cd "$(dirname "$0")"
export OPENBLAS_NUM_THREADS=1
python3 new/replay.py
python3 new/check.py
python3 quality/annual.py
python3 quality/check.py
python3 reconciliation.py
python3 broad/test.py
python3 broad/check.py
python3 additional.py
python3 score.py
python3 study.py
python3 sensitivity.py
python3 validate.py
python3 build.py
