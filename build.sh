#!/bin/bash

set -euo pipefail

PROJECT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
SOURCE_DIR="$PROJECT_DIR/src"
DIST_DIR="$PROJECT_DIR/dist"
WORKFLOW_FILE="$DIST_DIR/like-this-track.alfredworkflow"

case "${1:-build}" in
    clean)
        rm -f "$WORKFLOW_FILE"
        exit
        ;;
    help|--help|-h)
        echo "Usage: $0 [build|clean|help]"
        exit
        ;;
    build)
        ;;
    *)
        echo "Usage: $0 [build|clean|help]" >&2
        exit 2
        ;;
esac

PYTHON="$PROJECT_DIR/venv/bin/python"
if [ ! -x "$PYTHON" ]; then
    PYTHON=python3
fi
if ! "$PYTHON" -c 'import sys; sys.exit(sys.version_info < (3, 9))'; then
    echo "Python 3.9 or later is required." >&2
    exit 1
fi

mkdir -p "$DIST_DIR"
STAGE="$(mktemp -d "$DIST_DIR/.build.XXXXXX")"
trap 'rm -rf "$STAGE"' EXIT
WORKFLOW_DIR="$STAGE/workflow"
mkdir -p "$WORKFLOW_DIR/images"

cp "$SOURCE_DIR"/{like_this_track.py,info.plist,README.md,notificator,*.png} "$WORKFLOW_DIR/"
cp "$SOURCE_DIR/images/likeit.png" "$WORKFLOW_DIR/images/"
plutil -lint "$WORKFLOW_DIR/info.plist"

# Use the same verified pure-Python wheels on every build.
"$PYTHON" -m pip download --require-hashes --only-binary=:all: --platform any \
    --implementation py --abi none --python-version 3.9 \
    --dest "$STAGE/wheels" -r "$PROJECT_DIR/requirements.lock"

"$PYTHON" - "$WORKFLOW_DIR" "$STAGE/wheels" "$STAGE/like-this-track.alfredworkflow" <<'PY'
from pathlib import Path
import sys
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

workflow, wheels, archive = map(Path, sys.argv[1:])
for wheel in sorted(wheels.glob("*.whl")):
    with ZipFile(wheel) as package:
        if any(name.split("/")[0].endswith(".data") for name in package.namelist()):
            raise SystemExit(f"Wheel requires installation outside lib: {wheel.name}")
        package.extractall(workflow / "lib")

# Normalize entry order, timestamps and permissions for repeatable archives.
with ZipFile(archive, "w") as package:
    for path in sorted(workflow.rglob("*")):
        if path.is_file():
            entry = ZipInfo(path.relative_to(workflow).as_posix())
            entry.create_system = 3
            entry.external_attr = 0o100644 << 16
            package.writestr(entry, path.read_bytes(), compress_type=ZIP_DEFLATED)
PY
mv "$STAGE/like-this-track.alfredworkflow" "$WORKFLOW_FILE"
echo "Built $WORKFLOW_FILE"
