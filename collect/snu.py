
import re
from collect import http, univ
from collect.http import AdapterError
SOURCE = 'snu'
BASE = 'https://career.snu.ac.kr'
PAGE_URL = f'{BASE}/student'
MARK = 'id="noti1"'
TABS = {'noti1': '공개채용', 'noti2': '추천채용', 'noti3': '인턴십'}
_S = re.S | re.I
_TAB = re.compile('<div class="cont tab_cont" id="(noti\\d)"[^>]*>(.*?)(?=<div class="cont tab_cont" id=|\\Z)', _S)
_LI = re.compile('<li class="swiper-slide">(.*?)</li>', _S)
_COL = re.compile('<span class="(col0\\d)">(.*?)</span>', _S)
_A = re.compile('<a href="([^"]*/view\\?[^"]*\\bid=(\\d+)[^"]*)"[^>]*class="tit"[^>]*>(.*?)</a>', _S)
_DATE = re.compile('<span class="date">(.*?)</span>', _S)

def parse_list(page: str) -> list:
    out, ids = ([], set())
    for tab_id, tab in _TAB.findall(univ.strip_comments(page)):
        if tab_id not in TABS:
            continue
        for li in _LI.findall(tab):
            a = _A.search(li)
            if not a:
                continue
            href, sid, raw_title = a.groups()
            if sid in ids:
                continue
            ids.add(sid)
            cols = {k: univ.text(v) for k, v in _COL.findall(li)}
            company, title = univ.split_company(univ.text(raw_title))
            d = _DATE.search(li)
            dl_raw = univ.text(d.group(1)) if d else ''
            labels = [TABS[tab_id]] + [cols[k] for k in ('col01', 'col02', 'col03') if cols.get(k)]
            out.append({'id': sid, 'company': company, 'title': title, 'category': ' · '.join(labels), 'deadline': univ.parse_deadline(dl_raw, None, title), 'deadline_raw': dl_raw, 'employment': cols.get('col02', ''), 'region': cols.get('col03', ''), 'href': BASE + univ.text(href) if href.startswith('/') else univ.text(href)})
    return out

def fetch(cfg, seen_ids, http_get=http.get, http_post=None):
    try:
        page = http_get(PAGE_URL, cfg)
        univ.guard(SOURCE, page, MARK)
        return univ.select(SOURCE, parse_list(page), cfg, seen_ids)
    except AdapterError as e:
        raise AdapterError(SOURCE, e.msg) from e
