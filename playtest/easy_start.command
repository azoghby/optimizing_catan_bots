#!/bin/sh
# Isolated macOS volunteer install. All downloads and builds stay in this folder.
set -eu
cd "$(dirname "$0")"
export PATH=/usr/bin:/bin:/usr/sbin:/sbin
unset PYTHONHOME PYTHONPATH NODE_OPTIONS
export PYTHONNOUSERSITE=1 PYTHONHASHSEED=0
if [ ! -f pilot_policies/__init__.py ] || [ ! -f launch.py ]; then
    echo "Open Start.command inside the extracted Mac pilot folder." >&2
    exit 1
fi
if [ ! -f .easy-ready ]; then
    case "$(uname -m)" in
        arm64)
            py_arch=aarch64
            node_arch=arm64
            py_hash=3bd0bed8be496ce15ab7cd4e6d0426a43d72c238c3e101a618f078b8204ce937
            node_hash=bed7eea5325e1108f32ce5228ddd6a5f0f08a499ee42aa7442aea583702f6057 ;;
        x86_64)
            py_arch=x86_64
            node_arch=x64
            py_hash=d09ad35535460dab4e0138ff7773c6d28694efa012898b5ae82d278e9d6f157d
            node_hash=1462cb3b3046b815cf8ea436d3da450ec1a9f11dac7e5a46b0ada5305d7e8097 ;;
        *) echo "This launcher requires an Apple silicon or Intel Mac." >&2; exit 1 ;;
    esac
    if [ -e .easy-python ] || [ -e .upstream ]; then
        echo "Incomplete installation. Extract a fresh copy in a different folder." >&2
        exit 1
    fi
    tmp=$(mktemp -d "$PWD/.easy-setup.XXXXXXXX")
    trap 'rm -rf "$tmp"' EXIT
    trap 'exit 1' HUP INT TERM
    download() {
        echo "Downloading $1"
        curl -fsSL --proto '=https' --proto-redir '=https' --retry 2 "$2" -o "$tmp/$1.tar.gz"
        actual=$(shasum -a 256 "$tmp/$1.tar.gz" | cut -d ' ' -f 1)
        if [ "$actual" != "$3" ]; then
            echo "Checksum mismatch for $1. Setup stopped." >&2
            exit 1
        fi
        mkdir "$tmp/$1"
        tar -xzf "$tmp/$1.tar.gz" --strip-components 1 -C "$tmp/$1"
    }
    echo "First launch needs internet and may take several minutes."
    download python "https://github.com/astral-sh/python-build-standalone/releases/download/20261211/cpython-3.12.16%2B20261211-$py_arch-apple-darwin-install_only_stripped.tar.gz" "$py_hash"
    download node "https://nodejs.org/dist/v24.21.0/node-v24.21.0-darwin-$node_arch.tar.gz" "$node_hash"
    download engine "https://codeload.github.com/bcollazo/catanatron/tar.gz/ecf931181b9a65bb4116a2153fb78c16f1438e00" 1fa3a655363b89b6db54b58d379945596428713ccece1501912a68bcc2979350
    for patch_name in @PATCH_NAMES@; do
        patch -s -f -F0 -p1 -d "$tmp/engine" < "patches/$patch_name"
    done
    cp ui/* "$tmp/engine/ui/src/pages/"
    "$tmp/python/bin/python3" -I -m pip --isolated --disable-pip-version-check --no-cache-dir install --only-binary=:all: \
        'flask==3.1.3' 'flask-cors==6.0.5' 'flask-sqlalchemy==3.1.1' 'sqlalchemy==2.1.10' \
        'networkx==3.7' 'click==8.5.1' 'rich==15.0.0' 'numpy==2.5.5'
    (
        export PATH="$tmp/node/bin:$PATH"
        export npm_config_cache="$tmp/npm" npm_config_userconfig=/dev/null
        cd "$tmp/engine/ui"
        npm ci --no-fund --no-audit --ignore-scripts
        npm run build
        test -s dist/index.html
    )
    mv "$tmp/engine/ui/node_modules" "$tmp/modules"
    mv "$tmp/python" .easy-python
    mv "$tmp/engine" .upstream
    touch .easy-ready
    rm -rf "$tmp"
    trap - EXIT HUP INT TERM
fi
export PYTHONPATH="$PWD/.upstream/catanatron"
exec .easy-python/bin/python3 launch.py
