#!/bin/sh
set -eu
cd "$(dirname "$0")"
python3 study.py
python3 events.py
python3 verify.py
python3 audit.py
