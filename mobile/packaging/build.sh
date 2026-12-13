#!/bin/sh
# Runs inside the build container. /src = mobile/ (read-only), /out = mobile/dist/.
# Usage: build-app apk|aab <build-number> [extra flet build args...]
set -eu
target="${1:-apk}"; number="${2:-1}"; shift 2 || true
version=$(sed -n 's/^version = "\(.*\)"/\1/p' /src/pyproject.toml | head -1 | tr -d '\r')

# Fresh copy of the sources: no Windows venv, earlier build output or local dev config.
rsync -a --delete --exclude .venv --exclude build --exclude dist --exclude storage --exclude __pycache__ \
      --exclude local_config.py --exclude packaging /src/ /work/app/
cd /work/app

signing=""
if [ "$target" = "aab" ] || [ -n "${FLET_ANDROID_SIGNING_KEY_STORE:-}" ]; then
    : "${FLET_ANDROID_SIGNING_KEY_STORE:?upload keystore path required (mounted under /keys)}"
    signing="--android-signing-key-store $FLET_ANDROID_SIGNING_KEY_STORE"
fi

flet build "$target" --build-number "$number" --build-version "$version" --yes $signing "$@"

mkdir -p /out
cp -v build/"$target"/*."$target" /out/
