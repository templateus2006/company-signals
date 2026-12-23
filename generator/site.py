"""Static HTML rendering. All text from job boards and robots.txt files is untrusted and escaped."""

from __future__ import annotations

import re
from html import escape
from typing import Any
from urllib.parse import quote

from .ats import ATS_NAMES
from .http import SITE_URL

SITE_NAME = 'Company Signals'
APIFY = 'https://apify.com/andtsc'
TOOLS = {
    'jobs': (f'{APIFY}/career-site-jobs', 'Career Page & Job Board Scraper',
             'Export every open job from Greenhouse, Lever, Ashby, Workable, SmartRecruiters, Recruitee and Personio as JSON, CSV or Excel, or search 10,000+ job boards at once.'),
    'geo': (f'{APIFY}/ai-geo-site-audit', 'AI Crawler Checker & GEO Audit',
            'Check your own site: robots.txt rules for 25+ AI bots, live firewall tests as GPTBot and ClaudeBot, llms.txt, schema and a 0-100 GEO score with fixes.'),
    'brand': (f'{APIFY}/ai-brand-visibility', 'AI Brand Visibility Checker',
              'See whether ChatGPT, Gemini, Claude and Perplexity recommend your brand, and where competitors appear instead.'),
    'cite': (f'{APIFY}/ai-citation-finder', 'AI Citation Finder',
             'Find which websites AI assistants cite for your market and get a ranked outreach list.'),
    'kw': (f'{APIFY}/keyword-question-discovery', 'Keyword Finder',
           'Long-tail keywords and questions from Google autocomplete, YouTube, Amazon, eBay and the App Store.'),
}

CSS = """
:root{--bg:#fff;--fg:#17191c;--muted:#5f6670;--line:#e4e7eb;--card:#f7f8fa;--accent:#1d4ed8;--ok:#15803d;--bad:#b91c1c;--warn:#b45309}
@media (prefers-color-scheme:dark){:root{--bg:#0f1115;--fg:#e8eaed;--muted:#9aa0a6;--line:#2a2e35;--card:#161a20;--accent:#7aa2ff;--ok:#4ade80;--bad:#f87171;--warn:#fbbf24}}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--fg);font:16px/1.55 system-ui,-apple-system,Segoe UI,Roboto,sans-serif}
header,main,footer{max-width:1040px;margin:0 auto;padding:16px}header{display:flex;gap:18px;align-items:center;flex-wrap:wrap;border-bottom:1px solid var(--line)}
header a.brand{font-weight:700;color:var(--fg);text-decoration:none;margin-right:auto}a{color:var(--accent)}h1{font-size:28px;line-height:1.25;margin:18px 0 6px}
h2{font-size:20px;margin-top:34px}.muted,small{color:var(--muted)}.kpis{display:grid;grid-template-columns:repeat(auto-fill,minmax(160px,1fr));gap:10px;margin:18px 0}
.kpi{background:var(--card);border:1px solid var(--line);border-radius:10px;padding:10px 14px}.kpi b{display:block;font-size:22px}
.table-wrap{overflow-x:auto}table{border-collapse:collapse;width:100%;font-size:15px}th,td{text-align:left;padding:7px 8px;border-bottom:1px solid var(--line);vertical-align:top}
th{font-size:13px;color:var(--muted)}.ok{color:var(--ok);font-weight:600}.bad{color:var(--bad);font-weight:600}.warn{color:var(--warn);font-weight:600}
.cta{border:1px solid var(--accent);border-radius:12px;padding:14px 18px;margin:24px 0;background:var(--card)}.cta a.btn{display:inline-block;margin-top:6px;font-weight:600}
.tools{display:grid;grid-template-columns:repeat(auto-fill,minmax(280px,1fr));gap:12px}.tools div{border:1px solid var(--line);border-radius:10px;padding:12px 14px}
code{background:var(--card);padding:1px 5px;border-radius:4px;font-size:14px}pre{background:var(--card);padding:10px;border-radius:8px;overflow-x:auto;font-size:13px}
.bar{height:6px;background:var(--line);border-radius:3px;min-width:90px}.bar span{display:block;height:100%;background:var(--accent);border-radius:3px}
footer{border-top:1px solid var(--line);margin-top:40px;font-size:14px;color:var(--muted)}ul.cols{columns:3 220px;padding-left:18px}
"""


def e(value: Any) -> str:
    return escape(str(value if value is not None else ''), quote=True)


