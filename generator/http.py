"""Small, polite HTTP client on the standard library: per-host concurrency limits, gzip, timeouts, one retry."""

from __future__ import annotations

import gzip
import threading
import time
import urllib.error
import urllib.request
import zlib
from dataclasses import dataclass
from urllib.parse import urlsplit

SITE_URL = 'https://templateus2006.github.io/company-signals'
USER_AGENT = f'CompanySignalsBot/1.0 (+{SITE_URL}/about/)'
RETRY_STATUSES = {429, 500, 502, 503, 504}


@dataclass
class Response:
    url: str
    status: int = 0
    body: bytes = b''
    content_type: str = ''
    error: str | None = None

    @property
    def ok(self) -> bool:
        return 200 <= self.status < 300 and self.error is None

    def text(self) -> str:
        return self.body.decode('utf-8', 'replace')


class HostLimiter:
    """At most `limit` concurrent requests per host group (e.g. all *.recruitee.com share one API)."""

    def __init__(self, default: int = 8, overrides: dict[str, int] | None = None) -> None:
        self.default = default
        self.overrides = overrides or {}
        self._sems: dict[str, threading.Semaphore] = {}
        self._lock = threading.Lock()

    def key(self, url: str) -> str:
        host = (urlsplit(url).hostname or '').lower()
        for suffix in self.overrides:
            if host == suffix or host.endswith('.' + suffix):
                return suffix
        return host

    def sem(self, url: str) -> threading.Semaphore:
        k = self.key(url)
        with self._lock:
            if k not in self._sems:
                self._sems[k] = threading.Semaphore(self.overrides.get(k, self.default))
            return self._sems[k]


def _decode(body: bytes, encoding: str) -> bytes:
    if encoding == 'gzip':
        return gzip.decompress(body)
    if encoding == 'deflate':
        return zlib.decompress(body)
    return body


def fetch(
    url: str,
    *,
    limiter: HostLimiter | None = None,
    timeout: float = 20,
    accept: str = 'application/json',
    max_bytes: int = 40_000_000,
    retries: int = 1,
) -> Response:
    """GET `url`. Never raises; check `.ok`, `.status` and `.error`."""
    sem = limiter.sem(url) if limiter else None
    resp = Response(url)
    for attempt in range(retries + 1):
        req = urllib.request.Request(url, headers={'User-Agent': USER_AGENT, 'Accept': accept, 'Accept-Encoding': 'gzip'})
        resp = Response(url)
        retry_after = 0.0
        try:
            if sem:
                sem.acquire()
            try:
                with urllib.request.urlopen(req, timeout=timeout) as r:
                    raw = r.read(max_bytes + 1)
                    resp.status = r.status
                    resp.url = r.geturl()
                    resp.content_type = r.headers.get('Content-Type', '')
                    resp.body = _decode(raw[:max_bytes], (r.headers.get('Content-Encoding') or '').lower())
            finally:
                if sem:
                    sem.release()
        except urllib.error.HTTPError as e:
            resp.status = e.code
            resp.error = f'HTTP {e.code}'
            try:
                retry_after = min(30.0, float(e.headers.get('Retry-After') or 0))
            except ValueError:
                retry_after = 0.0
        except Exception as e:  # noqa: BLE001 - network errors, timeouts, bad gzip
            resp.error = f'{type(e).__name__}: {str(e)[:120]}'
        if resp.ok or attempt == retries:
            return resp
        if resp.status and resp.status not in RETRY_STATUSES:
            return resp  # 404 and other definitive answers are not retried
        time.sleep(retry_after or 2.0 * (attempt + 1))
    return resp
