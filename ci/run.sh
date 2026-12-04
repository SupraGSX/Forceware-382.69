#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
mkdir -p ci-inputs ci-output
docker build --platform linux/amd64 -t forceware-xp-builder ci/
run=(docker run --rm --platform linux/amd64 --user "$(id -u):$(id -g)"
     --cap-drop ALL --security-opt no-new-privileges -v "$PWD:/src:ro")
"${run[@]}" -v "$PWD/ci-inputs:/inputs" forceware-xp-builder fetch /inputs
"${run[@]}" --network none -v "$PWD/ci-inputs:/inputs:ro" -v "$PWD/ci-output:/output" \
    forceware-xp-builder build /inputs /output