def safe_url(url: str | None) -> str:
    u = (url or '').strip()
    return e(u) if re.match(r'^https?://', u, re.I) else '#'


def slugify(value: str) -> str:
    return re.sub(r'[^A-Za-z0-9._-]+', '-', value).strip('-') or 'x'


def company_path(c: dict[str, Any]) -> str:
    return f'/ats/{c["ats"]}/{slugify(c["slug"])}/'


def site_path(domain: str) -> str:
    return f'/ai-crawlers/site/{quote(domain)}/'


def bot_path(token: str) -> str:
    return f'/ai-crawlers/bot/{slugify(token.lower())}/'


def href(path: str) -> str:
    """Site-relative link that works on a GitHub Pages project site (/company-signals/...)."""
    base = SITE_URL.split('github.io', 1)[1] if 'github.io' in SITE_URL else ''
    return e(base + path)


def bar(x: float) -> str:
    return f'<div class="bar"><span style="width:{max(0, min(100, round(x * 100)))}%"></span></div>'


def pct(x: float) -> str:
    return f'{x * 100:.0f}%'


def tool_cta(key: str, lead: str) -> str:
    url, name, desc = TOOLS[key]
    return f'<div class="cta"><b>{e(lead)}</b><br>{e(desc)}<br><a class="btn" href="{e(url)}">{e(name)} on Apify →</a></div>'


def tools_grid(keys: list[str] | None = None) -> str:
    cards = ''.join(
        f'<div><a href="{e(TOOLS[k][0])}"><b>{e(TOOLS[k][1])}</b></a><br><small>{e(TOOLS[k][2])}</small></div>' for k in (keys or list(TOOLS))
    )
    return f'<div class="tools">{cards}</div>'


def page(*, path: str, title: str, description: str, body: str, updated: str, jsonld: str = '') -> str:
    canonical = SITE_URL + path
    return f"""<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{e(title)}</title><meta name="description" content="{e(description)}"><link rel="canonical" href="{e(canonical)}">
<meta property="og:title" content="{e(title)}"><meta property="og:description" content="{e(description)}"><meta property="og:type" content="website">
<meta property="og:url" content="{e(canonical)}"><link rel="stylesheet" href="{href('/style.css')}">{jsonld}</head><body>
<header><a class="brand" href="{href('/')}">{SITE_NAME}</a><a href="{href('/ats/')}">Which ATS?</a><a href="{href('/ai-crawlers/')}">AI crawler index</a><a href="{href('/about/')}">About</a></header>
<main>{body}</main>
<footer><p>{SITE_NAME} is an independent, free index rebuilt every week from public data: company job-board APIs and websites' own robots.txt and llms.txt files. Last update: {e(updated)}. Not affiliated with any company or ATS listed.
Site ranking: <a href="https://majestic.com/reports/majestic-million">Majestic Million</a> (CC BY 3.0) / <a href="https://tranco-list.eu/">Tranco</a>. <a href="{href('/about/')}">Method and contact</a>.</p></footer></body></html>"""


# ------------------------------------------------------------------------------------------------ companies (ATS)

