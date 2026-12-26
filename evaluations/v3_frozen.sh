#!/bin/sh
# Run committed local-only V3 experiments from a temporary source snapshot.
# Pass absolute input/output paths. The training cache is optional for the arena.
set -eu
cd "$(dirname "$0")/.."
base=$PWD
module=${1:-}
case "$module" in
    v3_arena|v3_panel|v3_verify|v3_integrity|v3_loop|v3_branch|v3_conditional|v3_contrast|v3_context|v3_teacher) ;;
    *) echo 'Expected a local V3 evaluation module name' >&2; exit 2;;
esac
shift
test -x .venv/bin/python || { echo 'Run the development setup first' >&2; exit 2; }
test -d .local/openhex/ref/firebase/functions/openhex || { echo 'Missing OpenHex reference' >&2; exit 2; }
test -d .local/ladder/engine/catanatron/catanatron || { echo 'Missing isolated ladder engine' >&2; exit 2; }
test -n "${1:-}" && test "${1#/}" != "$1" || { echo 'Supply an absolute data path' >&2; exit 2; }
if [ "$module" = v3_branch ] || [ "$module" = v3_conditional ] || [ "$module" = v3_context ] || [ "$module" = v3_teacher ]; then
    test "${2#/}" != "$2" || { echo 'Supply absolute data paths' >&2; exit 2; }
fi
if [ "$module" = v3_conditional ]; then
    test "${3#/}" != "$3" || { echo 'Supply an absolute output path' >&2; exit 2; }
fi
rev=$(git rev-parse HEAD)
mkdir -p .local/v3
snapshot=$(mktemp -d "$base/.local/v3/frozen.XXXXXXXX")
trap 'rm -rf -- "$snapshot"' EXIT
trap 'exit 130' HUP INT TERM
git archive --format=tar --output="$snapshot/source.tar" "$rev"
cd "$snapshot"
tar -xf source.tar
rm source.tar
mkdir -p .local/openhex .local/ladder
ln -s "$base/.local/openhex/ref" .local/openhex/ref
ln -s "$base/.local/ladder/engine" .local/ladder/engine
if test -d "$base/.local/ladder/v2stress"; then
    ln -s "$base/.local/ladder/v2stress" .local/ladder/v2stress
fi
export PYTHONPATH="$PWD/.local/ladder/engine/catanatron:$PWD:$base/.upstream/catanatron:$PWD/.local/openhex/ref/firebase/functions:$PWD/.local/openhex/ref/bots"
export PYTHONHASHSEED=0 OPENBLAS_NUM_THREADS=1
test "$(git rev-parse HEAD)" = "$rev" || { echo 'HEAD changed during snapshot' >&2; exit 1; }
echo "Source $rev" >&2
"$base/.venv/bin/python" -m "evaluations.$module" "$@"
