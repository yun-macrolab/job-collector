
import re
from collect import http, univ
from collect.http import AdapterError
SOURCE = 'yonsei'
BASE = 'https://career.yonsei.ac.kr'
INFO_URL = f'{BASE}/htmlAdd/nonMainInfo.do?infoType=job'
VIEW_URL = f'{BASE}/ptfol/career/program/rcrt/totRec/findCampRcrtInfo.do?rcrtSeq={{id}}'
MARK = 'swiper-wrapper'
_S = re.S | re.I
_ITEM = re.compile('<a href="[^"]*findCampRcrtInfo\\.do\\?rcrtSeq=(\\d+)"[^>]*>(.*?)</a>', _S)
_H3 = re.compile('<h3[^>]*>(.*?)</h3>', _S)
_P = re.compile('<p[^>]*>(.*?)</p>', _S)
_CAT = re.compile('\\[([^\\]]+)\\]\\s*(.*)', _S)

def parse_list(page: str) -> list:
    out, ids = ([], set())
    for seq, inner in _ITEM.findall(univ.strip_comments(page)):
        h3 = _H3.search(inner)
        if not h3 or seq in ids:
            continue
        ids.add(seq)
        company, title = univ.split_company(univ.text(h3.group(1)))
        p = _P.search(inner)
        line = univ.text(p.group(1)) if p else ''
        m = _CAT.match(line)
        category, dl_raw = (m.group(1).strip(), m.group(2).strip()) if m else ('', line)
        out.append({'id': seq, 'company': company, 'title': title, 'category': category, 'deadline': univ.parse_deadline(dl_raw, None, title), 'deadline_raw': dl_raw, 'employment': category.split('/', 1)[1] if '/' in category else '', 'href': VIEW_URL.format(id=seq)})
    return out

def fetch(cfg, seen_ids, http_get=http.get, http_post=None):
    try:
        page = http_get(INFO_URL, cfg)
        univ.guard(SOURCE, page, MARK)
        return univ.select(SOURCE, parse_list(page), cfg, seen_ids)
    except AdapterError as e:
        raise AdapterError(SOURCE, e.msg) from e
