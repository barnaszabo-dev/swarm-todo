import os
import socket
import time

import psycopg2
import psycopg2.extras
from flask import Flask, jsonify, request

app = Flask(__name__)

DB_HOST = os.environ.get("DB_HOST", "db")
DB_PORT = int(os.environ.get("DB_PORT", "5432"))
DB_NAME = os.environ.get("DB_NAME", "todo")
DB_USER = os.environ.get("DB_USER", "todo")
HOSTNAME = socket.gethostname()  # a konténer azonosítója: replikák megkülönböztetéséhez


def read_password():
    """Docker secret fájlból olvassa a jelszót; fejlesztéskor DB_PASSWORD env is jó."""
    path = os.environ.get("DB_PASSWORD_FILE")
    if path and os.path.exists(path):
        with open(path) as f:
            return f.read().strip()
    return os.environ.get("DB_PASSWORD", "")


def connect(retries=30, delay=2):
    """Újrapróbálkozással csatlakozik, mert a DB lassabban indulhat, mint az API."""
    last_error = None
    for _ in range(retries):
        try:
            return psycopg2.connect(
                host=DB_HOST, port=DB_PORT, dbname=DB_NAME,
                user=DB_USER, password=read_password(), connect_timeout=5,
            )
        except psycopg2.OperationalError as e:
            last_error = e
            time.sleep(delay)
    raise last_error


def init_db():
    conn = connect()
    try:
        with conn, conn.cursor() as cur:
            # Advisory lock: ha két replika egyszerre indul, ne ütközzenek a CREATE TABLE-nél
            cur.execute("SELECT pg_advisory_xact_lock(42)")
            cur.execute(
                """
                CREATE TABLE IF NOT EXISTS tasks (
                    id SERIAL PRIMARY KEY,
                    title TEXT NOT NULL,
                    done BOOLEAN NOT NULL DEFAULT FALSE,
                    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
                )
                """
            )
    finally:
        conn.close()


def query(sql, params=(), fetch="all"):
    conn = connect(retries=3, delay=1)
    try:
        with conn, conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
            cur.execute(sql, params)
            if fetch == "all":
                return cur.fetchall()
            if fetch == "one":
                return cur.fetchone()
            return None
    finally:
        conn.close()


def task_json(row):
    row = dict(row)
    row["created_at"] = row["created_at"].isoformat()
    return row


@app.get("/health")
def health():
    # Liveness: nem függ az adatbázistól, így egy DB-kiesés nem indítja újra az API-t
    return jsonify(status="ok", host=HOSTNAME)


@app.get("/api/tasks")
def list_tasks():
    rows = query("SELECT * FROM tasks ORDER BY id DESC")
    return jsonify(host=HOSTNAME, tasks=[task_json(r) for r in rows])


@app.post("/api/tasks")
def create_task():
    data = request.get_json(silent=True) or {}
    title = (data.get("title") or "").strip()
    if not title:
        return jsonify(error="A cím megadása kötelező."), 400
    if len(title) > 200:
        return jsonify(error="A cím legfeljebb 200 karakter lehet."), 400
    row = query("INSERT INTO tasks (title) VALUES (%s) RETURNING *", (title,), "one")
    return jsonify(host=HOSTNAME, task=task_json(row)), 201


@app.patch("/api/tasks/<int:task_id>")
def toggle_task(task_id):
    row = query("UPDATE tasks SET done = NOT done WHERE id = %s RETURNING *", (task_id,), "one")
    if row is None:
        return jsonify(error="A feladat nem található."), 404
    return jsonify(host=HOSTNAME, task=task_json(row))


@app.delete("/api/tasks/<int:task_id>")
def delete_task(task_id):
    query("DELETE FROM tasks WHERE id = %s", (task_id,), fetch=None)
    return "", 204


# gunicornnál is lefut importáláskor
init_db()

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000)
