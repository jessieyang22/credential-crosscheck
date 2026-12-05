#!/bin/bash
set -e
cd "$(dirname "$0")"
python3 -m pytest -q tests
python3 src/fetch.py      # first run: ~320 MB CMS file, ~11 MB OIG file, ~50k NPI Registry records (about 12 minutes)
python3 src/pipeline.py
