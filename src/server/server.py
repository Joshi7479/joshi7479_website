import base64
import hmac
import json
import os
import posixpath
import re
import shutil
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, quote, unquote, urlsplit

USER = os.environ["WEB_USER"]
PASSWORD = os.environ["WEB_PASS"]

PROTECTED = "/administration"
API = PROTECTED + "/api"
DIRECTORY = "/var/www/meineseite"
HOST = "127.0.0.1"
PORT = 8090

MANAGED_ROOT = os.path.realpath(os.path.join(DIRECTORY, ""))
os.makedirs(MANAGED_ROOT, exist_ok=True)

MAX_BODY = 10 * 1024 * 1024
ALLOWED_EXT = {".html", ".htm", ".css", ".js", ".txt",
               ".png", ".jpg", ".jpeg", ".gif", ".svg", ".webp", ".ico"}
NAME_RE = re.compile(r"^[A-Za-z0-9äöüÄÖÜß_\-][A-Za-z0-9äöüÄÖÜß_\-. ]{0,99}$")

EXPECTED = ("Basic " + base64.b64encode(f"{USER}:{PASSWORD}".encode()).decode()).encode()


class ApiError(Exception):
    def __init__(self, status, message):
        self.status = status
        self.message = message


def resolve(rel: str):
    try:
        target = os.path.realpath(os.path.join(MANAGED_ROOT, rel.lstrip("/")))
        if os.path.commonpath([MANAGED_ROOT, target]) != MANAGED_ROOT:
            return None
    except ValueError:
        return None
    return target


def rel_of(path: str) -> str:
    r = os.path.relpath(path, MANAGED_ROOT)
    return "" if r == "." else r


def check_file_name(name: str) -> str:
    name = (name or "").strip()
    if not NAME_RE.match(name) or os.path.splitext(name)[1].lower() not in ALLOWED_EXT:
        raise ApiError(400, "Wrong filename!")
    return name


def check_dir_name(name: str) -> str:
    name = (name or "").strip()
    if not NAME_RE.match(name):
        raise ApiError(400, "Wrong file!.")
    return name


class Handler(SimpleHTTPRequestHandler):
    def _route(self):
        p = posixpath.normpath(unquote(urlsplit(self.path).path))
        return "/" + "/".join(part for part in p.split("/") if part)

    def _is_protected(self):
        p = self._route()
        return p == PROTECTED or p.startswith(PROTECTED + "/")

    def _authorized(self):
        auth = self.headers.get("Authorization", "").encode()
        return hmac.compare_digest(auth, EXPECTED)

    def _check(self):
        if self._is_protected() and not self._authorized():
            self.send_response(401)
            self.send_header("WWW-Authenticate", 'Basic realm="Privat"')
            self.send_header("Content-Length", "0")
            self.end_headers()
            return False
        return True

    def do_GET(self):
        if not self._check():
            return
        if self._route() == API + "/list":
            self._api(self._api_list)
        else:
            super().do_GET()

    def do_HEAD(self):
        if self._check():
            super().do_HEAD()

    def do_POST(self):
        if not self._check():
            return
        routes = {
            API + "/mkdir": self._api_mkdir,
            API + "/save": self._api_save,
            API + "/upload": self._api_upload,
            API + "/delete": self._api_delete,
        }
        fn = routes.get(self._route())
        if fn is None:
            self.send_error(404)
            return
        if self.headers.get("X-Admin-Request") != "1":
            self._json(403, {"error": "Header X-Admin-Request fehlt."})
            return
        self._api(fn)

    def _json(self, status, obj):
        data = json.dumps(obj).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        self.wfile.write(data)

    def _api(self, fn):
        try:
            self._json(200, fn())
        except ApiError as e:
            self._json(e.status, {"error": e.message})
        except FileExistsError:
            self._json(409, {"error": "Existiert bereits."})
        except OSError as e:
            self._json(500, {"error": e.strerror or "Dateisystemfehler"})

    def _query(self):
        q = parse_qs(urlsplit(self.path).query)
        return {k: v[0] for k, v in q.items()}

    def _body(self):
        try:
            length = int(self.headers.get("Content-Length", 0))
        except ValueError:
            raise ApiError(400, "Ungültige Content-Length.")
        if length > MAX_BODY:
            raise ApiError(413, "Datei zu groß (max. 10 MB).")
        return self.rfile.read(length) if length > 0 else b""

    def _json_body(self):
        try:
            data = json.loads(self._body().decode("utf-8"))
            return data if isinstance(data, dict) else {}
        except (ValueError, UnicodeDecodeError):
            raise ApiError(400, "Ungültiges JSON.")

    @staticmethod
    def _dir(rel):
        cur = resolve(rel or "")
        if cur is None or not os.path.isdir(cur):
            raise ApiError(400, "Ungültiger Ordner.")
        return cur

    def _api_list(self):
        cur = self._dir(self._query().get("path", ""))
        entries = []
        for e in sorted(os.scandir(cur), key=lambda e: (not e.is_dir(), e.name.lower())):
            is_dir = e.is_dir()
            entries.append({
                "name": e.name,
                "type": "dir" if is_dir else "file",
                "size": None if is_dir else e.stat().st_size,
                "url": "/" + quote(os.path.relpath(os.path.join(cur, e.name), DIRECTORY)),
            })
        return {"path": rel_of(cur), "entries": entries}

    def _api_mkdir(self):
        d = self._json_body()
        cur = self._dir(d.get("path"))
        name = check_dir_name(d.get("name"))
        os.mkdir(os.path.join(cur, name))
        return {"ok": True}

    def _api_save(self):
        d = self._json_body()
        cur = self._dir(d.get("path"))
        name = check_file_name(d.get("name"))
        content = d.get("content", "")
        if not isinstance(content, str):
            raise ApiError(400, "content muss Text sein.")
        with open(os.path.join(cur, name), "w", encoding="utf-8", newline="") as f:
            f.write(content)
        return {"ok": True}

    def _api_upload(self):
        q = self._query()
        cur = self._dir(q.get("path"))
        name = check_file_name(q.get("name"))
        data = self._body()
        with open(os.path.join(cur, name), "wb") as f:
            f.write(data)
        return {"ok": True}

    def _api_delete(self):
        d = self._json_body()
        cur = self._dir(d.get("path"))
        name = d.get("name") or ""
        if not NAME_RE.match(name):
            raise ApiError(400, "Ungültiger Name.")
        target = os.path.join(cur, name)  # cur liegt bereits sicher in MANAGED_ROOT
        if os.path.islink(target) or os.path.isfile(target):
            os.unlink(target)
        elif os.path.isdir(target):
            shutil.rmtree(target)
        else:
            raise ApiError(404, "Nicht gefunden.")
        return {"ok": True}


if __name__ == "__main__":
    handler = partial(Handler, directory=DIRECTORY)
    server = ThreadingHTTPServer((HOST, PORT), handler)
    print("Server is running!")
    server.serve_forever()