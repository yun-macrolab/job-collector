
import dataclasses
import re
from dataclasses import dataclass
import deadline as dl
from common import Posting
_SUFFIX = re.compile('co\\.?\\s*,?\\s*ltd\\.?|inc\\.?', re.I)
_LEGAL = re.compile('[(（]\\s*(?:주식회사|유한회사|주|유|합|사|재)\\s*[)）]|㈜|주식회사|유한회사')
_SPLIT = re.compile('[\\s/·|｜,()\\[\\]（）「」『』<>~∼～〜:：*_+\\-–—\'’\\"→]+')
_BRACKET = re.compile('\\s*\\[([^\\]]*)\\]\\s*(.*)', re.S)
_TAG_WORDS = frozenset('\n서울 경기 인천 부산 대구 대전 광주 울산 세종 강원 충북 충남 전북 전남 경북 경남 제주 여의도 판교 강남 본사 지방 해외 국내\n채용 채용공고 공고 모집 모집공고 공채 수시 상시 수시채용 상시채용 긴급 급구 마감임박 재공고 연장 수정 추천 추천채용 학교추천\n공지 안내 신규 new 필독\n인턴 인턴십 체험형 채용연계형 채용형 전환형 신입 경력 정규직 계약직 파견직 아르바이트 알바 동계 하계 상반기 하반기 어시스턴트\n금융 증권 은행 보험 자산운용 운용 투자 ib 리서치 외국계 대기업 중견 중소 공기업 공공기관 스타트업 학부 대학원 석사 박사\n졸업생 재학생'.split())
_TAG_NUM = re.compile('[~∼～〜]?\\d[\\d.\\-]*(?:년|월|일)?[~∼～〜]?|d-\\d+|d-day', re.I)
_TAG_SPLIT = re.compile('[\\s/·,]+')
_NOT_COMPANY = re.compile('채용|모집|공고|공채|인턴|신입|경력|마감|까지|추천|급구|연장|안내')
_DESCRIPTORS = frozenset('외국계 국내 글로벌 대기업 중견 중견기업 중소 중소기업 공기업 공공기관 스타트업 상장사 대형 유명 여의도 강남'.split())
_EMPLOYER_KINDS = frozenset('증권사 자산운용사 운용사 투자은행 보험사 금융사 금융기관 헤드헌팅 헤드헌터 서치펌'.split())
_DEPARTMENT = re.compile('(?:센터|본부|부문|사업부|사업단|팀|실|(?<!대)부)$')
_NUM_UNIT = re.compile('[~∼～〜]?\\d[\\d./\\-]*(?:명|인|개월|주|년|월|일)?(?:\\([월화수목금토일]\\))?[~∼～〜]?')
_KINDS = (('intern', re.compile('인턴|(?<![A-Za-z])(?:interns?|internship|trainee)(?![A-Za-z])', re.I)), ('new', re.compile('신입(?!\\s*(?:지원\\s*)?(?:은\\s*)?불가)|졸업\\s*예정')), ('exp', re.compile('(?<!무)경력(?!\\s*(?:무관|불문|단절|과\\s*무관|에\\s*(?:관계|상관)\\s*없이))')), ('contract', re.compile('계약직')), ('regular', re.compile('정규직')))
JUNIOR = {'intern', 'new'}
_JUNIOR_EXTRA = re.compile('채용\\s*연계형|채용\\s*전제형|전환형|주니어|(?<![A-Za-z])junior(?![A-Za-z])', re.I)
_GENERIC = sorted(('채용공고', '모집공고', '신입사원', '경력사원', '경력직원', '신입직원', '인턴사원', '인턴직원', '경력무관', '졸업예정자', '졸업예정', '인턴십', '재공고', '경력직', '계약직', '정규직', '공고', '채용', '모집', '수시', '상시', '직원', '사원', '인력', '긴급', '안내', '신입', '경력', '인턴', 'internship', 'intern', 'trainee'), key=len, reverse=True)
_GENERIC_RUN = re.compile('(?:' + '|'.join(_GENERIC) + ')+')
_DROP = {'및', '각', '등', '외', '까지', '마감', '마감임박', '조기마감', '채용시', '채용시까지', '채용시마감'}
_HEADCOUNT = re.compile('(?<![\\w])[oO○０-９\\d]+\\s*(?:명|인)(?![가-힣])')
_DURATION = re.compile('(?<![\\w.])\\d+\\s*(?:개월|주간|주)(?![가-힣])')
_JOIN_KIND = re.compile('채용\\s+(연계형|전제형)')
_YEAR = re.compile('^(20\\d{2})년?도?$')

