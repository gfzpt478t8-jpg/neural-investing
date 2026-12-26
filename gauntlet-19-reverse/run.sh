#!/bin/sh
set -eu
cd "$(dirname "$0")"
python3 -m unittest -v test_dcf
python3 providers.py
python3 engine.py
python3 study.py
python3 diagnostics.py
python3 verify.py
