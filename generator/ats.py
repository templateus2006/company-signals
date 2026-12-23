"""Live open-job summaries from the public job-board APIs of seven applicant tracking systems (no keys needed)."""

from __future__ import annotations

import json
import re
import threading
import xml.etree.ElementTree as ET
from collections import Counter
from datetime import UTC, datetime
from typing import Any

from .http import HostLimiter, fetch

ATS_NAMES = {
    'greenhouse': 'Greenhouse',
    'lever': 'Lever',
    'ashby': 'Ashby',
    'smartrecruiters': 'SmartRecruiters',
    'recruitee': 'Recruitee',
    'workable': 'Workable',
    'personio': 'Personio',
}

# Per-API politeness: Workable and Personio rate-limit hard.
LIMITER = HostLimiter(
    default=6,
    overrides={
        'boards-api.greenhouse.io': 4,
        'api.lever.co': 4,
        'api.ashbyhq.com': 4,
        'api.smartrecruiters.com': 6,
        'recruitee.com': 4,
        'apply.workable.com': 1,
        'jobs.personio.de': 2,
    },
)

_REMOTE = re.compile(r'\bremote\b|\banywhere\b|\bhome[- ]?office\b|\bwork from home\b', re.I)


def board_url(ats: str, slug: str) -> str:
    return {
        'greenhouse': f'https://job-boards.greenhouse.io/{slug}',
        'lever': f'https://jobs.lever.co/{slug}',
        'ashby': f'https://jobs.ashbyhq.com/{slug}',
        'smartrecruiters': f'https://jobs.smartrecruiters.com/{slug}',
        'recruitee': f'https://{slug}.recruitee.com/',
        'workable': f'https://apply.workable.com/{slug}/',
        'personio': f'https://{slug}.jobs.personio.de/',
    }[ats]


def _date(value: Any) -> str | None:
    """ISO date (YYYY-MM-DD) from ISO strings or epoch milliseconds."""
    if value in (None, ''):
        return None
    try:
        if isinstance(value, int | float):
            return datetime.fromtimestamp(value / 1000, UTC).date().isoformat()
        return datetime.fromisoformat(str(value).replace('Z', '+00:00')).date().isoformat()
    except (ValueError, OSError, OverflowError):
        m = re.match(r'\d{4}-\d{2}-\d{2}', str(value))
        return m.group(0) if m else None


def _job(title: Any, location: Any, department: Any, url: Any, posted: Any, remote: bool | None = None) -> dict[str, Any] | None:
    t = str(title or '').strip()
    if not t:
        return None
    loc = str(location or '').strip()
    return {
        'title': t[:160],
        'location': loc[:120],
        'department': str(department or '').strip()[:80],
        'url': str(url or '').strip(),
        'posted': _date(posted),
        'remote': bool(remote) if remote is not None else bool(_REMOTE.search(loc)),
    }


def _json(url: str) -> Any:
    r = fetch(url, limiter=LIMITER, retries=3)
    if not r.ok:
        raise LookupError(r.error or f'HTTP {r.status}')
    return json.loads(r.body)


def fetch_greenhouse(slug: str) -> tuple[list[dict[str, Any]], int]:
    data = _json(f'https://boards-api.greenhouse.io/v1/boards/{slug}/jobs')
    depts: dict[int, str] = {}
    try:  # small extra call: the light job list has no departments
        for d in _json(f'https://boards-api.greenhouse.io/v1/boards/{slug}/departments').get('departments') or []:
            for j in d.get('jobs') or []:
                depts[j.get('id')] = d.get('name') or ''
    except LookupError:
        pass
    jobs = [
        _job(j.get('title'), (j.get('location') or {}).get('name'), depts.get(j.get('id')), j.get('absolute_url'),
             j.get('first_published') or j.get('updated_at'))
        for j in data.get('jobs') or []
    ]
    jobs = [j for j in jobs if j]
    return jobs, len(jobs)


def fetch_lever(slug: str) -> tuple[list[dict[str, Any]], int]:
    try:
        data = _json(f'https://api.lever.co/v0/postings/{slug}?mode=json')
    except LookupError:
        data = _json(f'https://api.eu.lever.co/v0/postings/{slug}?mode=json')
    jobs = []
    for j in data if isinstance(data, list) else []:
        c = j.get('categories') or {}
        jobs.append(_job(j.get('text'), c.get('location'), c.get('team') or c.get('department'), j.get('hostedUrl'),
                         j.get('createdAt'), (j.get('workplaceType') == 'remote') or None))
    jobs = [j for j in jobs if j]
    return jobs, len(jobs)


def fetch_ashby(slug: str) -> tuple[list[dict[str, Any]], int]:
    data = _json(f'https://api.ashbyhq.com/posting-api/job-board/{slug}')
    jobs = [
        _job(j.get('title'), j.get('location'), j.get('department') or j.get('team'), j.get('jobUrl'), j.get('publishedAt'),
             bool(j.get('isRemote')) or (j.get('workplaceType') == 'Remote') or None)
        for j in data.get('jobs') or []
        if j.get('isListed', True)
    ]
    jobs = [j for j in jobs if j]
    return jobs, len(jobs)


