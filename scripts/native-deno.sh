#!/usr/bin/env bash
# Install the same verified Linux runtime that the backend image pins.
set -euo pipefail
cd "$(dirname "$0")/../backend/src/fx_runtime"
venv="${SUPOCLIP_BACKEND_VENV:-}"
if [ -z "$venv" ]; then
    if [ -d "$PWD/../../.venv" ]; then
        venv="$PWD/../../.venv"
    else
        venv="$HOME/.local/share/supoclip-backend"
    fi
fi
version=2.9.8
if ! "$venv/bin/deno" --version 2>/dev/null | grep -Fqx "deno $version (stable, release, x86_64-unknown-linux-gnu)"; then
    (
        scratch=$(mktemp -d)
        trap 'rm -f "$scratch/deno" "$scratch/$archive" "$scratch/$archive.sha256sum"; rmdir "$scratch"' EXIT
        cd "$scratch"
        archive=deno-x86_64-unknown-linux-gnu.zip
        base="https://github.com/denoland/deno/releases/download/v$version"
        curl -fsSLO "$base/$archive.sha256sum"
        curl -fsSLO "$base/$archive"
        sha256sum -c "$archive.sha256sum"
        python3 -m zipfile -e "$archive" .
        install -m 755 deno "$venv/bin/deno"
    )
fi
"$venv/bin/deno" install --frozen
