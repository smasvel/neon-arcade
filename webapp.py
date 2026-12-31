#!/usr/bin/env python3
"""Neon Arcade — web server edition.

Serves the browser arcade on an available free port with:
  * first-run setup: the very first account created becomes the ADMIN
  * login sessions (HttpOnly cookie) for every visit afterwards
  * per-user high scores, stored in SQLite (webdata/arcade.db)

Standard library only — no extra dependencies.

Run:   python webapp.py                  # picks a free port, prints URL
       python webapp.py --port 8080      # fixed port
       python webapp.py --no-browser     # don't auto-open a browser tab
"""
import argparse
import hashlib
import hmac
import json
import os
import re
import secrets
import sqlite3
import threading
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parent
WEB_DIR = ROOT / "web"
# Data dir can be overridden (handy for isolated testing); defaults to webdata/.
DATA_DIR = Path(os.environ.get("ARCADE_DATA_DIR", ROOT / "webdata"))
DB_FILE = DATA_DIR / "arcade.db"
# Legacy JSON files from the pre-SQLite version; imported once on first run,
# then renamed to *.migrated so they are never re-imported.
LEGACY_USERS = DATA_DIR / "users.json"
LEGACY_SCORES = DATA_DIR / "scores.json"

PBKDF2_ROUNDS = 200_000
SESSION_COOKIE = "arcade_session"
NAME_RE = re.compile(r"^[A-Za-z0-9_-]{3,20}$")
MIN_PASSWORD = 4

CONTENT_TYPES = {
    ".html": "text/html; charset=utf-8",
    ".css": "text/css; charset=utf-8",
    ".js": "text/javascript; charset=utf-8",
    ".json": "application/json",
    ".png": "image/png",
    ".svg": "image/svg+xml",
    ".ico": "image/x-icon",
}

_lock = threading.Lock()
_sessions = {}  # token -> username


# ------------------------------------------------------------------ storage
# SQLite via the stdlib sqlite3 module — no extra dependencies.
# Every helper opens a short-lived connection; `_lock` serialises access
# because ThreadingHTTPServer runs each request on its own thread.

def _connect():
    conn = sqlite3.connect(DB_FILE, timeout=10)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    """Create the schema and import any legacy JSON data (once)."""
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    with _lock:
        conn = _connect()
        try:
            conn.executescript(
                "CREATE TABLE IF NOT EXISTS users ("
                "  username TEXT PRIMARY KEY COLLATE NOCASE,"
                "  salt     TEXT NOT NULL,"
                "  hash     TEXT NOT NULL,"
                "  role     TEXT NOT NULL DEFAULT 'user',"
                "  created  TEXT NOT NULL DEFAULT (datetime('now')));"
                "CREATE TABLE IF NOT EXISTS scores ("
                "  username TEXT NOT NULL,"
                "  game     TEXT NOT NULL,"
                "  best     INTEGER NOT NULL DEFAULT 0,"
                "  PRIMARY KEY (username, game));")
            conn.execute("PRAGMA journal_mode=WAL")
            _import_legacy(conn)
            conn.commit()
        finally:
            conn.close()


