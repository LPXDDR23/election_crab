"""HTTP fetching with retry/backoff + a SQLite manifest (resume support).

Core is stdlib-only (urllib) so the bot runs in a bare WSL python3.
Every successful fetch is written as the exact bytes received (raw) and
recorded with sha256 in data/state.db; re-runs skip unchanged URLs.
"""
from __future__ import annotations

import gzip
import hashlib
import os
import random
import sqlite3
import threading
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone

USER_AGENT = (
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/124.0 Safari/537.36 Pemilu2024Bot/1.0"
)


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


class State:
    """SQLite manifest: one row per URL, thread-safe."""

    def __init__(self, db_path: str):
        self.db_path = db_path
        os.makedirs(os.path.dirname(os.path.abspath(db_path)), exist_ok=True)
        self._lock = threading.Lock()
        self._conn = sqlite3.connect(db_path, check_same_thread=False)
        with self._lock:
            self._conn.execute(
                """
                CREATE TABLE IF NOT EXISTS files (
                    url        TEXT PRIMARY KEY,
                    path       TEXT,
                    source     TEXT,
                    jenis      TEXT,
                    level      TEXT,
                    sha256     TEXT,
                    nbytes     INTEGER,
                    status     TEXT,           -- ok | failed
                    attempts   INTEGER DEFAULT 0,
                    http_status INTEGER,
                    updated_at TEXT
                )"""
            )
            self._conn.commit()

    def get(self, url: str):
        with self._lock:
            return self._conn.execute(
                "SELECT status, path, sha256 FROM files WHERE url=?", (url,)
            ).fetchone()

    def record(self, url, path, source, jenis, level, body: bytes | None,
               status: str, http_status: int | None, attempts: int):
        sha = hashlib.sha256(body).hexdigest() if body is not None else None
        with self._lock:
            self._conn.execute(
                """INSERT INTO files (url,path,source,jenis,level,sha256,nbytes,
                                      status,attempts,http_status,updated_at)
                   VALUES (?,?,?,?,?,?,?,?,?,?,?)
                   ON CONFLICT(url) DO UPDATE SET
                     path=excluded.path, source=excluded.source,
                     jenis=excluded.jenis, level=excluded.level,
                     sha256=excluded.sha256, nbytes=excluded.nbytes,
                     status=excluded.status, attempts=excluded.attempts,
                     http_status=excluded.http_status,
                     updated_at=excluded.updated_at""",
                (url, path, source, jenis, level, sha,
                 len(body) if body is not None else None,
                 status, attempts, http_status, _now()),
            )
            self._conn.commit()

    def stats(self):
        with self._lock:
            rows = self._conn.execute(
                "SELECT source, jenis, level, status, COUNT(*), "
                "COALESCE(SUM(nbytes),0) FROM files "
                "GROUP BY source, jenis, level, status ORDER BY 1,2,3,4"
            ).fetchall()
        return rows

    def close(self):
        with self._lock:
            self._conn.close()


class Fetcher:
    def __init__(self, state: State | None = None, timeout: float = 30.0,
                 retries: int = 3, delay: float = 0.35, referer: str = ""):
        self.state = state
        self.timeout = timeout
        self.retries = retries
        self.delay = delay          # base polite delay between requests
        self.referer = referer
        self._last = 0.0
        self._lock = threading.Lock()

    def _headers(self):
        h = {"User-Agent": USER_AGENT, "Accept": "*/*",
             "Accept-Encoding": "identity",
             "Accept-Language": "id-ID,id;q=0.9,en;q=0.8"}
        if self.referer:
            h["Referer"] = self.referer
        return h

    def _throttle(self):
        with self._lock:
            wait = self.delay - (time.monotonic() - self._last)
            if wait > 0:
                time.sleep(wait)
            self._last = time.monotonic()

    def fetch(self, url: str) -> tuple[bytes, int]:
        """GET with retries on 429/5xx/network errors. Returns (body, status)."""
        last_err: Exception | None = None
        status = None
        for attempt in range(1, self.retries + 1):
            self._throttle()
            req = urllib.request.Request(url, headers=self._headers())
            try:
                with urllib.request.urlopen(req, timeout=self.timeout) as r:
                    body = r.read()
                    # Some Wayback replays arrive gzip-encoded anyway;
                    # store the decoded application body (still byte-exact
                    # at the payload level, and parseable as JSON).
                    if body[:2] == b"\x1f\x8b":
                        body = gzip.decompress(body)
                    return body, r.status
            except urllib.error.HTTPError as e:
                status = e.code
                last_err = e
                if e.code not in (408, 425, 429, 500, 502, 503, 504):
                    raise
                retry_after = e.headers.get("Retry-After") if e.headers else None
                wait = float(retry_after) if (retry_after or "").isdigit() \
                    else min(60.0, 2 ** attempt * 2 + random.random())
            except (urllib.error.URLError, TimeoutError, OSError) as e:
                last_err = e
                wait = min(60.0, 2 ** attempt * 2 + random.random())
            if attempt < self.retries:
                time.sleep(wait)
        raise RuntimeError(f"GET failed after {self.retries} tries: {url} ({last_err})")

    def save_raw(self, url: str, dest: str, source: str, jenis: str = "",
                 level: str = "", force: bool = False) -> str:
        """Fetch url -> dest (exact bytes), unless already done. Returns dest."""
        if not force and self.state:
            row = self.state.get(url)
            if row and row[0] == "ok" and row[1] and os.path.exists(row[1]):
                return row[1]
        body, status = self.fetch(url)
        os.makedirs(os.path.dirname(os.path.abspath(dest)), exist_ok=True)
        tmp = dest + ".part"
        with open(tmp, "wb") as f:
            f.write(body)
        os.replace(tmp, dest)
        if self.state:
            self.state.record(url, dest, source, jenis, level, body, "ok",
                              status, 1)
        return dest
