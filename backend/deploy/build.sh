#!/bin/sh
# Builds images tagged <tag>:
#   vora-backend-base:<tag>   shared runtime (always; cheap when cached) + migrations
#   vora-<service>:<tag>      for each service given
# Every image is labelled with the git commit it was built from
# (org.opencontainers.image.revision = $REVISION), which deploy/changed-services.sh
# and the pipeline healthcheck use to verify the server runs the latest code.
#
# Usage: REVISION=<full commit sha> sh deploy/build.sh <tag> [service ...]
set -eu
cd "$(dirname "$0")/.."

tag=${1:?usage: build.sh <tag> [service ...]}
shift
revision=${REVISION:?set REVISION to the full git commit sha being built}
created=$(date -u +%Y-%m-%dT%H:%M:%SZ)
labels="--label org.opencontainers.image.revision=$revision --label org.opencontainers.image.created=$created"
# Optional package mirrors from the environment (see Dockerfile); unset = defaults
labels="$labels --build-arg APT_MIRROR --build-arg PIP_INDEX_URL --build-arg APT_CACHE_BUST"

# shellcheck disable=SC2086
docker build $labels --target runtime-base -t "vora-backend-base:$tag" .

for svc in "$@"; do
    [ -d "services/$svc" ] || { echo "ERROR: unknown service '$svc'" >&2; exit 1; }
    echo "=== building vora-$svc:$tag (commit ${revision%"${revision#????????}"})"
    # shellcheck disable=SC2086
    docker build $labels --target service --build-arg "SERVICE=$svc" -t "vora-$svc:$tag" .
done
