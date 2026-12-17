
import re
from collect import http, univ
from collect.http import AdapterError
from common import parse_deadline
SOURCE = 'korea'
BASE = 'https://job.korea.ac.kr'
WIDGET_URL = f'{BASE}/ptfol/main/htmlAdd/0025/index.do'
VIEW_URL = f'{BASE}/ptfol/ncEm/job/rcrt/rcrt/view.do?dataSeq={{id}}'
MARK = 'rcrt_wrap'
_S = re.S | re.I
_CONT = re.compile('<div class="rcrt_cont">(.*?)(?=<div class="rcrt_cont">|\\Z)', _S)
_LABEL = re.compile('<span class="rcrt_label">(.*?)</span>', _S)
_ITEM = re.compile('<a href="[^"]*view\\.do\\?dataSeq=(\\d+)"[^>]*>\\s*<p class="tit">\\s*<span class="comp_name">(.*?)</span>(.*?)</p>\\s*(?:<span class="date">(.*?)</span>)?', _S)

def parse_list(page: str) -> list:
    out, ids = ([], set())
    for cont in _CONT.findall(univ.strip_comments(page)):
        lab = _LABEL.search(cont)
        category = univ.text(lab.group(1)) if lab else ''
        for seq, comp, title, posted in _ITEM.findall(cont):
            if seq in ids:
                continue
            ids.add(seq)
            title = univ.text(title)
            posted_iso = parse_deadline(univ.text(posted))
            out.append({'id': seq, 'company': univ.text(comp), 'title': title, 'category': category, 'posted': posted_iso, 'deadline': univ.parse_deadline('', posted_iso, title), 'href': VIEW_URL.format(id=seq)})
    return out

def fetch(cfg, seen_ids, http_get=http.get, http_post=http.post):
    try:
        page = http_post(WIDGET_URL, cfg)
        univ.guard(SOURCE, page, MARK)
        return univ.select(SOURCE, parse_list(page), cfg, seen_ids)
    except AdapterError as e:
        raise AdapterError(SOURCE, e.msg) from e
