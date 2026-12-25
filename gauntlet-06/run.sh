#!/bin/sh
set -eu
cd "$(dirname "$0")"
python3 sec/check.py
python3 extra/replay.py
python3 extra/check.py
python3 fix/check.py
python3 calibrate.py
python3 revise.py
python3 market.py
python3 stress.py
python3 validate.py
python3 build.py
