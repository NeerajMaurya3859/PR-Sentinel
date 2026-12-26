#!/bin/sh
# Runs every test inside the worker container. See HOW_TO_TEST.md.
set -e
root=$(cd "$(dirname "$0")/.." && pwd)
pip install -q pytest==9.2.0
echo "== ai tests"
(cd "$root/ai" && python -m pytest -q -p no:cacheprovider -p no:warnings tests)
echo "== backend tests (uses a separate _test database; its tables are wiped)"
(cd "$root/backend" && TEST_DATABASE_URL="${DATABASE_URL}_test" python -m pytest -q -p no:cacheprovider -p no:warnings -rs)