def render_company(c: dict[str, Any], prev_jobs: int | None, updated: str) -> str:
    ats = ATS_NAMES[c['ats']]
    name = c['name']
    n = c['openJobs']
    delta = ''
    if prev_jobs is not None and prev_jobs != n:
        diff = n - prev_jobs
        delta = f' <small class="{"ok" if diff > 0 else "bad"}">({diff:+d} since last week)</small>'
    depts = ''.join(f'<tr><td>{e(d)}</td><td>{k}</td></tr>' for d, k in c['departments']) or '<tr><td colspan="2" class="muted">Not published by this board</td></tr>'
    locs = ''.join(f'<tr><td>{e(loc)}</td><td>{k}</td></tr>' for loc, k in c['locations']) or '<tr><td colspan="2" class="muted">Not published</td></tr>'
    jobs = ''.join(
        f'<tr><td><a href="{safe_url(j["url"])}" rel="nofollow noopener">{e(j["title"])}</a></td><td>{e(j["location"])}</td><td>{e(j["department"])}</td><td>{e(j["posted"] or "")}</td></tr>'
        for j in c['newestJobs']
    )
    sample_note = f' Counts below are from the newest {c["sampledJobs"]} postings.' if c['sampledJobs'] < n else ''
    remote_share = c['remoteJobs'] / c['sampledJobs'] if c['sampledJobs'] else 0
    body = f"""<p class="muted"><a href="{href('/ats/')}">Which ATS?</a> › <a href="{href(f'/ats/{c["ats"]}/')}">{e(ats)}</a></p>
<h1>What ATS does {e(name)} use?</h1>
<p><b>{e(name)} uses {e(ats)}</b> as its applicant tracking system. Its public job board is <a href="{safe_url(c['boardUrl'])}" rel="nofollow noopener">{e(c['boardUrl'])}</a>, which lists <b>{n:,} open jobs</b>{delta} as of {e(updated)}.{sample_note}</p>
<div class="kpis"><div class="kpi"><small>ATS</small><b>{e(ats)}</b></div><div class="kpi"><small>Open jobs</small><b>{n:,}</b></div>
<div class="kpi"><small>Remote share</small><b>{pct(remote_share)}</b></div><div class="kpi"><small>Newest posting</small><b>{e(c['newestPosted'] or '—')}</b></div></div>
{tool_cta('jobs', f'Need all {n:,} {name} jobs as a spreadsheet or API feed?')}
<h2>Newest {e(name)} job postings</h2><div class="table-wrap"><table><tr><th>Job</th><th>Location</th><th>Department</th><th>Posted</th></tr>{jobs}</table></div>
<h2>Departments hiring</h2><div class="table-wrap"><table><tr><th>Department</th><th>Open jobs</th></tr>{depts}</table></div>
<h2>Top locations</h2><div class="table-wrap"><table><tr><th>Location</th><th>Open jobs</th></tr>{locs}</table></div>
<h2>Applying to {e(name)} through {e(ats)}</h2>
<p>Applications go through {e(name)}'s {e(ats)} job board, so resumes are parsed by {e(ats)}. Use a simple one-column layout, standard section headings and the exact job title and skills from the posting. Each job link above opens the official posting on {e(ats)}.</p>
<p class="muted">Data comes from {e(ats)}'s public job board API and is refreshed weekly. <a href="{href(f'/ats/{c["ats"]}/')}">See other companies using {e(ats)}</a>.</p>"""
    title = f'What ATS does {name} use? {ats} · {n:,} open jobs'
    desc = f'{name} hires through {ats}: {n:,} open jobs on its public {ats} job board, top departments, locations and the newest postings. Updated {updated}.'
    return page(path=company_path(c), title=title, description=desc, body=body, updated=updated)


def render_ats_index(ats: str, companies: list[dict[str, Any]], updated: str) -> str:
    name = ATS_NAMES[ats]
    total = sum(c['openJobs'] for c in companies)
    rows = ''.join(
        f'<tr><td><a href="{href(company_path(c))}">{e(c["name"])}</a></td><td>{c["openJobs"]:,}</td><td>{e(", ".join(c["countries"][:3]))}</td></tr>'
        for c in companies
    )
    body = f"""<p class="muted"><a href="{href('/ats/')}">Which ATS?</a> › {e(name)}</p>
<h1>Companies using {e(name)}</h1><p>{len(companies):,} companies with a public {e(name)} job board, with <b>{total:,} open jobs</b> between them, sorted by open jobs. Updated {e(updated)}.</p>
{tool_cta('jobs', f'Download every {name} job in one file')}
<div class="table-wrap"><table><tr><th>Company</th><th>Open jobs</th><th>Countries</th></tr>{rows}</table></div>"""
    return page(path=f'/ats/{ats}/', title=f'Companies using {name}: {len(companies):,} career sites, {total:,} open jobs',
                description=f'List of {len(companies):,} companies that use {name} as their ATS, with open job counts from their public {name} job boards. Updated weekly.',
                body=body, updated=updated)


