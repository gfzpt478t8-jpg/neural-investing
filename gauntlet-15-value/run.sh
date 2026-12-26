#!/bin/sh
set -eu
cd "$(dirname "$0")"
python3 french.py
python3 analysis.py
python3 verify.py
