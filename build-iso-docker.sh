#!/bin/bash
# ./build-iso-docker.sh [system.img.tar.xz]
set -euo pipefail
cd "$(dirname "$(realpath "$0")")"
ENGINE=${ENGINE:-docker}
TAG=${INSTALLER_BUILDER:-artemevos-installer-builder}
OUT=${OUTPUT_DIR:-$PWD/output}
mkdir -p "$OUT"
OUT=$(realpath "$OUT")
bundle=()
args=()
if [ -n "${1:-}" ]; then
    image=$(realpath "$1")
    [ -f "$image" ] || { echo "Image not found: $image" >&2; exit 1; }
    bundle=(-v "$image:/bundle/$(basename "$image"):ro")
    args=("/bundle/$(basename "$image")")
fi
"$ENGINE" build -t "$TAG" .
"$ENGINE" run --rm --privileged \
    -v "$PWD:/workdir" -v "$OUT:/output" "${bundle[@]}" \
    -e OUTPUT_DIR=/output -e IMAGE_REPO="${IMAGE_REPO:-gru2007/artemevos}" \
    -e DEFAULT_CHANNEL="${DEFAULT_CHANNEL:-stable}" \
    "$TAG" /workdir/build-iso.sh "${args[@]}"