def render_ats_home(by_ats: dict[str, list[dict[str, Any]]], updated: str) -> str:
    all_c = sorted((c for cs in by_ats.values() for c in cs), key=lambda c: -c['openJobs'])
    ats_rows = ''.join(
        f'<tr><td><a href="{href(f"/ats/{a}/")}">{e(ATS_NAMES[a])}</a></td><td>{len(cs):,}</td><td>{sum(c["openJobs"] for c in cs):,}</td></tr>'
        for a, cs in sorted(by_ats.items(), key=lambda x: -len(x[1]))
    )
    top = ''.join(
        f'<tr><td><a href="{href(company_path(c))}">{e(c["name"])}</a></td><td>{e(ATS_NAMES[c["ats"]])}</td><td>{c["openJobs"]:,}</td></tr>' for c in all_c[:150]
    )
    body = f"""<h1>Which ATS does a company use?</h1>
<p>Find the applicant tracking system behind {len(all_c):,} company career sites, with live open-job counts from each public job board. Pick an ATS or a company below.</p>
<div class="table-wrap"><table><tr><th>ATS</th><th>Companies</th><th>Open jobs</th></tr>{ats_rows}</table></div>
{tool_cta('jobs', 'Search all these job boards at once by title, location and remote')}
<h2>Companies with the most open jobs</h2><div class="table-wrap"><table><tr><th>Company</th><th>ATS</th><th>Open jobs</th></tr>{top}</table></div>"""
    return page(path='/ats/', title=f'Which ATS does a company use? {len(all_c):,} career sites checked',
                description='Look up which applicant tracking system (Greenhouse, Lever, Ashby, Workable, SmartRecruiters, Recruitee, Personio) a company uses, with live open job counts.',
                body=body, updated=updated)


# ------------------------------------------------------------------------------------------------ AI crawlers

STATUS_HTML = {'blocked': '<span class="bad">Blocked</span>', 'partially-blocked': '<span class="warn">Partly blocked</span>', 'allowed': '<span class="ok">Allowed</span>'}
HEADLINE_BOTS = ['GPTBot', 'OAI-SearchBot', 'ChatGPT-User', 'ClaudeBot', 'PerplexityBot', 'Google-Extended', 'CCBot', 'Bytespider']


def render_site(s: dict[str, Any], prev_blocked: set[str] | None, updated: str) -> str:
    d = s['domain']
    blocked = [b for b in s['bots'] if b['status'] == 'blocked']
    gpt = next((b['status'] for b in s['bots'] if b['bot'] == 'GPTBot'), 'allowed')
    answer = ('Yes. ' if gpt == 'blocked' else 'No. ') + (
        f'{d} blocks GPTBot in its robots.txt.' if gpt == 'blocked' else f'{d} does not block GPTBot in its robots.txt.'
    )
    if s['robots'] == 'missing':
        answer = f'No. {d} has no robots.txt file, so no AI crawler is blocked by robots.txt.'
    rows = ''.join(
        f'<tr><td><a href="{href(bot_path(b["bot"]))}">{e(b["bot"])}</a></td><td>{e(b["vendor"])}</td><td>{e(b["product"])}</td><td>{STATUS_HTML.get(b["status"], e(b["status"]))}</td></tr>'
        for b in s['bots']
    )
    change = ''
    if prev_blocked is not None:
        now = {b['bot'] for b in blocked}
        added, removed = sorted(now - prev_blocked), sorted(prev_blocked - now)
        if added or removed:
            change = '<h2>Changes since last week</h2><ul>' + ''.join(f'<li class="bad">Now blocks {e(x)}</li>' for x in added) + ''.join(
                f'<li class="ok">No longer blocks {e(x)}</li>' for x in removed) + '</ul>'
    groups = ''.join(
        '<pre>' + e('\n'.join([*(f'User-agent: {a}' for a in g['agents']), *(f'Disallow: {p}' for p in g['disallow']), *(f'Allow: {p}' for p in g['allow'])])) + '</pre>'
        for g in s['groups']
    ) or '<p class="muted">No user-agent groups.</p>'
    llms = 'Yes' if s['llmsTxt'] else 'No'
    body = f"""<p class="muted"><a href="{href('/ai-crawlers/')}">AI crawler index</a> › {e(d)}</p>
<h1>Does {e(d)} block GPTBot and other AI crawlers?</h1>
<p><b>{e(answer)}</b> In total its robots.txt blocks <b>{len(blocked)} of {len(s['bots'])}</b> known AI crawlers. Checked {e(s['checkedAt'])}.</p>
<div class="kpis"><div class="kpi"><small>Popularity rank</small><b>#{s['rank']:,}</b></div><div class="kpi"><small>AI bots blocked</small><b>{len(blocked)}</b></div>
<div class="kpi"><small>GPTBot</small><b>{STATUS_HTML.get(gpt, '')}</b></div><div class="kpi"><small>llms.txt</small><b>{llms}</b></div></div>
{change}
<h2>AI crawler rules for {e(d)}</h2><div class="table-wrap"><table><tr><th>Crawler</th><th>Company</th><th>Used for</th><th>robots.txt</th></tr>{rows}</table></div>
{tool_cta('geo', 'Is your own site visible to AI assistants?')}
<h2>Relevant robots.txt groups</h2><p class="muted">From <a href="{safe_url(s.get('robotsUrl'))}" rel="nofollow noopener">{e(s.get('robotsUrl') or d + '/robots.txt')}</a>. Only groups that apply to AI crawlers or to all bots are shown.</p>{groups}
<p class="muted">robots.txt is a request, not a wall: a site can also block AI bots at its firewall or CDN, which this index does not test. Allowed here means the robots.txt file does not disallow the bot's access to the homepage.</p>"""
    title = f'Does {d} block GPTBot? AI crawler rules for {d}'
    desc = f'{d} robots.txt check: {"blocks" if gpt == "blocked" else "allows"} GPTBot, blocks {len(blocked)} of {len(s["bots"])} AI crawlers (ClaudeBot, PerplexityBot, Google-Extended, CCBot...). llms.txt: {llms}. Updated weekly.'
    return page(path=site_path(d), title=title, description=desc, body=body, updated=updated)


