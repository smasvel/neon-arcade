#!/usr/bin/env python3
"""End-to-end test of webapp.py: free port, first-run admin, login, scores,
admin user creation, SQLite persistence, and legacy JSON migration.

Runs the server in-process on an OS-assigned free port against a throwaway
data directory, then exercises every endpoint with real HTTP requests.
"""
import http.cookiejar
import json
import os
import sqlite3
import sys
import tempfile
import threading
import urllib.error
import urllib.request
from pathlib import Path

# Point the data dir at a temp folder BEFORE importing webapp.
TMP = tempfile.mkdtemp(prefix="arcade_test_")
os.environ["ARCADE_DATA_DIR"] = TMP
sys.path.insert(0, str(Path(__file__).resolve().parent))
import webapp  # noqa: E402

failures = []


def check(name, cond, extra=""):
    print(f"  [{'PASS' if cond else 'FAIL'}] {name}" + (f"  ({extra})" if extra and not cond else ""))
    if not cond:
        failures.append(name)


# --- start server on a free port ------------------------------------------
server = webapp.create_server("", 0)          # port 0 => OS picks a free port
port = server.server_address[1]
base = f"http://127.0.0.1:{port}"
threading.Thread(target=server.serve_forever, daemon=True).start()
check("server bound to a free port", port > 0, f"port={port}")

jar = http.cookiejar.CookieJar()
opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(jar))


def req(method, path, data=None, raw=False):
    url = base + path
    body = json.dumps(data).encode() if data is not None else None
    r = urllib.request.Request(url, data=body, method=method)
    if body is not None:
        r.add_header("Content-Type", "application/json")
    try:
        resp = opener.open(r, timeout=5)
        payload = resp.read()
        code = resp.status
    except urllib.error.HTTPError as e:
        payload = e.read()
        code = e.code
    if raw:
        return code, payload
    try:
        return code, json.loads(payload)
    except ValueError:
        return code, payload


print(f"Testing against {base}  (data dir: {TMP})\n")

# --- first run: no users yet ----------------------------------------------
code, state = req("GET", "/api/state")
check("state reports first run", code == 200 and state["has_users"] is False)

# --- create the admin account through the app -----------------------------
code, res = req("POST", "/api/register",
                {"username": "admin_one", "password": "secret123",
                 "confirm": "secret123"})
check("first-run register succeeds", code == 200 and res.get("role") == "admin",
      f"code={code} res={res}")

# session cookie should now be set
check("session cookie issued", any(c.name == webapp.SESSION_COOKIE for c in jar))

code, state = req("GET", "/api/state")
check("state now shows a logged-in user",
      state.get("username") == "admin_one" and state["has_users"] is True)

code, me = req("GET", "/api/me")
check("me reports admin role", code == 200 and me.get("role") == "admin")

# --- second registration must be rejected ---------------------------------
code, res = req("POST", "/api/register",
                {"username": "intruder", "password": "abcd", "confirm": "abcd"})
check("second account is rejected (409)", code == 409, f"code={code}")

# --- weak / mismatched passwords rejected ---------------------------------
code, _ = req("POST", "/api/login", {"username": "admin_one", "password": "x"})
check("login rejects wrong password (401)", code == 401)

# --- scores ---------------------------------------------------------------
code, res = req("POST", "/api/scores", {"game": "snake", "score": 50})
check("score submit accepted", code == 200 and res["best"] == 50 and res["is_best"])
code, res = req("POST", "/api/scores", {"game": "snake", "score": 20})
check("lower score does not overwrite best",
      code == 200 and res["best"] == 50 and res["is_best"] is False)
code, res = req("POST", "/api/scores", {"game": "pong", "score": 300})
check("second game score stored", code == 200 and res["best"] == 300)
code, scores = req("GET", "/api/scores")
check("scores reflect both games",
      scores.get("snake") == 50 and scores.get("pong") == 300, f"scores={scores}")

# --- admin-only user list --------------------------------------------------
code, users = req("GET", "/api/admin/users")
check("admin can list users",
      code == 200 and isinstance(users, list) and users[0]["username"] == "admin_one")

# --- logout then login again ----------------------------------------------
req("POST", "/api/logout")
code, state = req("GET", "/api/state")
check("logout clears the session", state.get("username") is None)
code, res = req("POST", "/api/login",
                {"username": "ADMIN_ONE", "password": "secret123"})
check("login is case-insensitive on user ID",
      code == 200 and res.get("username") == "admin_one")

# --- admin can create new users ---------------------------------------------
code, res = req("POST", "/api/admin/users",
                {"username": "player2", "password": "abcd1234"})
check("admin creates a user",
      code == 200 and res.get("username") == "player2"
      and res.get("role") == "user", f"code={code} res={res}")
code, res = req("POST", "/api/admin/users",
                {"username": "PLAYER2", "password": "abcd1234"})
