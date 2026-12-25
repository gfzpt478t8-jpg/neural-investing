#!/bin/sh
# Offline from the source extracts. Python 3.11+ and NumPy.
set -eu
cd "$(dirname "$0")"
for program in universe.py ret/returns.py events/rebuild.py special/replay.py index/market/returns.py index/events/rebuild.py index/bridge.py; do
    python3 "$program"
done
python3 study.py both
python3 challenges.py
python3 audit.py
python3 build.py
