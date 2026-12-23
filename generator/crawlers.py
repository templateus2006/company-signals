"""AI-crawler rules of popular websites: robots.txt verdicts for every known AI bot, plus llms.txt presence.

Site list: Majestic Million (CC BY 3.0), else the Tranco list; the last good list is cached in data/top_sites.txt.
"""

from __future__ import annotations

import io
import re
import time
import urllib.request
import zipfile
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from . import robots as robots_mod
from .bots import PURPOSE_LABELS
from .http import USER_AGENT, HostLimiter, fetch

TRANCO_URL = 'https://tranco-list.eu/top-1m.csv.zip'
MAJESTIC_URL = 'https://downloads.majestic.com/majestic_million.csv'
LIMITER = HostLimiter(default=2)

# Ranked domains that are not websites people visit (CDNs, APIs, trackers), and adult / gambling sites.
_SKIP = re.compile(
    r'(^|\.)(akamai|akadns|akamaiedge|edgekey|cloudfront|amazonaws|googleapis|gstatic|googlevideo|googleusercontent|'
    r'googlesyndication|googletagmanager|google-analytics|doubleclick|fbcdn|cdninstagram|gvt\d|ggpht|azureedge|azurewebsites|trafficmanager|msedge|'
    r'windowsupdate|digicert|sentry|appsflyer|adjust|branch|app-measurement|crashlytics|unity3d|tiktokcdn|'
    r'cloudflare\.net|fastly\.net|b-cdn|myfritz|whatsapp\.net|tiktokv|hicloudcam|triplinkintl|wa\.me|bytefcdn|ibytedtos|cdn|ntp|dns|ocsp|pki|root-servers|in-addr|gtld-servers|nic)\b'
    r'|porn|xxx|sex|xvideos|xnxx|xhamster|onlyfans|chaturbate|stripchat|camsoda|bongacams|livejasmin|hentai|'
    r'casino|bet365|1xbet|stake\.|betway',
    re.I,
)
_SLD = {'co', 'com', 'org', 'net', 'ac', 'gov', 'edu', 'ne', 'or', 'go', 'gob', 'gouv', 'nic'}


def _is_site(domain: str) -> bool:
    """Registrable domains only (bbc.co.uk yes, play.google.com no)."""
    labels = domain.split('.')
    if len(labels) > 3 or (len(labels) == 3 and labels[1] not in _SLD):
        return False
    return len(labels) >= 2 and not _SKIP.search(domain)


_HTML = re.compile(rb'<\s*(!doctype|html|head|body)\b', re.I)


TRANCO_CACHE = Path(__file__).resolve().parent.parent / 'data' / 'top_sites.txt'


def _download_tranco() -> list[tuple[int, str]] | None:
    for attempt in range(3):
        r = fetch(TRANCO_URL, accept='application/zip', timeout=120, max_bytes=60_000_000)
        if r.ok:
            z = zipfile.ZipFile(io.BytesIO(r.body))
            out: list[tuple[int, str]] = []
            with z.open(z.namelist()[0]) as f:
                for line in io.TextIOWrapper(f, encoding='utf-8'):
                    rank, _, domain = line.strip().partition(',')
                    if domain and _is_site(domain.lower()):
                        out.append((int(rank), domain.lower()))
                    if len(out) >= 10_000:
                        break
            return out
        if attempt < 2:
            time.sleep(15 * (attempt + 1))
    return None


def _download_majestic(n: int = 10_000) -> list[tuple[int, str]] | None:
    """Majestic Million (CC BY 3.0), streamed: only the first rows are needed."""
    req = urllib.request.Request(MAJESTIC_URL, headers={'User-Agent': USER_AGENT, 'Accept-Encoding': 'identity'})
    out: list[tuple[int, str]] = []
    try:
        with urllib.request.urlopen(req, timeout=60) as resp:
            for i, raw in enumerate(io.TextIOWrapper(resp, encoding='utf-8', errors='replace')):
                cols = raw.strip().split(',')
                if i == 0 or len(cols) < 3:
                    continue
                if _is_site(cols[2].lower()):
                    out.append((int(cols[0]), cols[2].lower()))
                if len(out) >= n:
                    break
    except (OSError, ValueError):
        return out or None
    return out or None


def tranco_domains(limit: int) -> list[tuple[int, str]]:
    """Top sites: Majestic Million (real websites, ranked by linking domains), else Tranco, else the copy cached in data/ by the last good build."""
    fresh = _download_majestic() or _download_tranco()
    if fresh:
        TRANCO_CACHE.write_text('\n'.join(f'{r},{d}' for r, d in fresh) + '\n', encoding='utf-8')
        return fresh[:limit]
    if not TRANCO_CACHE.exists():
        raise RuntimeError('Top-sites list download failed and no cached copy exists')
    cached = []
    for line in TRANCO_CACHE.read_text(encoding='utf-8').splitlines():
        rank, _, domain = line.partition(',')
        if domain and _is_site(domain):
            cached.append((int(rank), domain))
    return cached[:limit]


def _robots(domain: str) -> tuple[str, robots_mod.Robots | None, str | None]:
    """(state, parsed robots, final url). state: ok | missing | unreachable."""
    for host in (domain, 'www.' + domain):
        r = fetch(f'https://{host}/robots.txt', limiter=LIMITER, timeout=15, accept='text/plain,*/*;q=0.5', max_bytes=500_000)
        if r.ok and not _HTML.search(r.body[:500]):
            return 'ok', robots_mod.parse(r.text()), r.url
        if r.status in (404, 410):
            return 'missing', None, r.url
        if r.ok:  # HTML instead of robots.txt (soft 404): treat as missing
            return 'missing', None, r.url
    return 'unreachable', None, None


def _llms_txt(domain: str) -> bool:
    r = fetch(f'https://{domain}/llms.txt', limiter=LIMITER, timeout=15, accept='text/plain,text/markdown,*/*;q=0.5', max_bytes=200_000)
    if not r.ok or _HTML.search(r.body[:500]):
        return False
    text = r.text().strip()
    return len(text) >= 40 and ('#' in text[:400] or 'http' in text[:2000])


def check_site(rank: int, domain: str) -> dict[str, Any] | None:
    state, parsed, url = _robots(domain)
    if state == 'unreachable':
        return None
    if parsed is None:
        parsed = robots_mod.Robots(allow_all=True)
    rows = robots_mod.bot_access(parsed, [])
    ai_groups = [
        {'agents': g.agents, 'disallow': [r.path for r in g.rules if not r.allow][:12], 'allow': [r.path for r in g.rules if r.allow][:6]}
        for g in parsed.groups
        if any(a.lower() in {row['bot'].lower() for row in rows} or a == '*' for a in g.agents)
    ][:14]
    return {
        'domain': domain,
        'rank': rank,
        'robots': state,
        'robotsUrl': url,
        'llmsTxt': _llms_txt(domain),
        'bots': [{k: row[k] for k in ('bot', 'vendor', 'purpose', 'product', 'status', 'explicitlyListed')} for row in rows],
        'groups': ai_groups,
        'contentSignals': parsed.content_signals[:5],
        'checkedAt': datetime.now(UTC).date().isoformat(),
    }


def blocked_tokens(site: dict[str, Any]) -> set[str]:
    return {b['bot'] for b in site['bots'] if b['status'] == 'blocked'}


def purpose_label(purpose: str) -> str:
    return PURPOSE_LABELS.get(purpose, purpose)
