"""HTTPS requests over a connection that stays open.

Setting up a secure connection takes a good part of a second, and a conversation makes
two requests per turn (hearing you, answering you). So the connection is kept, and
`warm()` opens it while you're still talking. Errors are the same ones urllib raises.
"""
from __future__ import annotations

import http.client
import io
import threading
import time
import urllib.error
import urllib.request
from urllib.parse import urlsplit

IDLE_S = 50.0                       # servers close idle connections after about a minute

_lock = threading.Lock()
_idle: dict[str, list[tuple[http.client.HTTPSConnection, float]]] = {}


def _proxied() -> bool:
    return bool(urllib.request.getproxies())


def _take(host: str) -> http.client.HTTPSConnection | None:
    with _lock:
        kept = _idle.get(host, [])
        while kept:
            conn, since = kept.pop()
            if time.monotonic() - since < IDLE_S:
                return conn
            conn.close()
    return None


def _keep(host: str, conn: http.client.HTTPSConnection) -> None:
    with _lock:
        _idle.setdefault(host, []).append((conn, time.monotonic()))
        while len(_idle[host]) > 2:
            _idle[host].pop(0)[0].close()


def warm(url: str) -> None:
    """Open a connection in the background: a request is coming."""
    host = urlsplit(url).netloc

    def run() -> None:
        with _lock:
            conn = next((c for c, since in _idle.get(host, []) if time.monotonic() - since < IDLE_S), None)
        try:
            if conn is None:
                conn = http.client.HTTPSConnection(host, timeout=8)
                conn.connect()
                _keep(host, conn)
        except (OSError, http.client.HTTPException):
            pass                                        # the real request will say what's wrong

    if not _proxied():
        threading.Thread(target=run, name="bofrot-warm", daemon=True).start()


def send(method: str, url: str, headers: dict[str, str], body: bytes | None, timeout: float) -> bytes:
    """Raises urllib.error.HTTPError for error replies, and OSError when there's no connection."""
    if _proxied():                                      # urllib knows how to go through a proxy
        req = urllib.request.Request(url, data=body, method=method, headers=headers)
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return resp.read()
    parts = urlsplit(url)
    path = parts.path + (f"?{parts.query}" if parts.query else "")
    conn = _take(parts.netloc)
    while True:
        kept = conn is not None
        if conn is None and parts.scheme == "http" and parts.hostname in ("127.0.0.1", "localhost"):
            conn = http.client.HTTPConnection(parts.netloc, timeout=timeout)    # a test server on this computer
        conn = conn or http.client.HTTPSConnection(parts.netloc, timeout=timeout)
        try:
            if conn.sock is not None:
                conn.sock.settimeout(timeout)
            conn.request(method, path, body=body, headers=headers)
            resp = conn.getresponse()
            data = resp.read()
        except (OSError, http.client.HTTPException) as e:
            conn.close()
            if kept and not isinstance(e, TimeoutError):      # it had gone stale: once more on a new one
                conn = None
                continue
            raise urllib.error.URLError(e) from e
        if resp.will_close:
            conn.close()
        else:
            _keep(parts.netloc, conn)
        if resp.status >= 400:
            raise urllib.error.HTTPError(url, resp.status, resp.reason, resp.headers, io.BytesIO(data))
        return data