def normalize_company(name: str) -> str:
    s = _LEGAL.sub('', name or '')
    s = _SUFFIX.sub('', s)
    s = re.sub('\\s+', '', s)
    return s.lower()

def is_tag(inner: str) -> bool:
    parts = [x for x in _TAG_SPLIT.split((inner or '').strip()) if x]
    return all((_TAG_NUM.fullmatch(x) or x.lower() in _TAG_WORDS for x in parts))

def not_company(inner: str) -> bool:
    if is_tag(inner):
        return True
    parts = [x for x in _TAG_SPLIT.split((inner or '').strip()) if x]
    if any((_NOT_COMPANY.search(x) or _NUM_UNIT.fullmatch(x) or x in _DESCRIPTORS for x in parts)):
        return True
    return bool(parts) and parts[-1] in _EMPLOYER_KINDS

def company_from_title(title: str):
    title = (title or '').strip()
    m = _BRACKET.match(title)
    if not m or not m.group(2).strip() or not_company(m.group(1)):
        return ('', title)
    return (m.group(1).strip(), m.group(2).strip())

def kinds(text: str) -> frozenset:
    return frozenset((k for k, rx in _KINDS if rx.search(text or '')))

def career_rank(*texts) -> int:
    text = ' '.join((t for t in texts if t))
    ks = kinds(text)
    if ks & JUNIOR or _JUNIOR_EXTRA.search(text):
        return 0
    return 2 if 'exp' in ks else 1

def _core(title: str) -> frozenset:
    s = dl.strip_dates(title or '')
    s = _JOIN_KIND.sub('채용\\1', _DURATION.sub(' ', _HEADCOUNT.sub(' ', s)))
    out = set()
    for tok in _SPLIT.split(s.lower()):
        tok = tok.replace('㈜', '').strip('.&')
        if not tok or tok in _DROP:
            continue
        y = _YEAR.match(tok)
        if y:
            out.add(y.group(1))
        elif not _GENERIC_RUN.fullmatch(tok):
            out.add(tok)
    return frozenset(out)

def names(companies) -> frozenset:
    return frozenset((n for n in (normalize_company(c) for c in companies) if n and (not is_tag(n)) and (not _DEPARTMENT.search(n))))

def _head(title: str, pool) -> tuple:
    found = []

    def add(phrase, rest, keep):
        name = normalize_company(phrase)
        if name in pool:
            found.append((name, f'{keep} {rest}'.strip()))
            return
        for at in sorted((i for i, ch in enumerate(phrase) if ch in '(（' and i), reverse=True):
            name = normalize_company(phrase[:at])
            if name in pool:
                found.append((name, f'{keep} {phrase[at:].strip()} {rest}'.strip()))
                return

    def look(text, keep=''):
        m = _BRACKET.match(text)
        if m and m.group(2).strip():
            add(m.group(1), m.group(2).strip(), keep)
        words = text.split()
        for k in (1, 2, 3):
            if len(words) > k:
                add(' '.join(words[:k]), ' '.join(words[k:]), keep)
    look(title)
    m = _BRACKET.match(title)
    if m and m.group(2).strip() and not_company(m.group(1)):
        look(m.group(2).strip(), m.group(1).strip())
    return max(found, key=lambda f: len(f[0])) if found else None

