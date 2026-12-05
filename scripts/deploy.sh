#!/usr/bin/env bash
# Első telepítés: swarm init (ha kell), secret létrehozás (ha nincs), stack deploy.
set -euo pipefail
STACK="${STACK:-projekt}"

if [ "$(docker info --format '{{.Swarm.LocalNodeState}}')" != "active" ]; then
  docker swarm init
fi

if ! docker secret inspect db_password >/dev/null 2>&1; then
  # Véletlen jelszó, sehol nem kerül fájlba vagy a repositoryba
  openssl rand -base64 24 | tr -d '\n' | docker secret create db_password -
fi

docker stack deploy -c stack.yml "$STACK"
docker stack services "$STACK"
