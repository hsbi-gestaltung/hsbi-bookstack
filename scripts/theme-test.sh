#!/usr/bin/env bash
# Runs theme PHP tests inside the running BookStack container (no PHP on the host).
# Usage: scripts/theme-test.sh [--app] <TestFile>...
# Container name can be overridden with HSBI_CONTAINER.
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
CONTAINER="${HSBI_CONTAINER:-bookstack-bookstack-1}"
DEST=/tmp/hsbi-test

app_flag=()
files=()
for arg in "$@"; do
    if [ "$arg" = "--app" ]; then
        app_flag=(--app)
    else
        files+=("$DEST/tests/theme/$(basename "$arg")")
    fi
done

if [ "${#files[@]}" -eq 0 ]; then
    echo "Usage: $0 [--app] <TestFile>..." >&2
    exit 2
fi

docker exec "$CONTAINER" sh -c "rm -rf $DEST && mkdir -p $DEST/lib $DEST/tests/theme"
docker cp "$ROOT/themes/hsbi-fb1/lib/." "$CONTAINER:$DEST/lib"
docker cp "$ROOT/tests/theme/." "$CONTAINER:$DEST/tests/theme"

docker exec "$CONTAINER" php "$DEST/tests/theme/run.php" ${app_flag[@]+"${app_flag[@]}"} "${files[@]}"