def resolve(company: str, title: str, pool=frozenset()):
    title = (title or '').strip()
    col = normalize_company(company)
    hit = _head(title, frozenset(pool) - {col, ''})
    if hit:
        return hit
    if col:
        own = _head(title, frozenset({col}))
        return (col, own[1] if own else title)
    return ('', title)

@dataclass(frozen=True)
class Sig:
    company: str
    core: frozenset
    kinds: frozenset
    flat: str
    own: str = ''

def signature(company: str, title: str, pool=frozenset()) -> Sig:
    name, rest = resolve(company, title, pool)
    return Sig(name, _core(rest), kinds(title or ''), re.sub('\\s+', '', rest).lower(), normalize_company(company))

def _same_company(a: Sig, b: Sig) -> bool:
    if not a.company or a.company != b.company:
        return False
    return a.own == b.own or not a.own or (not b.own) or (a.company in (a.own, b.own))

def _same_text(a: Sig, b: Sig, strict: bool) -> bool:
    if not _same_company(a, b):
        return False
    if a.core or b.core:
        return a.core == b.core
    if strict:
        return False
    return a.flat == b.flat or (bool(a.kinds) and a.kinds == b.kinds)

def same(a: Sig, b: Sig, strict: bool=False) -> bool:
    if not _same_text(a, b, strict):
        return False
    if strict:
        return a.kinds == b.kinds
    return not (a.kinds and b.kinds and (not a.kinds & b.kinds))

def _components(sigs: list) -> list:
    parent = list(range(len(sigs)))

    def find(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i
    for i in range(len(sigs)):
        for j in range(i):
            if _same_text(sigs[i], sigs[j], False):
                parent[find(i)] = find(j)
    rough = {}
    for i in range(len(sigs)):
        rough.setdefault(find(i), []).append(i)
    groups = []
    for idx in rough.values():
        company = sigs[idx[0]].company
        by_own = {}
        for i in idx:
            if sigs[i].own and sigs[i].own != company:
                by_own.setdefault(sigs[i].own, []).append(i)
        if len(by_own) < 2:
            parts = [(idx, idx)]
        else:
            neutral = [i for i in idx if not sigs[i].own or sigs[i].own == company]
            parts = [(rows, rows + neutral) for rows in by_own.values()] + [([i], [i]) for i in neutral]
        for rows, scope in parts:
            ks = [sigs[i].kinds for i in scope]
            if not any((a and b and (not a & b) for a in ks for b in ks)):
                groups.append(rows)
                continue
            by_kind = {}
            for i in rows:
                if sigs[i].kinds:
                    by_kind.setdefault(sigs[i].kinds, []).append(i)
                else:
                    groups.append([i])
            groups.extend(by_kind.values())
    return sorted(groups, key=lambda g: g[0])

def group_duplicates(postings: list, notes: dict=None) -> list:
    pool = names((p.company for p in postings))
    sigs = [signature(p.company, p.title, pool) for p in postings]
    groups = []
    for idx in _components(sigs):
        g = [postings[i] for i in idx]
        rep = max(g, key=lambda p: (len(p.body or '') - len(p.title or ''), bool((p.company or '').strip()), len(kinds(p.title))))
        g.remove(rep)
        fill = {}
        if not (rep.company or '').strip():
            fill['company'] = next((q.company for q in g if (q.company or '').strip()), rep.company)
        dated = sorted((q.deadline for q in [rep] + g if dl.date_part(q.deadline)), key=dl.date_part)
        days = list(dict.fromkeys((dl.date_part(d) for d in dated)))
        if len(days) > 1:
            fill['deadline'] = next((q.deadline for q in [rep] + g if dl.date_part(q.deadline) == days[0] and dl.time_part(q.deadline)), dated[0])
            if notes is not None:
                notes[rep.key] = '마감 표기 다름: ' + ' / '.join((d[5:] for d in days))
        elif dated and (not dl.date_part(rep.deadline)):
            fill['deadline'] = dated[0]
        g.insert(0, dataclasses.replace(rep, **fill) if fill else rep)
        groups.append(g)
    return groups
