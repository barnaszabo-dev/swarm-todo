#!/usr/bin/env bash
# A kötelező tesztek parancsai, lépésenként. Minden lépés után Enterrel lehet továbblépni;
# készíts képernyőképet a kimenetekről a PDF-dokumentációhoz.
set -uo pipefail
STACK="${STACK:-projekt}"
URL="${URL:-http://localhost:8080}"
pause() { echo; read -r -p ">>> Enter a folytatáshoz..." _; echo; }

echo "=== 1. Funkcionális teszt (API) ==="
curl -s -X POST "$URL/api/tasks" -H 'Content-Type: application/json' -d '{"title":"Swarm teszt feladat"}'; echo
curl -s "$URL/api/tasks"; echo
pause

echo "=== 2. Skálázás: backend 2 -> 3 ==="
docker service scale "${STACK}_backend=3"
sleep 15
docker service ls
docker service ps "${STACK}_backend" --filter desired-state=running
pause

echo "=== 3. Hibatűrés: egy backend konténer leállítása ==="
CID=$(docker ps --filter "name=${STACK}_backend" -q | head -n1)
echo "Leállítandó konténer: $CID"
docker kill "$CID"
sleep 15
docker service ps "${STACK}_backend"   # látszik a leállt és az új task
docker service ls
pause

echo "=== 4. Perzisztencia: DB konténer újralétrehozása ==="
docker service update --force "${STACK}_db"
sleep 30
docker service ps "${STACK}_db"
curl -s "$URL/api/tasks"; echo          # az adat megmaradt
pause

echo "=== 5. Visszaskálázás ==="
docker service scale "${STACK}_backend=2"
