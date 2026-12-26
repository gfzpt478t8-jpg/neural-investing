#!/bin/sh
set -eu
cd "$(dirname "$0")"
python3 panel.py
python3 study.py
python3 verify.py
