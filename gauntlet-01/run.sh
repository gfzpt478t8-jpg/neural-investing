#!/bin/sh
set -eu
cd "$(dirname "$0")"
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
g++ -O3 -march=native -ffast-math -fPIC -shared paths.cpp -o paths.so
python bench.py
python challenger.py
python history.py
python calibration.py
python walk/walk.py
python walk/parity.py
python verify.py
python build.py