def render_bot(token: str, vendor: str, product: str, sites: list[dict[str, Any]], updated: str) -> str:
    blocking = [s for s in sites if any(b['bot'] == token and b['status'] == 'blocked' for b in s['bots'])]
    share = len(blocking) / len(sites) if sites else 0
    rows = ''.join(f'<tr><td>#{s["rank"]:,}</td><td><a href="{href(site_path(s["domain"]))}">{e(s["domain"])}</a></td></tr>' for s in blocking)
    body = f"""<p class="muted"><a href="{href('/ai-crawlers/')}">AI crawler index</a> › {e(token)}</p>
<h1>Which websites block {e(token)}?</h1>
<p><b>{len(blocking):,} of the top {len(sites):,} websites ({pct(share)})</b> block {e(token)} ({e(vendor)}: {e(product)}) in their robots.txt. Updated {e(updated)}.</p>
<p>To block {e(token)} on your own site, add this to robots.txt:</p><pre>User-agent: {e(token)}
Disallow: /</pre>
{tool_cta('geo', f'Check whether {token} can reach your site, including firewall blocks')}
<div class="table-wrap"><table><tr><th>Rank</th><th>Website blocking {e(token)}</th></tr>{rows}</table></div>"""
    return page(path=bot_path(token), title=f'Which websites block {token}? {len(blocking):,} of the top {len(sites):,} sites',
                description=f'{pct(share)} of the top {len(sites):,} websites block {token} ({vendor}) in robots.txt. Full list, how to block it, updated weekly.',
                body=body, updated=updated)


def render_crawler_home(sites: list[dict[str, Any]], bots: list[tuple[str, str, str]], updated: str) -> str:
    n = len(sites)
    stats = []
    for token, vendor, product in bots:
        k = sum(1 for s in sites if any(b['bot'] == token and b['status'] == 'blocked' for b in s['bots']))
        stats.append((token, vendor, k))
    stats.sort(key=lambda x: -x[2])
    stat_rows = ''.join(
        f'<tr><td><a href="{href(bot_path(t))}">{e(t)}</a></td><td>{e(v)}</td><td>{k:,}</td><td>{pct(k / n if n else 0)}{bar(k / n if n else 0)}</td></tr>' for t, v, k in stats
    )
    llms = sum(1 for s in sites if s['llmsTxt'])
    any_block = sum(1 for s in sites if any(b['status'] == 'blocked' for b in s['bots']))
    head = ''.join(f'<th>{e(b)}</th>' for b in HEADLINE_BOTS[:5])
    site_rows = ''.join(
        f'<tr><td>#{s["rank"]:,}</td><td><a href="{href(site_path(s["domain"]))}">{e(s["domain"])}</a></td>'
        + ''.join(f'<td>{"✗" if any(b["bot"] == t and b["status"] == "blocked" for b in s["bots"]) else "✓"}</td>' for t in HEADLINE_BOTS[:5])
        + f'<td>{"✓" if s["llmsTxt"] else ""}</td></tr>'
        for s in sites
    )
    body = f"""<h1>AI crawler index: which websites block GPTBot, ClaudeBot and other AI bots?</h1>
<p>Every week we read the robots.txt and llms.txt files of the top {n:,} websites (Majestic Million ranking) and record which AI crawlers each one blocks. Updated {e(updated)}.</p>
<div class="kpis"><div class="kpi"><small>Websites checked</small><b>{n:,}</b></div><div class="kpi"><small>Block at least one AI bot</small><b>{pct(any_block / n if n else 0)}</b></div>
<div class="kpi"><small>Have an llms.txt</small><b>{pct(llms / n if n else 0)}</b></div></div>
<h2>Most blocked AI crawlers</h2><div class="table-wrap"><table><tr><th>Crawler</th><th>Company</th><th>Sites blocking</th><th>Share</th></tr>{stat_rows}</table></div>
{tool_cta('geo', 'Check any website, including firewall and CDN blocks')}
<h2>All websites</h2><p class="muted">✗ = blocked in robots.txt, ✓ = allowed. Click a site for every crawler and the exact robots.txt rules.</p>
<div class="table-wrap"><table><tr><th>Rank</th><th>Website</th>{head}<th>llms.txt</th></tr>{site_rows}</table></div>"""
    return page(path='/ai-crawlers/', title=f'AI crawler index: which of the top {n:,} websites block GPTBot, ClaudeBot and others',
                description=f'Weekly robots.txt check of the top {n:,} websites: {pct(any_block / n if n else 0)} block at least one AI crawler. GPTBot, ClaudeBot, PerplexityBot, Google-Extended, CCBot and llms.txt adoption.',
                body=body, updated=updated)