def fetch_smartrecruiters(slug: str) -> tuple[list[dict[str, Any]], int]:
    data = _json(f'https://api.smartrecruiters.com/v1/companies/{slug}/postings?limit=100')
    jobs = []
    for j in data.get('content') or []:
        loc = j.get('location') or {}
        where = ', '.join(x for x in (loc.get('city'), loc.get('region'), (loc.get('country') or '').upper()) if x)
        jobs.append(_job(j.get('name'), where, (j.get('department') or {}).get('label'),
                         f'https://jobs.smartrecruiters.com/{slug}/{j.get("id")}', j.get('releasedDate'),
                         bool(loc.get('remote')) or None))
    jobs = [j for j in jobs if j]
    return jobs, int(data.get('totalFound') or len(jobs))


def fetch_recruitee(slug: str) -> tuple[list[dict[str, Any]], int]:
    data = _json(f'https://{slug}.recruitee.com/api/offers/')
    jobs = [
        _job(j.get('title'), j.get('location'), j.get('department'), j.get('careers_url'), j.get('published_at') or j.get('created_at'),
             bool(j.get('remote')) or None)
        for j in data.get('offers') or []
    ]
    jobs = [j for j in jobs if j]
    return jobs, len(jobs)


def fetch_workable(slug: str) -> tuple[list[dict[str, Any]], int]:
    data = _json(f'https://apply.workable.com/api/v1/widget/accounts/{slug}')
    jobs = []
    for j in data.get('jobs') or []:
        where = ', '.join(x for x in (j.get('city'), j.get('state'), j.get('country')) if x)
        jobs.append(_job(j.get('title'), where, j.get('department'), j.get('url') or j.get('shortlink'),
                         j.get('published_on') or j.get('created_at'), bool(j.get('telecommuting')) or None))
    jobs = [j for j in jobs if j]
    return jobs, len(jobs)


def fetch_personio(slug: str) -> tuple[list[dict[str, Any]], int]:
    r = fetch(f'https://{slug}.jobs.personio.de/xml', limiter=LIMITER, accept='application/xml,text/xml;q=0.9,*/*;q=0.5')
    if not r.ok or b'<workzag-jobs' not in r.body[:3000]:
        raise LookupError(r.error or 'no Personio feed')
    root = ET.fromstring(r.body)
    jobs = []
    for p in root.iter('position'):
        g = lambda tag: (p.findtext(tag) or '').strip()  # noqa: E731
        jobs.append(_job(g('name'), g('office'), g('department'), f'https://{slug}.jobs.personio.de/job/{g("id")}', g('createdAt')))
    jobs = [j for j in jobs if j]
    return jobs, len(jobs)


FETCHERS = {
    'greenhouse': fetch_greenhouse,
    'lever': fetch_lever,
    'ashby': fetch_ashby,
    'smartrecruiters': fetch_smartrecruiters,
    'recruitee': fetch_recruitee,
    'workable': fetch_workable,
    'personio': fetch_personio,
}


def summarize(board: dict[str, Any], jobs: list[dict[str, Any]], total: int) -> dict[str, Any]:
    """What a company page shows: counts, top departments and locations, newest jobs."""
    depts = Counter(j['department'] for j in jobs if j['department'])
    locs = Counter(j['location'] for j in jobs if j['location'])
    newest = sorted(jobs, key=lambda j: j['posted'] or '', reverse=True)[:15]
    return {
        'ats': board['ats'],
        'slug': board['slug'],
        'name': board['name'],
        'countries': board.get('countries') or [],
        'boardUrl': board_url(board['ats'], board['slug']),
        'openJobs': total,
        'remoteJobs': sum(1 for j in jobs if j['remote']),
        'sampledJobs': len(jobs),
        'departments': depts.most_common(10),
        'locations': locs.most_common(10),
        'newestJobs': newest,
        'newestPosted': newest[0]['posted'] if newest and newest[0]['posted'] else None,
    }


FAILURES: Counter[str] = Counter()
RATE_LIMITED: list[dict[str, Any]] = []  # retried slowly at the end of the run
_FAIL_LOCK = threading.Lock()


def fetch_board(board: dict[str, Any]) -> dict[str, Any] | None:
    try:
        jobs, total = FETCHERS[board['ats']](board['slug'])
    except (LookupError, ValueError, ET.ParseError, KeyError, TypeError, AttributeError) as exc:
        with _FAIL_LOCK:
            FAILURES[f"{board['ats']}: {str(exc)[:40] or type(exc).__name__}"] += 1
            if 'HTTP 429' in str(exc):
                RATE_LIMITED.append(board)
        return None
    if total <= 0:
        with _FAIL_LOCK:
            FAILURES[f"{board['ats']}: no open jobs"] += 1
        return None
    return summarize(board, jobs, total)