check("duplicate user ID rejected case-insensitively (409)",
      code == 409, f"code={code}")
code, _ = req("POST", "/api/admin/users", {"username": "x", "password": "abcd1234"})
check("short user ID rejected (400)", code == 400)
code, _ = req("POST", "/api/admin/users", {"username": "player3", "password": "x"})
check("short password rejected (400)", code == 400)

code, users = req("GET", "/api/admin/users")
names = [u["username"] for u in users] if isinstance(users, list) else []
check("admin list includes the new user",
      "admin_one" in names and "player2" in names, f"names={names}")

# --- the new account works, but is not admin ---------------------------------
jar2 = http.cookiejar.CookieJar()
op2 = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(jar2))


def req_as(opener_, method, path, data=None):
    body = json.dumps(data).encode() if data is not None else None
    r = urllib.request.Request(base + path, data=body, method=method)
    if body is not None:
        r.add_header("Content-Type", "application/json")
    try:
        resp = opener_.open(r, timeout=5)
        return resp.status, json.loads(resp.read())
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read() or b"{}")


code, res = req_as(op2, "POST", "/api/login",
                   {"username": "player2", "password": "abcd1234"})
check("new user can log in", code == 200 and res.get("role") == "user",
      f"code={code}")
code, _ = req_as(op2, "GET", "/api/admin/users")
check("non-admin cannot list users (403)", code == 403, f"code={code}")
code, _ = req_as(op2, "POST", "/api/admin/users",
                 {"username": "sneaky", "password": "abcd1234"})
check("non-admin cannot create users (403)", code == 403, f"code={code}")

# --- static files + path traversal guard ----------------------------------
code, body = req("GET", "/", raw=True)
check("index.html served", code == 200 and b"NEON ARCADE" in body)
code, body = req("GET", "/js/engine.js", raw=True)
check("engine.js served", code == 200 and b"Arcade" in body)
code, body = req("GET", "/style.css", raw=True)
check("style.css served", code == 200 and b"neon" in body.lower())
code, _ = req("GET", "/../webapp.py", raw=True)
check("path traversal blocked", code == 404, f"code={code}")

# --- persistence on disk (SQLite) -------------------------------------------
db_file = Path(TMP) / "arcade.db"
check("arcade.db written to disk", db_file.is_file())
conn = sqlite3.connect(db_file)
rows = conn.execute("SELECT username, role FROM users ORDER BY username").fetchall()
check("users table holds both accounts",
      [r[0] for r in rows] == ["admin_one", "player2"], f"rows={rows}")
salt, h = conn.execute(
    "SELECT salt, hash FROM users WHERE username='admin_one'").fetchone()
dump = b" ".join(str(r).encode() for r in
                 conn.execute("SELECT * FROM users").fetchall())
check("passwords stored hashed, not plaintext",
      bool(salt) and bool(h)
      and b"secret123" not in dump and b"abcd1234" not in dump)
best = conn.execute(
    "SELECT best FROM scores WHERE username='admin_one' AND game='snake'"
).fetchone()[0]
check("scores table holds the best score", best == 50, f"best={best}")
conn.close()

server.shutdown()

# --- legacy JSON -> SQLite migration ----------------------------------------
TMP2 = tempfile.mkdtemp(prefix="arcade_legacy_")
saved = (webapp.DATA_DIR, webapp.DB_FILE, webapp.LEGACY_USERS, webapp.LEGACY_SCORES)
try:
    webapp.DATA_DIR = Path(TMP2)
    webapp.DB_FILE = Path(TMP2) / "arcade.db"
    webapp.LEGACY_USERS = Path(TMP2) / "users.json"
    webapp.LEGACY_SCORES = Path(TMP2) / "scores.json"
    webapp.LEGACY_USERS.write_text(json.dumps(
        {"olduser": {"salt": "s", "hash": "h", "role": "admin"}}))
    webapp.LEGACY_SCORES.write_text(json.dumps({"olduser": {"snake": 7}}))
    webapp.init_db()
    check("legacy users.json imported into SQLite",
          (webapp.get_user("olduser") or {}).get("role") == "admin")
    check("legacy scores.json imported into SQLite",
          webapp.get_scores("olduser") == {"snake": 7})
    check("legacy JSON files renamed to .migrated (kept as backup)",
          not webapp.LEGACY_USERS.exists()
          and (Path(TMP2) / "users.json.migrated").is_file()
          and (Path(TMP2) / "scores.json.migrated").is_file())
finally:
    (webapp.DATA_DIR, webapp.DB_FILE,
     webapp.LEGACY_USERS, webapp.LEGACY_SCORES) = saved

print()
if failures:
    print(f"{len(failures)} FAILURES: {failures}")
    raise SystemExit(1)
print("All web-app tests passed.")