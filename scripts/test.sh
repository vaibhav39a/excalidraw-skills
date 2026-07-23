#!/usr/bin/env bash
# Canonical test command (harness.md: single source of truth for the test
# invocation — sandbox and CI both call this, so they cannot drift).
# Builds the corpus if absent (tests skip e2e without it), then runs the suite.
set -euo pipefail
cd "$(dirname "$0")/.."

if [ ! -d corpus ]; then
  python3 -m excalikit.fixgen fixtures/specs corpus >/dev/null
fi
python3 -m unittest discover -s tests -v "$@"