def _import_legacy(conn):
    """One-time import of users.json / scores.json into SQLite."""
    if not conn.execute("SELECT COUNT(*) AS n FROM users").fetchone()["n"] \
            and LEGACY_USERS.is_file():
        try:
            legacy = json.loads(LEGACY_USERS.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            legacy = {}
        for name, rec in legacy.items():
            conn.execute(
                "INSERT OR IGNORE INTO users(username, salt, hash, role)"
                " VALUES (?, ?, ?, ?)",
                (name, rec.get("salt", ""), rec.get("hash", ""),
                 rec.get("role", "user")))
        LEGACY_USERS.replace(LEGACY_USERS.with_name(LEGACY_USERS.name + ".migrated"))
        print(f"  imported {len(legacy)} account(s) from users.json")

    if not conn.execute("SELECT COUNT(*) AS n FROM scores").fetchone()["n"] \
            and LEGACY_SCORES.is_file():
        try:
            legacy = json.loads(LEGACY_SCORES.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            legacy = {}
        n = 0
        for name, games in legacy.items():
            for game, best in games.items():
                conn.execute(
                    "INSERT OR IGNORE INTO scores(username, game, best)"
                    " VALUES (?, ?, ?)", (name, game, int(best)))
                n += 1
        LEGACY_SCORES.replace(LEGACY_SCORES.with_name(LEGACY_SCORES.name + ".migrated"))
        print(f"  imported {n} score(s) from scores.json")


def user_count():
    with _lock:
        conn = _connect()
        try:
            return conn.execute("SELECT COUNT(*) AS n FROM users").fetchone()["n"]
        finally:
            conn.close()


def get_user(username):
    """Case-insensitive lookup; returns {username, salt, hash, role} or None."""
    with _lock:
        conn = _connect()
        try:
            row = conn.execute("SELECT * FROM users WHERE username = ?",
                               (username,)).fetchone()
            return dict(row) if row else None
        finally:
            conn.close()


def create_first_admin(username, salt, digest):
    """Insert the first account as admin. False if any user already exists."""
    with _lock:
        conn = _connect()
        try:
            if conn.execute("SELECT COUNT(*) AS n FROM users").fetchone()["n"]:
                return False
            conn.execute(
                "INSERT INTO users(username, salt, hash, role)"
                " VALUES (?, ?, ?, 'admin')", (username, salt, digest))
            conn.commit()
            return True
        finally:
            conn.close()


def add_user(username, salt, digest, role="user"):
    """Insert a user; raises sqlite3.IntegrityError if the ID is taken."""
    with _lock:
        conn = _connect()
        try:
            conn.execute(
                "INSERT INTO users(username, salt, hash, role)"
                " VALUES (?, ?, ?, ?)", (username, salt, digest, role))
            conn.commit()
        finally:
            conn.close()


def list_users():
    """[(username, role), ...] sorted by username."""
    with _lock:
        conn = _connect()
        try:
            return [(r["username"], r["role"]) for r in conn.execute(
                "SELECT username, role FROM users ORDER BY username")]
        finally:
            conn.close()


def get_scores(username):
    """{game: best} for one user."""
    with _lock:
        conn = _connect()
        try:
            return {r["game"]: r["best"] for r in conn.execute(
                "SELECT game, best FROM scores WHERE username = ?",
                (username,))}
        finally:
            conn.close()


def all_scores():
    """{username: {game: best}} for the admin panel."""
    with _lock:
        conn = _connect()
        try:
            out = {}
            for r in conn.execute("SELECT username, game, best FROM scores"):
                out.setdefault(r["username"], {})[r["game"]] = r["best"]
            return out
        finally:
            conn.close()


def submit_score(username, game, score):
    """Store `score` if it beats the current best; returns (best, is_best)."""
    with _lock:
        conn = _connect()
        try:
            row = conn.execute(
                "SELECT best FROM scores WHERE username = ? AND game = ?",
                (username, game)).fetchone()
            best = row["best"] if row else 0
            is_best = score > best
            if is_best:
                conn.execute(
                    "INSERT INTO scores(username, game, best) VALUES (?, ?, ?)"
                    " ON CONFLICT(username, game)"
                    " DO UPDATE SET best = excluded.best",
                    (username, game, score))
                conn.commit()
            return max(best, score), is_best
        finally:
            conn.close()


# ------------------------------------------------------------------ auth
def hash_password(password, salt=None):
    salt = salt or secrets.token_hex(16)
    digest = hashlib.pbkdf2_hmac(
        "sha256", password.encode("utf-8"), bytes.fromhex(salt), PBKDF2_ROUNDS)
    return salt, digest.hex()


def verify_password(password, record):
    try:
        _, digest = hash_password(password, record["salt"])
        return hmac.compare_digest(digest, record["hash"])
    except (KeyError, ValueError):
        return False


# ------------------------------------------------------------------ handler
class Handler(BaseHTTPRequestHandler):
    server_version = "NeonArcade/1.0"

    # -- low-level helpers ------------------------------------------------
    def _send(self, code, body=b"", ctype="text/html; charset=utf-8",
              headers=None):
        if isinstance(body, str):
            body = body.encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        for k, v in (headers or {}).items():
            self.send_header(k, v)
        self.end_headers()
        if self.command != "HEAD" and body:
            self.wfile.write(body)

    def _json(self, code, obj, headers=None):
        self._send(code, json.dumps(obj), "application/json", headers)

    def _error(self, code, message):
        self._json(code, {"error": message})

    def _body_json(self):
        try:
            length = int(self.headers.get("Content-Length", 0))
            if length > 10_000:
                return None
            return json.loads(self.rfile.read(length) or b"{}")
        except (ValueError, OSError):
            return None

    def _cookie_token(self):
        raw = self.headers.get("Cookie", "")
        for part in raw.split(";"):
            name, _, value = part.strip().partition("=")
            if name == SESSION_COOKIE:
                return value
        return None

    def _current_user(self):
        token = self._cookie_token()
        with _lock:
            username = _sessions.get(token)
        return username

    def _require_login(self):
        username = self._current_user()
        if not username:
            self._error(401, "not signed in")
            return None
        return username

    # -- static files ------------------------------------------------------
    def _serve_static(self, path):
        rel = "index.html" if path in ("/", "") else path.lstrip("/")
        target = (WEB_DIR / rel).resolve()
        if not target.is_relative_to(WEB_DIR.resolve()) or not target.is_file():
            self._send(404, "not found", "text/plain; charset=utf-8")
            return
        ctype = CONTENT_TYPES.get(target.suffix, "application/octet-stream")
        self._send(200, target.read_bytes(), ctype)

    # -- GET ---------------------------------------------------------------
    def do_GET(self):
        path = urlparse(self.path).path
        if path == "/api/state":
            self._json(200, {"has_users": user_count() > 0,
                             "username": self._current_user()})
        elif path == "/api/me":
            username = self._require_login()
            if username:
                rec = get_user(username) or {}
                self._json(200, {"username": username,
                                 "role": rec.get("role", "user")})
        elif path == "/api/scores":
            username = self._require_login()
            if username:
                self._json(200, get_scores(username))
        elif path == "/api/admin/users":
            username = self._require_login()
            if username:
                rec = get_user(username) or {}
                if rec.get("role") != "admin":
                    self._error(403, "admin only")
                    return
                scores = all_scores()
                self._json(200, [
                    {"username": u, "role": role, "scores": scores.get(u, {})}
                    for u, role in list_users()])
        else:
            self._serve_static(path)

    # -- POST ----------------------------------------------------------------
    def do_POST(self):
        path = urlparse(self.path).path
        body = self._body_json()
        if body is None:
            self._error(400, "invalid JSON body")
            return

        if path == "/api/register":
            self._register(body)
        elif path == "/api/login":
            self._login(body)
        elif path == "/api/logout":
            token = self._cookie_token()
            with _lock:
                _sessions.pop(token, None)
            self._json(200, {"ok": True},
                       {"Set-Cookie": f"{SESSION_COOKIE}=; Path=/; HttpOnly; "
                                      f"SameSite=Lax; Max-Age=0"})
        elif path == "/api/scores":
            self._submit_score(body)
        elif path == "/api/admin/users":
            self._admin_add_user(body)
        else:
            self._error(404, "no such endpoint")

    def _register(self, body):
        username = str(body.get("username", ""))
        password = str(body.get("password", ""))
        confirm = body.get("confirm")
        if not NAME_RE.match(username):
            self._error(400, "user ID must be 3-20 letters, digits, _ or -")
            return
        if len(password) < MIN_PASSWORD:
            self._error(400, f"password must be at least {MIN_PASSWORD} characters")
            return
        if confirm is not None and password != confirm:
            self._error(400, "passwords do not match")
            return
        if get_user(username):
            self._error(409, "user ID taken")
            return
        salt, digest = hash_password(password)
        if not create_first_admin(username, salt, digest):
            self._error(409, "an account already exists — sign in instead")
            return
        token = secrets.token_urlsafe(32)
        with _lock:
            _sessions[token] = username
        self._json(200, {"ok": True, "username": username, "role": "admin"},
                   {"Set-Cookie": f"{SESSION_COOKIE}={token}; Path=/; "
                                  f"HttpOnly; SameSite=Lax"})

    def _login(self, body):
        username = str(body.get("username", ""))
        password = str(body.get("password", ""))
        rec = get_user(username)
        if rec is None or not verify_password(password, rec):
            self._error(401, "wrong user ID or password")
            return
        token = secrets.token_urlsafe(32)
        with _lock:
            _sessions[token] = rec["username"]
        self._json(200, {"ok": True, "username": rec["username"],
                         "role": rec.get("role", "user")},
                   {"Set-Cookie": f"{SESSION_COOKIE}={token}; Path=/; "
                                  f"HttpOnly; SameSite=Lax"})

    def _submit_score(self, body):
        username = self._require_login()
        if not username:
            return
        game = str(body.get("game", ""))
        try:
            score = int(body.get("score", 0))
        except (TypeError, ValueError):
            self._error(400, "score must be a number")
            return
        if not game or score < 0 or score > 10_000_000:
            self._error(400, "bad score payload")
            return
        best, is_best = submit_score(username, game, score)
        self._json(200, {"best": best, "is_best": is_best})

    def _admin_add_user(self, body):
        """Admin-only: create another account (role defaults to 'user')."""
        username = self._require_login()
        if not username:
            return
        rec = get_user(username) or {}
        if rec.get("role") != "admin":
            self._error(403, "admin only")
            return
        new_name = str(body.get("username", ""))
        password = str(body.get("password", ""))
        role = "admin" if body.get("role") == "admin" else "user"
        if not NAME_RE.match(new_name):
            self._error(400, "user ID must be 3-20 letters, digits, _ or -")
            return
        if len(password) < MIN_PASSWORD:
            self._error(400, f"password must be at least {MIN_PASSWORD} characters")
            return
        salt, digest = hash_password(password)
        try:
            add_user(new_name, salt, digest, role)
        except sqlite3.IntegrityError:
            self._error(409, "user ID taken")
            return
        self._json(200, {"ok": True, "username": new_name, "role": role})

    def log_message(self, fmt, *args):
        # One concise line per request instead of the default noisy format.
        print(f"  {self.address_string()} {fmt % args}")


# ------------------------------------------------------------------ server
def create_server(host="", port=0):
    """Bind to `port`. If that exact port is already taken (and port != 0),
    fall back to an OS-assigned free port so the app always starts.
    port=0 always means 'pick any free port'."""
    init_db()
    try:
        server = ThreadingHTTPServer((host, port), Handler)
    except OSError:
        if port == 0:
            raise
        print(f"  !! preferred port {port} is in use — choosing a free port")
        server = ThreadingHTTPServer((host, 0), Handler)
    server.daemon_threads = True
    return server


def main():
    ap = argparse.ArgumentParser(description="Neon Arcade web server")
    ap.add_argument("--host", default="", help="bind address (default: all)")
    ap.add_argument("--port", type=int, default=0,
                    help="port (default: 0 = any free port)")
    ap.add_argument("--port-file", default="",
                    help="write the live URL to this file once bound")
    ap.add_argument("--no-browser", action="store_true",
                    help="don't open a browser tab automatically")
    args = ap.parse_args()

    server = create_server(args.host, args.port)
    actual_port = server.server_address[1]
    shown_host = ("localhost" if args.host in ("", "0.0.0.0", "::")
                  else args.host)
    url = f"http://{shown_host}:{actual_port}/"

    names = [u for u, _ in list_users()]
    print("=" * 56)
    print("  NEON ARCADE — web edition")
    print(f"  Running at: {url}")
    if names:
        print(f"  Accounts on file: {', '.join(sorted(names))}")
        print("  Sign in with your user ID & password.")
    else:
        print("  First run detected — the page will ask you to create")
        print("  the ADMIN account (user ID + password).")
    print("  Press Ctrl+C to stop.")
    print("=" * 56, flush=True)

    if args.port_file:
        try:
            pf = Path(args.port_file)
            pf.parent.mkdir(parents=True, exist_ok=True)
            pf.write_text(url + "\n", encoding="utf-8")
        except OSError as exc:
            print(f"  (could not write port file: {exc})")

    if not args.no_browser:
        try:
            webbrowser.open(url)
        except Exception:
            pass
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nBye!")
    finally:
        server.server_close()


if __name__ == "__main__":
    main()