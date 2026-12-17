
import html
import re
import time
from typing import Optional
import deadline as dl
from common import Posting
from collect.http import AdapterError
SOURCE = 'kofia'
BASE = 'https://www.kofia.or.kr'
LIST_URL = f'{BASE}/brd/m_96/list.do'
VIEW_URL = f'{BASE}/brd/m_96/view.do?seq={{seq}}'
MAINTENANCE_MARK = '서비스 중단 안내'
BOARD_MARK = '회원사명'
PARSER_IMPLEMENTED = True
_S = re.S | re.I
_TBODY = re.compile('<tbody[^>]*>(.*?)</tbody>', _S)
_TR = re.compile('<tr[^>]*>(.*?)</tr>', _S)
_TD = re.compile('<td[^>]*>(.*?)</td>', _S)
_SEQ = re.compile('view\\.do\\?seq=(\\d+)')
_DATE = re.compile('\\d{4}-\\d{2}-\\d{2}')
_TAG = re.compile('<[^>]+>')
_WS = re.compile('[ \\t\\r\\f\\v\u3000\\xa0]+')
_FIELD = re.compile('<th[^>]*>(.*?)</th>\\s*<td[^>]*>(.*?)</td>', _S)
_HREF = re.compile('href="([^"]+)"', _S)
_WRITE = re.compile('<div[^>]*id="write"[^>]*>', _S)
_EMAIL = re.compile('[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\\.[A-Za-z]{2,}')
EMAIL_MASK = '(메일 주소 생략)'

def _text(fragment: str) -> str:
    t = re.sub('<br\\s*/?>|</p>|</li>|</div>|</h\\d>|</tr>', '\n', fragment, flags=re.I)
    t = html.unescape(_TAG.sub('', t)).replace('\u200b', '')
    lines = (_WS.sub(' ', ln).strip() for ln in t.split('\n'))
    return re.sub('\\n{2,}', '\n', '\n'.join(lines)).strip()

def _one_line(fragment: str) -> str:
    return ' '.join(_text(fragment).split())

def parse_list(html_text):
    out, ids = ([], set())
    for tbody in _TBODY.findall(html_text or ''):
        for tr in _TR.findall(tbody):
            cells = _TD.findall(tr)
            idx = next((i for i, c in enumerate(cells) if _SEQ.search(c)), None)
            if idx is None:
                continue
            seq = _SEQ.search(cells[idx]).group(1)
            if seq in ids:
                continue
            ids.add(seq)
            date = next((m.group(0) for c in cells[idx + 1:] for m in [_DATE.search(_TAG.sub('', c))] if m), None)
            out.append({'id': seq, 'title': _one_line(cells[idx]), 'date': date, 'href': VIEW_URL.format(seq=seq), 'company': _one_line(cells[idx - 1]) if idx >= 2 else ''})
    return out

def _deadline(period: str, ref=None) -> Optional[str]:
    if '~' not in period:
        return None
    got = dl.parse(period, ref, 'field')
    return got if dl.date_part(got) else None

def _strip_company(title: str, company: str) -> str:
    m = re.match('\\s*\\[([^\\]]+)\\]\\s*(.+)', title)
    if m and company and (m.group(1).replace(' ', '') == company.replace(' ', '')):
        return m.group(2).strip()
    return title.strip()

def parse_detail(html_text, row) -> Optional[Posting]:
    html_text = html_text or ''
    w = _WRITE.search(html_text)
    head = html_text[:w.start()] if w else html_text
    fields = {_one_line(k): v for k, v in _FIELD.findall(head)}
    if '제목' not in fields:
        return None
    body = ''
    if w:
        end = html_text.find('<div id="confirm1"', w.end())
        body = _text(html_text[w.end():end if end > 0 else len(html_text)])
    body = _EMAIL.sub(EMAIL_MASK, body)
    company = _one_line(fields.get('회원사명', '')) or row.get('company', '')
    posted = _DATE.search(_one_line(fields.get('등록일', '')))
    posted_at = posted.group(0) if posted else row.get('date')
    title = _strip_company(_one_line(fields['제목']), company)
    period = _one_line(fields.get('접수기간', ''))
    deadline = _deadline(period, posted_at) or dl.best([(period, 'field'), (title, 'title'), (body, 'body')], posted_at)
    site = _HREF.search(fields.get('사이트바로가기', ''))
    origin = html.unescape(site.group(1)).strip() if site else None
    if origin and (not re.match('https?://', origin)):
        origin = 'http://' + origin
    return Posting(source=SOURCE, source_id=row['id'], url=row['href'], company=company, title=title, body=body, posted_at=posted_at, deadline=deadline, employment_raw='', region='', origin_url=origin or None)

def fetch(cfg, seen_ids, http_get, sleep=time.sleep):
    try:
        return _fetch(cfg, seen_ids, http_get, sleep)
    except AdapterError as e:
        raise AdapterError(SOURCE, e.msg) from e

def _check_page(page_html):
    if MAINTENANCE_MARK in page_html:
        raise AdapterError(SOURCE, '점검 중')
    if not PARSER_IMPLEMENTED:
        raise AdapterError(SOURCE, '파서 미구현')
    if BOARD_MARK not in page_html:
        raise AdapterError(SOURCE, '구조 변경 의심')

def _fetch(cfg, seen_ids, http_get, sleep):
    c = cfg.get('kofia') or {}
    max_pages = max(1, int(c.get('max_list_pages', 2)))
    delay = float(c.get('delay_sec', 1.0))
    seen = set(seen_ids or ())
    rows, requested = ([], 0)
    for page in range(1, max_pages + 1):
        if requested:
            sleep(delay)
        page_html = http_get(LIST_URL if page == 1 else f'{LIST_URL}?page={page}', cfg)
        requested += 1
        _check_page(page_html)
        page_rows = parse_list(page_html)
        new = [r for r in page_rows if f"{SOURCE}:{r['id']}" not in seen and r['id'] not in {x['id'] for x in rows}]
        rows += new
        if not page_rows or len(new) < len(page_rows):
            break
    postings, failed = ([], 0)
    for row in rows:
        sleep(delay)
        try:
            p = parse_detail(http_get(row['href'], cfg), row)
        except AdapterError:
            p = None
        if p is None:
            failed += 1
            continue
        postings.append(p)
    if rows and (not postings) and (len(rows) >= 3):
        raise AdapterError(SOURCE, '상세 읽기 모두 실패')
    return postings
