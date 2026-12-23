"""Build the static site: python -m generator.build --out site [--ats-limit 2500] [--crawler-limit 3000]."""

from __future__ import annotations

import argparse
import gzip
import json
import shutil
import sys
import time
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Callable, Iterable
from xml.sax.saxutils import escape as xml_escape

from . import site
from .ats import ATS_NAMES, FAILURES, RATE_LIMITED, fetch_board
from .bots import ROBOTS_BOTS
from .crawlers import blocked_tokens, check_site, tranco_domains
from .http import SITE_URL

ROOT = Path(__file__).resolve().parent.parent
BOARDS = ROOT / 'data' / 'boards.json.gz'
SNAPSHOT = ROOT / 'data' / 'snapshot.json.gz'
MIN_JOBS = 3


def log(msg: str) -> None:
    print(f'[{datetime.now().strftime("%H:%M:%S")}] {msg}', flush=True)


def run_parallel(items: list[Any], fn: Callable[[Any], Any], workers: int, label: str) -> list[Any]:
    out: list[Any] = []
    started = time.monotonic()
    with ThreadPoolExecutor(workers) as pool:
        futures = [pool.submit(fn, it) for it in items]
        for i, fut in enumerate(as_completed(futures), 1):
            try:
                res = fut.result()
            except Exception as exc:  # one bad host must not stop the build
                log(f'{label}: error {type(exc).__name__}: {exc}')
                res = None
            if res is not None:
                out.append(res)
            if i % 250 == 0 or i == len(items):
                log(f'{label}: {i}/{len(items)} done, {len(out)} kept, {time.monotonic() - started:.0f}s')
    return out


def load_snapshot() -> dict[str, Any]:
    if SNAPSHOT.exists():
        with gzip.open(SNAPSHOT, 'rt', encoding='utf-8') as f:
            return json.load(f)
    return {}


def save_snapshot(companies: list[dict[str, Any]], sites: list[dict[str, Any]], updated: str) -> None:
    data = {
        'date': updated,
        'jobs': {f'{c["ats"]}/{c["slug"]}': c['openJobs'] for c in companies},
        'blocked': {s['domain']: sorted(blocked_tokens(s)) for s in sites},
    }
    with gzip.open(SNAPSHOT, 'wt', encoding='utf-8') as f:
        json.dump(data, f, separators=(',', ':'), sort_keys=True)


def write(out: Path, path: str, html: str) -> None:
    target = out / path.strip('/') / 'index.html' if path.endswith('/') else out / path.strip('/')
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(html, encoding='utf-8')


def sitemap(paths: Iterable[str], updated: str) -> str:
    urls = ''.join(f'<url><loc>{xml_escape(SITE_URL + p)}</loc><lastmod>{updated}</lastmod></url>' for p in paths)
    return f'<?xml version="1.0" encoding="UTF-8"?><urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">{urls}</urlset>'


def collect_companies(limit: int) -> list[dict[str, Any]]:
    with gzip.open(BOARDS, 'rt', encoding='utf-8') as f:
        boards = json.load(f)['boards']
    boards = sorted((b for b in boards if b.get('ats') in ATS_NAMES), key=lambda b: -(b.get('jobs') or 0))[:limit]
    log(f'ATS: fetching {len(boards)} job boards')
    companies = run_parallel(boards, fetch_board, 32, 'ATS')
    for round_ in range(2):  # rate-limited boards: wait, then retry with low concurrency
        if not RATE_LIMITED:
            break
        retry = RATE_LIMITED[:]
        RATE_LIMITED.clear()
        log(f'ATS: {len(retry)} boards were rate-limited, retrying slowly (round {round_ + 1})')
        time.sleep(90)
        companies += run_parallel(retry, fetch_board, 2, 'ATS retry')
    for reason, n in FAILURES.most_common(12):
        log(f'ATS skipped: {n} x {reason}')
    seen: set[str] = set()
    kept = []
    for c in sorted(companies, key=lambda c: -c['openJobs']):
        path = site.company_path(c)
        if c['openJobs'] >= MIN_JOBS and path not in seen:
            seen.add(path)
            kept.append(c)
    return kept


