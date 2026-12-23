"""Tell Bing, Yandex and other IndexNow engines which pages changed: python -m generator.indexnow site/urls.txt"""

from __future__ import annotations

import json
import sys
import urllib.error
import urllib.request
from pathlib import Path
from urllib.parse import urlparse

from .http import SITE_URL

STATIC = Path(__file__).resolve().parent.parent / 'static'


def main(urls_file: str) -> int:
    keys = [p for p in STATIC.glob('*.txt') if len(p.stem) == 32]
    if not keys:
        print('No IndexNow key file in static/')
        return 1
    key = keys[0].stem
    urls = [u for u in Path(urls_file).read_text(encoding='utf-8').split() if u.startswith(SITE_URL)][:10_000]
    body = json.dumps({
        'host': urlparse(SITE_URL).netloc,
        'key': key,
        'keyLocation': f'{SITE_URL}/{key}.txt',
        'urlList': urls,
    }).encode()
    req = urllib.request.Request('https://api.indexnow.org/indexnow', data=body, method='POST',
                                 headers={'Content-Type': 'application/json; charset=utf-8'})
    try:
        with urllib.request.urlopen(req, timeout=60) as resp:
            print(f'IndexNow: HTTP {resp.status} for {len(urls)} URLs')
    except urllib.error.HTTPError as exc:
        print(f'IndexNow: HTTP {exc.code} {exc.read()[:300]!r}')
        return 0 if exc.code in (202, 429) else 1
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1] if len(sys.argv) > 1 else 'site/urls.txt'))
