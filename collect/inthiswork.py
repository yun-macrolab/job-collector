
import html
import json
import re
from typing import Optional
import deadline as dl
from common import Posting
from collect import http
from collect.http import AdapterError
SOURCE = 'inthiswork'
API = 'https://inthiswork.com/wp-json/wp/v2/posts'
CLOSE_ON_HIRE_TAG = 191700261
CLOSE_ON_HIRE_NAME = '채용시마감'
_TAG = re.compile('<[^>]+>')
_WS = re.compile('[ \\t\\r\\f\\v\\u3000\\xa0]+')
_HREF = re.compile('href="(https?://[^"]+)"')

def _clean(content_html: str) -> str:
    text = re.sub('<br\\s*/?>|</p>|</li>|</h\\d>', '\n', content_html)
    text = _TAG.sub('', text)
    text = html.unescape(text).replace('\u200b', '')
    lines = (_WS.sub(' ', ln).strip() for ln in text.split('\n'))
    return re.sub('\\n{2,}', '\n', '\n'.join(lines)).strip()

def _split_title(raw: str):
    title = html.unescape(raw).strip()
    for sep in ('｜', '|'):
        if sep in title:
            company, rest = title.split(sep, 1)
            if company.strip() and rest.strip():
                return (company.strip(), rest.strip())
    return ('', title)

def _origin(content_html: str) -> Optional[str]:
    for url in _HREF.findall(content_html):
        url = html.unescape(url)
        if 'inthiswork.com' not in url:
            return url
    return None

def _deadline(body: str, title: str='', posted: Optional[str]=None) -> Optional[str]:
    return dl.best([(title, 'title'), (body, 'body')], posted)

def _tag_names(item: dict) -> list:
    names = []
    for group in item.get('_embedded', {}).get('wp:term', []):
        names += [t.get('name', '') for t in group]
    return names

def parse_posts(raw_json: str) -> list:
    try:
        return _parse_posts(raw_json)
    except AdapterError:
        raise
    except (ValueError, KeyError, TypeError, AttributeError) as e:
        raise AdapterError(SOURCE, f'파싱 실패 {type(e).__name__}: {e}') from e

def _parse_posts(raw_json: str) -> list:
    data = json.loads(raw_json)
    if not isinstance(data, list):
        raise AdapterError(SOURCE, f'예상치 못한 응답: {str(data)[:100]}')
    out = []
    for it in data:
        content_html = it.get('content', {}).get('rendered', '')
        body = _clean(content_html)
        company, title = _split_title(it.get('title', {}).get('rendered', ''))
        on_hire = CLOSE_ON_HIRE_TAG in it.get('tags', []) or any((CLOSE_ON_HIRE_NAME in n for n in _tag_names(it)))
        out.append(Posting(source=SOURCE, source_id=str(it['id']), url=it.get('link', ''), company=company, title=title, body=body, posted_at=it.get('date'), deadline=_deadline(body, title, it.get('date')) or (dl.ON_HIRE if on_hire else None), employment_raw='', region='', origin_url=_origin(content_html)))
    return out

def fetch(cfg: dict, since: Optional[str], http_get=http.get) -> list:
    c = cfg['inthiswork']
    url = f"{API}?categories={c['category']}&tags={c['tag']}&per_page=50&_fields=id,date,link,title,tags,content"
    try:
        raw = http_get(url, cfg)
    except AdapterError as e:
        raise AdapterError(SOURCE, e.msg) from e
    except Exception as e:
        raise AdapterError(SOURCE, f'{type(e).__name__}: {e}') from e
    posts = parse_posts(raw)
    if since:
        posts = [p for p in posts if (p.posted_at or '')[:10] >= since[:10]]
    return posts
