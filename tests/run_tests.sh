#!/bin/bash
# Run the full Enterprise AI Control Plane test suite.
# Usage: bash tests/run_tests.sh

set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(dirname "$SCRIPT_DIR")"

echo "=== Enterprise AI Control Plane — Test Suite ==="
echo ""

cd "$PROJECT_ROOT"

if ! python3 -m pytest --version > /dev/null 2>&1; then
    echo "pytest not found — installing..."
    pip install pytest -q
fi

echo "▶ Structural tests (file existence + inter-agent contracts)..."
python3 -m pytest tests/test_structure.py -v

echo ""
echo "▶ Schema validation tests (fixture files + live output/ if present)..."
python3 -m pytest tests/test_schemas.py -v

echo ""
echo "=== Done ==="