def collect_sites(limit: int) -> list[dict[str, Any]]:
    domains = tranco_domains(int(limit * 1.25))  # some are unreachable or not websites
    log(f'Crawlers: checking {len(domains)} domains')
    sites = run_parallel(domains, lambda rd: check_site(*rd), 48, 'Crawlers')
    return sorted(sites, key=lambda s: s['rank'])[:limit]


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument('--out', default='site')
    ap.add_argument('--ats-limit', type=int, default=2500)
    ap.add_argument('--crawler-limit', type=int, default=3000)
    ap.add_argument('--no-snapshot', action='store_true', help='do not overwrite data/snapshot.json.gz')
    args = ap.parse_args(argv)

    updated = datetime.now(UTC).date().isoformat()
    prev = load_snapshot()
    fresh_baseline = False
    if prev.get('date'):
        age = (datetime.fromisoformat(updated) - datetime.fromisoformat(prev['date'])).days
        if age < 5:  # a re-run within the week: keep last week's baseline, show no "since last week" deltas
            log(f'Snapshot is only {age} days old: deltas off, baseline kept')
            prev, fresh_baseline = {}, True
    prev_jobs: dict[str, int] = prev.get('jobs', {})
    prev_blocked: dict[str, list[str]] = prev.get('blocked', {})

    companies = collect_companies(args.ats_limit) if args.ats_limit else []
    sites = collect_sites(args.crawler_limit) if args.crawler_limit else []
    log(f'{len(companies)} company pages, {len(sites)} site pages')
    if args.ats_limit and len(companies) < args.ats_limit * 0.3 or args.crawler_limit and len(sites) < args.crawler_limit * 0.3:
        log('Too few results: refusing to publish a broken site')
        return 1

    out = ROOT / args.out if not Path(args.out).is_absolute() else Path(args.out)
    shutil.rmtree(out, ignore_errors=True)
    out.mkdir(parents=True)
    paths: list[str] = []

    def emit(path: str, html: str) -> None:
        write(out, path, html)
        paths.append(path)

    by_ats: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for c in companies:
        by_ats[c['ats']].append(c)
        emit(site.company_path(c), site.render_company(c, prev_jobs.get(f'{c["ats"]}/{c["slug"]}'), updated))
    for ats, cs in by_ats.items():
        emit(f'/ats/{ats}/', site.render_ats_index(ats, cs, updated))
    emit('/ats/', site.render_ats_home(by_ats, updated))

    bots = [(b.token, b.vendor, b.product) for b in ROBOTS_BOTS]
    for s in sites:
        before = prev_blocked.get(s['domain'])
        emit(site.site_path(s['domain']), site.render_site(s, set(before) if before is not None else None, updated))
    for token, vendor, product in bots:
        emit(site.bot_path(token), site.render_bot(token, vendor, product, sites, updated))
    emit('/ai-crawlers/', site.render_crawler_home(sites, bots, updated))

    emit('/', site.render_home(len(companies), sum(c['openJobs'] for c in companies), len(sites), updated))
    emit('/about/', site.render_about(updated))

    (out / 'style.css').write_text(site.CSS.strip(), encoding='utf-8')
    (out / 'sitemap.xml').write_text(sitemap(paths, updated), encoding='utf-8')
    (out / 'robots.txt').write_text(f'User-agent: *\nAllow: /\n\nSitemap: {SITE_URL}/sitemap.xml\n', encoding='utf-8')
    (out / '.nojekyll').write_text('', encoding='utf-8')
    (out / '404.html').write_text(
        site.page(path='/404.html', title='Page not found', description='Page not found.',
                  body=f'<h1>Page not found</h1><p>This company or website is not in this week\'s index. <a href="{site.href("/")}">Go to the home page</a>.</p>',
                  updated=updated),
        encoding='utf-8',
    )
    for key_file in (ROOT / 'static').glob('*'):
        shutil.copy(key_file, out / key_file.name)
    (out / 'urls.txt').write_text('\n'.join(SITE_URL + p for p in paths), encoding='utf-8')

    if not args.no_snapshot and not fresh_baseline:
        save_snapshot(companies, sites, updated)
    log(f'Wrote {len(paths)} pages to {out}')
    return 0


if __name__ == '__main__':
    sys.exit(main())
