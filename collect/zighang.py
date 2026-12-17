
import html
import json
import re
import time
import xml.etree.ElementTree as ET
from datetime import date, timedelta
import deadline as dl
from common import Posting
from collect.http import AdapterError
INDEX_URL = 'https://zighang.com/seo/sitemap/sitemap-index.xml'
_LDJSON = re.compile('<script[^>]*type=["\\\']application/ld\\+json["\\\'][^>]*>(.*?)</script>', re.S | re.I)
_TAG = re.compile('<[^>]+>')
_DEPTH_TWOS = re.compile('depthTwos\\\\"\\s*:\\s*\\[(.*?)\\]', re.S)
MIN_SAMPLE = 20

def _default_get():
    from collect.http import get
    return get

def _entries(xml_text: str, tag: str) -> list[tuple[str, str]]:
    out = []
    for el in ET.fromstring(xml_text.encode('utf-8')).iter():
        if el.tag.rsplit('}', 1)[-1] != tag:
            continue
        loc = lastmod = ''
        for c in el:
            name = c.tag.rsplit('}', 1)[-1]
            if name == 'loc':
                loc = (c.text or '').strip()
            elif name == 'lastmod':
                lastmod = (c.text or '').strip()[:10]
        if loc:
            out.append((loc, lastmod))
    return out

def new_urls(cfg, seen_urls, http_get, today, sleep=time.sleep):
    http_get = http_get or _default_get()
    yesterday = (date.fromisoformat(today) - timedelta(days=1)).isoformat()
    wanted = {today, yesterday}
    delay = cfg['zighang']['delay_sec']
    index = http_get(INDEX_URL, cfg)
    subs = [loc for loc, lm in _entries(index, 'sitemap') if lm >= yesterday and 'sitemap-recruitment-' in loc]
    found, dup = ([], set())
    for sub in subs:
        sleep(delay)
        for loc, lm in _entries(http_get(sub, cfg), 'url'):
            if '/recruitment/' not in loc:
                continue
            if lm in wanted and loc not in seen_urls and (loc not in dup):
                dup.add(loc)
                found.append(loc)
    cap = cfg['zighang']['max_pages']
    return (found[:cap], len(found))

def _find_jobposting(node):
    if isinstance(node, list):
        for n in node:
            r = _find_jobposting(n)
            if r:
                return r
    elif isinstance(node, dict):
        t = node.get('@type')
        if t == 'JobPosting' or (isinstance(t, list) and 'JobPosting' in t):
            return node
        return _find_jobposting(node.get('@graph'))
    return None

def parse_jobposting(html_text, url):
    for m in _LDJSON.finditer(html_text or ''):
        try:
            data = json.loads(m.group(1))
        except ValueError:
            continue
        jp = _find_jobposting(data)
        if not jp:
            continue
        org = jp.get('hiringOrganization') or {}
        addr = jp.get('jobLocation') or {}
        if isinstance(addr, list):
            addr = addr[0] if addr else {}
        addr = addr.get('address') or {} if isinstance(addr, dict) else {}
        emp = jp.get('employmentType') or ''
        if isinstance(emp, list):
            emp = ','.join(map(str, emp))
        body = html.unescape(_TAG.sub(' ', jp.get('description') or ''))
        body = re.sub('\\s+', ' ', body).strip()
        title = jp.get('title') or ''
        posted = (jp.get('datePosted') or '')[:10] or None
        return Posting(source='zighang', source_id=url.rstrip('/').rsplit('/', 1)[-1], url=url, company=(org.get('name') if isinstance(org, dict) else str(org)) or '', title=title, body=body, posted_at=posted, deadline=dl.best([(jp.get('validThrough'), 'field'), (title, 'title'), (body, 'body')], posted), employment_raw=emp, region=addr.get('addressRegion') or '' if isinstance(addr, dict) else '', origin_url=None)
    return None

def parse_depth_twos(html_text) -> list[str]:
    m = _DEPTH_TWOS.search(html_text or '')
    if not m:
        return []
    return [v.replace('\\"', '"') for v in re.findall('\\\\"(.*?)\\\\"', m.group(1))]

def fetch(cfg, seen_urls, http_get, sleep=time.sleep, today=None):
    try:
        return _fetch(cfg, seen_urls, http_get, sleep, today)
    except AdapterError as e:
        raise AdapterError('zighang', e.msg) from e

def _fetch(cfg, seen_urls, http_get, sleep, today):
    from common import today as _today
    http_get = http_get or _default_get()
    urls, total = new_urls(cfg, seen_urls, http_get, today or _today(), sleep)
    delay = cfg['zighang']['delay_sec']
    allow = set(cfg['zighang'].get('depth_twos_allow') or [])
    postings, missing, errors, skipped = ([], [], 0, 0)
    for url in urls:
        sleep(delay)
        try:
            page = http_get(url, cfg)
        except AdapterError:
            errors += 1
            continue
        p = parse_jobposting(page, url)
        if p:
            dts = parse_depth_twos(page) if allow else []
            if dts and (not allow.intersection(dts)):
                missing.append(url)
                skipped += 1
                continue
            postings.append(p)
        else:
            missing.append(url)
    if len(urls) >= MIN_SAMPLE and ((len(missing) - skipped) / len(urls) > 0.5 or errors / len(urls) > 0.5):
        raise AdapterError('zighang', '구조 변경 의심')
    return (postings, total - len(urls), missing, skipped)
