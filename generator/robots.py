"""robots.txt parsing and per-user-agent evaluation (RFC 9309 semantics).

- A crawler obeys the group(s) whose `user-agent` line equals its product token (case-insensitive); groups
  with the same token are merged. If none matches, the `*` group applies; if there is no `*` group either,
  everything is allowed.
- Within a group the most specific (longest) matching rule wins; on a tie `allow` wins.
- `*` matches any sequence of characters and a trailing `$` anchors the end of the URL path.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any
from urllib.parse import quote, unquote, urlsplit

from .bots import PURPOSE_LABELS, ROBOTS_BOTS, Bot


@dataclass
class Rule:
    allow: bool
    path: str

    _regex: re.Pattern[str] | None = field(default=None, repr=False, compare=False)

    def matches(self, path: str) -> bool:
        if self._regex is None:
            self._regex = _compile(self.path)
        return self._regex.match(path) is not None


@dataclass
class Group:
    agents: list[str]
    rules: list[Rule] = field(default_factory=list)


@dataclass
class Robots:
    groups: list[Group] = field(default_factory=list)
    sitemaps: list[str] = field(default_factory=list)
    content_signals: list[dict[str, str]] = field(default_factory=list)
    allow_all: bool = False  # robots.txt missing (4xx): everything allowed
    disallow_all: bool = False  # robots.txt unreachable (5xx): crawlers treat the site as fully disallowed

    def group_for(self, token: str, fallbacks: tuple[str, ...] = ()) -> tuple[str | None, list[Rule]]:
        """Return (matched user-agent, merged rules) for a crawler product token. `fallbacks` are tokens whose groups
        the crawler follows when it isn't named itself (Applebot follows Googlebot rules), checked before `*`."""
        for t in (token, *fallbacks):
            specific = [g for g in self.groups if any(a.lower() == t.lower() for a in g.agents)]
            if specific:
                return t, [r for g in specific for r in g.rules]
        star = [g for g in self.groups if '*' in g.agents]
        if star:
            return '*', [r for g in star for r in g.rules]
        return None, []

    def is_allowed(self, token: str, url_or_path: str, fallbacks: tuple[str, ...] = ()) -> bool:
        if self.disallow_all:
            return False
        if self.allow_all:
            return True
        _, rules = self.group_for(token, fallbacks)
        return evaluate(rules, _path_of(url_or_path))


def _path_of(url_or_path: str) -> str:
    parts = urlsplit(url_or_path)
    path = parts.path or '/'
    if parts.query:
        path += '?' + parts.query
    return _normalize(path)


def _normalize(path: str) -> str:
    # Compare paths percent-encoded consistently (RFC 9309 section 2.2.2).
    return quote(unquote(path), safe="/?=&*$;:@!,'()~+-._%")


def _compile(pattern: str) -> re.Pattern[str]:
    pattern = _normalize(pattern)
    anchored = pattern.endswith('$')
    if anchored:
        pattern = pattern[:-1]
    regex = '.*'.join(re.escape(part) for part in pattern.split('*'))
    return re.compile(regex + ('$' if anchored else ''))


def evaluate(rules: list[Rule], path: str) -> bool:
    best: Rule | None = None
    for rule in rules:
        if not rule.path:
            continue  # "Disallow:" with no value allows everything
        if rule.matches(path):
            if (
                best is None
                or len(rule.path) > len(best.path)
                or (len(rule.path) == len(best.path) and rule.allow and not best.allow)
            ):
                best = rule
    return True if best is None else best.allow


def parse(text: str) -> Robots:
    robots = Robots()
    current: Group | None = None
    last_was_agent = False
    text = text.lstrip('\ufeff')  # a UTF-8 byte order mark would otherwise hide the first "User-agent" line
    for raw in text.splitlines():
        line = raw.split('#', 1)[0].strip()
        if not line or ':' not in line:
            continue
        key, value = (s.strip() for s in line.split(':', 1))
        key = key.lower().replace('_', '-')
        if key in ('user-agent', 'useragent'):
            agent = value.split('/')[0].strip() or '*'
            if current is None or not last_was_agent:
                current = Group(agents=[])
                robots.groups.append(current)
            current.agents.append(agent)
            last_was_agent = True
            continue
        if key in ('allow', 'disallow') and current is not None:
            current.rules.append(Rule(allow=key == 'allow', path=value))
        elif key == 'sitemap' and value:
            # "Sitemap:" is split on the first colon, so re-join the URL scheme.
            url = line.split(':', 1)[1].strip()
            if url not in robots.sitemaps:
                robots.sitemaps.append(url)
        elif key == 'content-signal' and value:
            signals = {}
            for pair in value.split(','):
                if '=' in pair:
                    k, v = pair.split('=', 1)
                    signals[k.strip().lower()] = v.strip().lower()
            if signals:
                robots.content_signals.append(signals)
        last_was_agent = False
    return robots


def _status_for(robots: Robots, bot: Bot, key_urls: list[str]) -> dict[str, Any]:
    fb = bot.robots_fallback
    matched, rules = robots.group_for(bot.token, fb)
    blocked_urls = [u for u in key_urls if not robots.is_allowed(bot.token, u, fb)]
    if robots.disallow_all or not robots.is_allowed(bot.token, '/', fb):
        status = 'blocked'
    elif blocked_urls:
        status = 'partially-blocked'  # homepage allowed, but some of the site's key pages are not
    else:
        status = 'allowed'
    return {
        'bot': bot.token,
        'vendor': bot.vendor,
        'purpose': bot.purpose,
        'product': bot.product,
        'status': status,
        'matchedGroup': matched,
        'explicitlyListed': matched is not None and matched.lower() == bot.token.lower(),
        'disallowRules': len([r for r in rules if not r.allow and r.path]),
        'blockedKeyPages': blocked_urls[:10],
    }


def bot_access(robots: Robots, key_urls: list[str] | None = None) -> list[dict[str, Any]]:
    """Robots.txt verdict for every known AI bot that reads robots.txt.

    `blocked` = the homepage is disallowed; `partially-blocked` = the homepage is allowed but at least one of
    `key_urls` (the site's important pages) is disallowed; `allowed` = otherwise. Disallowing utility paths such as
    /admin or /api is normal and doesn't count against the site.
    """
    return [_status_for(robots, b, key_urls or []) for b in ROBOTS_BOTS]


def summarize_access(rows: list[dict[str, Any]]) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for purpose, label in PURPOSE_LABELS.items():
        group = [r for r in rows if r['purpose'] == purpose]
        out[purpose] = {
            'label': label,
            'allowed': [r['bot'] for r in group if r['status'] == 'allowed'],
            'partiallyBlocked': [r['bot'] for r in group if r['status'] == 'partially-blocked'],
            'blocked': [r['bot'] for r in group if r['status'] == 'blocked'],
        }
    return out
