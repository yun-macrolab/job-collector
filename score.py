
import re
from dataclasses import dataclass, field
from datetime import date, timedelta
from typing import Optional
import deadline as dl
from common import Posting

@dataclass
class ScoreResult:
    total: int = 0
    industry: str = '미분류'
    role: Optional[str] = None
    career_ok: bool = False
    flags: list = field(default_factory=list)
    excluded: Optional[str] = None

def _hit(text: str, kw: str) -> bool:
    if kw.isascii():
        pat = '(?<![A-Za-z])' + re.escape(kw) + '(?![A-Za-z])'
        return re.search(pat, text, re.I) is not None
    return kw.casefold() in text.casefold()

def _first_hit(text: str, kws) -> Optional[str]:
    for k in kws:
        if _hit(text, k):
            return k
    return None

def _is_english(text: str) -> bool:
    ascii_n = len(re.findall('[A-Za-z]', text))
    ko_n = len(re.findall('[가-힣]', text))
    n = ascii_n + ko_n
    return n > 0 and ascii_n / n > 0.6

def _deadline_soon(deadline: Optional[str], today: str, days: int) -> bool:
    deadline = dl.date_part(deadline)
    if not deadline:
        return False
    try:
        d = date.fromisoformat(deadline)
        t = date.fromisoformat(today)
    except ValueError:
        return False
    return t <= d <= t + timedelta(days=days)

def score(p: Posting, cfg: dict, today: str) -> ScoreResult:
    kw, w = (cfg['keywords'], cfg['weights'])
    r = ScoreResult()
    body = p.body or ''
    hit = _first_hit(p.title, kw['exclude'])
    if hit:
        r.excluded = f'제외어:{hit}'
        return r
    r.career_ok = _first_hit(body, kw['career_ok']) is not None
    if _first_hit(body, kw['career_block']) and (not r.career_ok):
        r.excluded = '경력 전용'
        return r
    pts = 0
    for text in (p.company, p.title, body):
        found = None
        for name, kws in kw['industry'].items():
            if _first_hit(text, kws):
                found = name
                break
        if found:
            r.industry = found
            pts = 1 if found == '미분류' else w['industry']
            break
    r.total += pts
    text = f'{p.title}\n{body}'
    best, best_hits, lists = (None, 0, 0)
    for name, kws in kw['role'].items():
        hits = sum((1 for k in kws if _hit(text, k)))
        if hits:
            lists += 1
            if hits > best_hits:
                best, best_hits = (name, hits)
    r.role = best
    r.total += min(lists, w['role'])
    for phrase in kw['cert_risk']:
        if _hit(body, phrase):
            r.flags.append(f'자격⚠:{phrase}')
            r.total += w['cert_risk']
    if _is_english(text):
        r.flags.append('영문')
    if _deadline_soon(p.deadline, today, cfg['deadline_soon_days']):
        r.flags.append('마감임박')
        r.total += w['deadline_soon']
    return r

def is_candidate(r: ScoreResult, cfg: dict) -> bool:
    return r.excluded is None and r.total >= cfg['score_threshold']
