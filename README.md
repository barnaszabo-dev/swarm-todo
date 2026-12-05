# Docker Swarm feladatlista

Többkonténeres webalkalmazás (feladatkezelő), amely Docker Swarm környezetben fut, és
ideiglenes nyilvános URL-en keresztül is elérhető. Felhőszámítás kurzus projektfeladata.

**Nyilvános URL (bemutató idejére):** `https://pace-effect-sponsor-visitor.trycloudflare.com`
**Repository:** `https://github.com/barnaszabo-dev/swarm-todo`

## Alkalmazás célja

Feladatok felvétele, kipipálása és törlése böngészőből. Az oldal alján látszik, hogy az
utolsó választ melyik backend konténer adta, így a replikák közti terheléselosztás
bemutatható.

## Architektúra

```
 Internet
    |
 Cloudflare Quick Tunnel  (cloudflared tunnel --url http://localhost:8080)
    |
 localhost:8080  (Swarm ingress, az egyetlen publikált port)
    |
+---+------------------------- overlay hálózat: appnet ------------------+
| frontend (nginx, 2 replika) --/api--> backend (Flask, 2 replika) --> db |
|                                                         (PostgreSQL, 1) |
+----------------------------------------------------------------+-------+
                                                        volume: dbdata
```

| Service    | Image                    | Replika | Szerep |
|------------|--------------------------|---------|--------|
| `frontend` | saját, `nginx:1.27-alpine` alapon | 2 | UI kiszolgálása, `/api` továbbítása a backendnek |
| `backend`  | saját, `python:3.12-slim` alapon  | 2 | REST API (Flask + gunicorn) |
| `db`       | `postgres:16.4`          | 1       | Tartós adattárolás a `dbdata` volume-on |

- A szolgáltatások név alapján érik el egymást (`backend`, `db`), a Swarm DNS-e oldja fel.
- Csak a `frontend` 8080-as portja publikált.
- Az adatbázis jelszava **Docker secret** (`db_password`), nincs a repositoryban.
- Healthcheck minden szolgáltatásnál, újraindítási szabály: `on-failure`.

### API

| Metódus | Útvonal | Leírás |
|---------|---------|--------|
| GET | `/api/tasks` | feladatok listája |
| POST | `/api/tasks` | új feladat (`{"title": "..."}`) |
| PATCH | `/api/tasks/<id>` | kész/nem kész váltás |
| DELETE | `/api/tasks/<id>` | törlés |
| GET | `/health` | állapot (healthcheckhez) |

## Előfeltételek

- Docker (Engine vagy Docker Desktop), `docker swarm init` futtatható
- GitHub-fiók (GHCR) vagy Docker Hub-fiók
- `cloudflared` a nyilvános eléréshez

## Helyi kipróbálás (nem Swarm)

```bash
docker compose up --build
# http://localhost:8080
docker compose down -v
```

## Build és push

```bash
# GHCR: token a GitHub Settings > Developer settings > Personal access tokens
# oldalon, write:packages jogosultsággal
echo $GHCR_TOKEN | docker login ghcr.io -u barnaszabo-dev --password-stdin
./scripts/build-push.sh barnaszabo-dev 1.0.0
```

Ezután a GitHubon a két csomagot (Packages) állítsd **Public** láthatóságúra, hogy a Swarm
bejelentkezés nélkül letölthesse.

> Apple Silicon (ARM) gépen buildelve, ha a Swarm node amd64: használd a
> `docker buildx build --platform linux/amd64 --push ...` parancsot.

## Telepítés (manager node-on)

```bash
./scripts/deploy.sh
# vagy kézzel:
docker swarm init
openssl rand -base64 24 | tr -d '\n' | docker secret create db_password -
docker stack deploy -c stack.yml projekt
docker stack services projekt
docker stack ps projekt
```

## Nyilvános elérés

```bash
cloudflared tunnel --url http://localhost:8080
```

A kiírt `https://....trycloudflare.com` címet írd be a README elejére és a beadásba.
A link ideiglenes; a bemutató végén állítsd le a tunnelt (Ctrl+C).

## Tesztek

A lépések a `scripts/test.sh` fájlban vannak, kézzel is futtathatók:

| Teszt | Parancs | Elvárt eredmény |
|-------|---------|-----------------|
| Funkcionális | feladat felvétele a weboldalon, oldalfrissítés | a feladat megmarad |
| Skálázás | `docker service scale projekt_backend=3` | `docker service ls`: 3/3 |
| Hibatűrés | `docker kill <backend konténer>` | `docker service ps projekt_backend`: új task indul |
| Perzisztencia | `docker service update --force projekt_db` | az adatok megvannak |
| Külső elérés | a tunnel URL megnyitása mobilnetről | az oldal működik |

Eredmények, képernyőképek: lásd a PDF-dokumentációt.

## Leállítás és takarítás

```bash
docker stack rm projekt
docker secret rm db_password
docker volume rm projekt_dbdata   # az adatok törlése, csak ha tényleg kell
docker swarm leave --force
```

## Ismert korlátozások

- Egyetlen Swarm-node esetén a hibatűrés konténerszintű, node-szintű nem.
- A `db` egyetlen példány, a manager node-hoz kötve (a volume helyi); nincs adatbázis-replikáció.
- A TryCloudflare URL ideiglenes, a gépnek és a tunnelnek futnia kell a bemutató alatt.
- A kapcsolatok HTTPS-e a Cloudflare-nél végződik, a tunneltől a gépig HTTP.
- Az API-nak nincs hitelesítése (oktatási célú tesztalkalmazás).
