#!/usr/bin/env bash
# Rebuild the architecture diagram (D2).
# Needs: brew install d2.
set -euo pipefail
cd "$(dirname "$0")"

d2 architecture.d2 architecture.svg
echo "built: architecture.svg"
