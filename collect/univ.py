
import html
import re
from typing import Optional
import deadline as dl
import dedup
from common import Posting
from score import _hit
EMAIL_MASK = '(메일 주소 생략)'
_EMAIL = re.compile('[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\\.[A-Za-z]{2,}')
_TAG = re.compile('<[^>]+>')
_COMMENT = re.compile('<!--.*?-->', re.S)

def text(fragment: str) -> str:
    return ' '.join(html.unescape(_TAG.sub(' ', fragment or '')).replace('\u200b', '').split())

def strip_comments(page: str) -> str:
    return _COMMENT.sub('', page or '')

def split_company(title: str):
    return dedup.company_from_title(title)

def parse_deadline(raw: str, ref: Optional[str], title: str='') -> Optional[str]:
    return dl.best([(raw, 'field'), (title, 'title')], ref)

def job_filter_terms(cfg: dict):
    uf = cfg.get('univ_filter') or {}
    kw = cfg.get('keywords') or {}
    include = list(uf.get('include') or [])
    if not include:
        for group in ('industry', 'role'):
            for kws in (kw.get(group) or {}).values():
                include += kws
    exclude = list(uf.get('exclude') or kw.get('exclude') or [])
    return (list(dict.fromkeys(include)), list(dict.fromkeys(exclude)))

def job_match(fields, include, exclude) -> bool:
    texts = [f for f in fields if f]
    if any((_hit(t, k) for t in texts for k in exclude)):
        return False
    return any((_hit(t, k) for t in texts for k in include))

def to_posting(source: str, row: dict) -> Posting:
    body = '\n'.join((x for x in (f"분류: {row['category']}" if row.get('category') else '', f"제목: {row['title']}", f"마감: {row['deadline_raw']}" if row.get('deadline_raw') else '', '(상세는 학교 로그인 전용, 목록 정보만)') if x))
    return Posting(source=source, source_id=row['id'], url=row['href'], company=row.get('company', ''), title=row['title'], body=_EMAIL.sub(EMAIL_MASK, body), posted_at=row.get('posted'), deadline=row.get('deadline'), employment_raw=row.get('employment', ''), region=row.get('region', ''), origin_url=None)

def select(source: str, rows: list, cfg: dict, seen_ids):
    include, exclude = job_filter_terms(cfg)
    seen = set(seen_ids or ())
    matched = [r for r in rows if job_match((r.get('title'), r.get('company'), r.get('category')), include, exclude)]
    new = [r for r in matched if f"{source}:{r['id']}" not in seen]
    stats = {'read': len(rows), 'matched': len(matched), 'new': len(new)}
    return ([to_posting(source, r) for r in new], stats)

def guard(source: str, page: str, mark: str, login_marks=('login.do', '/login/login')):
    from collect.http import AdapterError
    page = page or ''
    if mark not in page:
        if any((m in page for m in login_marks)):
            raise AdapterError(source, '로그인 필요(공개 목록 사라짐)')
        raise AdapterError(source, '구조 변경 의심')
