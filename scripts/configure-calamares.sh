#!/usr/bin/env bash
set -euo pipefail
src=${1:?Calamares sources}
build=${2:?build directory}
skip=()
for mod in "$src"/src/modules/*/; do
    name=$(basename "$mod")
    case $name in welcome|summary|finished|tensaki|shellprocess) ;; *) skip+=("$name");; esac
done
cmake -S "$src" -B "$build" -G Ninja -DCMAKE_INSTALL_PREFIX=/usr -DCMAKE_INSTALL_LIBDIR=lib \
 -DCMAKE_BUILD_TYPE=Release -DCMAKE_CXX_FLAGS_RELEASE="-O0 -DNDEBUG" \
 -DSKIP_MODULES="${skip[*]}" -DWITH_PYTHON=OFF -DINSTALL_CONFIG=OFF -DINSTALL_POLKIT=OFF \
 -DWITH_QT6=ON -DWITH_QML=ON -DBUILD_CRASH_REPORTING=OFF -DBUILD_TESTING=OFF \
 -DBUILD_SCHEMA_TESTING=OFF -DCMAKE_POLICY_VERSION_MINIMUM=3.10 "${@:3}"