def render_home(n_companies: int, n_jobs: int, n_sites: int, updated: str) -> str:
    body = f"""<h1>Company Signals: free, weekly-updated data about companies and websites</h1>
<p>Two open indexes built from public data, rebuilt every week.</p>
<div class="kpis"><div class="kpi"><small>Career sites tracked</small><b>{n_companies:,}</b></div><div class="kpi"><small>Open jobs counted</small><b>{n_jobs:,}</b></div>
<div class="kpi"><small>Websites checked for AI bots</small><b>{n_sites:,}</b></div></div>
<h2><a href="{href('/ats/')}">Which ATS does a company use?</a></h2><p>The applicant tracking system (Greenhouse, Lever, Ashby, Workable, SmartRecruiters, Recruitee, Personio) behind {n_companies:,} company career sites, with open jobs, departments and locations.</p>
<h2><a href="{href('/ai-crawlers/')}">AI crawler index</a></h2><p>Which of the top {n_sites:,} websites block GPTBot, ClaudeBot, PerplexityBot, Google-Extended and 20 more AI crawlers, and which publish an llms.txt.</p>
<h2>Tools behind this data</h2><p>The same data, on demand and for any company or website, from these tools on Apify:</p>{tools_grid()}"""
    return page(path='/', title='Company Signals: which ATS a company uses, and which sites block AI crawlers',
                description=f'Free weekly data: the ATS behind {n_companies:,} career sites with open job counts, and AI crawler rules of the top {n_sites:,} websites.',
                body=body, updated=updated)


def render_about(updated: str) -> str:
    body = f"""<h1>About Company Signals</h1>
<h2>Method</h2><ul>
<li><b>Which ATS:</b> a directory of public job boards found in the Common Crawl index and verified against each ATS's public job-board API. Every week the largest boards are read again through those public APIs (the same feeds the companies' own career pages use). Only boards with open jobs get a page.</li>
<li><b>AI crawler index:</b> the top sites of the <a href="https://majestic.com/reports/majestic-million">Majestic Million</a> (CC BY 3.0; the <a href="https://tranco-list.eu/">Tranco list</a> when Majestic is unavailable), minus CDNs, API hosts and adult sites. For each we read <code>/robots.txt</code> and <code>/llms.txt</code> and apply standard robots.txt matching for every AI crawler listed on its vendor's official documentation page.</li></ul>
<h2>Our crawler</h2><p>Requests are sent with the user agent <code>CompanySignalsBot/1.0</code>, at most two at a time per website, and only for <code>robots.txt</code>, <code>llms.txt</code> and public job-board APIs. No page content is copied.</p>
<h2>Corrections and removal</h2><p>Open an issue on <a href="https://github.com/templateus2006/company-signals/issues">GitHub</a> and we will fix or remove an entry.</p>
<h2>Tools</h2>{tools_grid()}"""
    return page(path='/about/', title='About Company Signals: method, crawler and contact', description='How Company Signals collects ATS and AI crawler data, the crawler it uses and how to request corrections.',
                body=body, updated=updated)
