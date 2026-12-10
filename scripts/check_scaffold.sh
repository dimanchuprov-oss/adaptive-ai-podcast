#!/usr/bin/env bash
set -euo pipefail
python3 -m compileall -q backend/app backend/tests
printf 'backend syntax: ok\n'
