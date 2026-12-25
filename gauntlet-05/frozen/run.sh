#!/bin/sh
# Python 3.11+, NumPy and SciPy. Replay from the archived public extracts.
set -eu
cd "$(dirname "$0")"
sh archive/run.sh
python3 capital/check.py
python3 paths.py
python3 study.py
python3 stress.py
python3 widen.py
python3 surrogate/evaluate.py
python3 audit.py
python3 build.py
