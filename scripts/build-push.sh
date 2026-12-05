#!/usr/bin/env bash
# Használat: ./scripts/build-push.sh FELHASZNALO [VERZIO]
# Előtte: echo $GHCR_TOKEN | docker login ghcr.io -u FELHASZNALO --password-stdin
set -euo pipefail
USER_NAME="${1:?Add meg a GitHub felhasználónevet (kisbetűvel)}"
VERSION="${2:-1.0.0}"
REG="ghcr.io/${USER_NAME}"

for svc in backend frontend; do
  docker build -t "${REG}/projekt-${svc}:${VERSION}" "./${svc}"
  docker push "${REG}/projekt-${svc}:${VERSION}"
done
echo "Kész. Ellenőrizd, hogy a stack.yml image mezői ezek: ${REG}/projekt-*:${VERSION}"
