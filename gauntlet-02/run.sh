#!/bin/sh
set -eu
cd "$(dirname "$0")"
for program in price/prices.py events/outcome.py ret/returns.py prepare.py sources.py valuation.py study.py robust.py diagnostic.py audit.py build.py; do
    python3 "$program"
done
