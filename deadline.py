
import re
from datetime import date
from typing import Optional
UNKNOWN = '미상'
ON_HIRE = '채용 시 마감'
_S = '[ \\t]*'
_WD = f'(?:\\.?{_S}\\({_S}[월화수목금토일]{_S}(?:요일)?{_S}\\))?'
_DATE = re.compile(f"(?P<full>(?<![\\d.])(?P<y>20\\d{{2}}){_S}(?:[.\\-/]|년){_S}(?P<m1>\\d{{1,2}}){_S}(?:[.\\-/]|월){_S}(?P<d1>\\d{{1,2}})(?!\\d)(?:{_S}일)?)|(?P<yy>['’‘](?P<y2>\\d{{2}}){_S}[./]{_S}(?P<m2>\\d{{1,2}}){_S}[./]{_S}(?P<d2>\\d{{1,2}})(?!\\d))|(?P<kyy>(?<!\\d)(?P<y5>\\d{{2}}){_S}년{_S}(?P<m5>\\d{{1,2}}){_S}월{_S}(?P<d5>\\d{{1,2}}){_S}일)|(?P<kmd>(?<!\\d)(?P<m3>\\d{{1,2}}){_S}월{_S}(?P<d3>\\d{{1,2}}){_S}일)|(?P<md>(?<![\\d./\\-])(?P<m4>\\d{{1,2}}){_S}[./]{_S}(?P<d4>\\d{{1,2}})(?!\\d)(?!{_S}[./]{_S}\\d)(?:{_S}일(?![가-힣]))?)")
_YMD8 = re.compile('(?<!\\d)(20\\d{2})(0[1-9]|1[0-2])(0[1-9]|[12]\\d|3[01])(?!\\d)')
_ISO_T = re.compile('(20\\d{2})-(\\d{2})-(\\d{2})T')
_EN_AP = '[AaPp]\\.?[Mm]\\.?'
_TIME = re.compile(_WD + f'{_S}(?:(?P<ampm>오전|오후|밤|저녁|낮|새벽|{_EN_AP}){_S})?(?P<h>\\d{{1,2}}){_S}(?::{_S}(?P<mi>\\d{{2}})(?!\\d)|시(?!간)(?:{_S}(?P<mi2>\\d{{1,2}}){_S}분)?)(?:{_S}(?P<ap2>{_EN_AP})(?![A-Za-z]))?')
_WD_ONLY = re.compile(_WD)
_TILDE = '~∼～〜'
_QUARTER = re.compile('[ \\t]*분기')
_MD_FOLLOW = re.compile(f'$|\\s|[)\\]）(（{_TILDE}\\-–—,.→⇒=]|일|까지|마감|부터')
_NUM_BEFORE_TILDE = re.compile(f'(?<![A-Za-z\\-\\d])(\\d+(?:[.,:]\\d+)*){_S}[{_TILDE}\\-–—]{_S}$')
_NUM_AFTER_TILDE = re.compile(f'{_S}[{_TILDE}]{_S}(\\d)')
_CLOCK = re.compile('\\d{1,2}(?::\\d{2}|\\s*시)')
_RANGE_AFTER = re.compile(f"\\.?{_S}(?:부터|[{_TILDE}]|[\\-–—]{_S}['’\\d])")
_TILDE_NEXT_LINE = re.compile(f'[ \\t.]*\\n\\s*[{_TILDE}]')
_TILDE_BEFORE = re.compile(f'[{_TILDE}]{_S}$')
_DASH_BEFORE = re.compile(f'[\\-–—]{_S}$')
_SUFFIX = re.compile(f'\\.?{_S}\\)?{_S}(?:까지|마감|限)')
_MARK = '\\s:：()\\[\\]<>·•※▶▷■□○●◆◇ㅇㅣ*\\-–—|+▣◎'
_HEAD = re.compile(f'^(?:[{_MARK}]|\\d{{1,2}}[.)](?!\\d)|[가나다라마바사아자차카타파하][.)]|[ⅠⅡⅢⅣⅤⅥⅦⅧⅨⅩ]+[.)]?|[①-⑳])+')
_HEAD_KINDS = (('n)', re.compile('\\d{1,2}\\)')), ('n.', re.compile('\\d{1,2}\\.(?!\\d)')), ('가.', re.compile('[가나다라마바사아자차카타파하][.)]')), ('(n)', re.compile('\\(\\d{1,2}\\)')), ('①', re.compile('[①-⑳]')))
_HEAD_SYMBOLS = '■□○●◆◇▶▷※*+-–—·•ㅇㅣ▣◎'
_BULLETS = frozenset('-–—·•+*○ㅇ')
_ITEM_KINDS = _BULLETS | {'가.', 'n)', '(n)', '①'}
_SECTION_KINDS = frozenset('■□●◆◇▶▷▣◎') | {'n.', 'n)', '가.', '(n)', '①'}
_BRACKET_HEAD = re.compile('^\\s*[\\[<【〈《][^\\]>】〉》\\n]{1,30}[\\]>】〉》]\\s*$')
_LIST_MARK = '+-–—·•*'
_SYM_END = re.compile(f'[{_MARK}]+$')
_PAREN_TEXT = re.compile('\\([^)]*\\)|（[^）]*）')
_DOC = '(?:입사지원서|입사지원|지원서|이력서|서류|원서|온라인)'
_LAB = '(?:(?:접수|지원|모집|제출|공고|원서)\\s*(?:기간|기한|마감\\s*일시|마감\\s*일|마감)|서류\\s*(?:기한|마감\\s*일시|마감\\s*일|마감)|마감\\s*(?:기한|일시|일자|일)?|접수)'
_LABEL = f'(?:{_DOC}\\s*){{0,2}}{_LAB}'
_LABEL_AT = re.compile(_LABEL + '(?:은|는)?')
_LABEL_END = re.compile(_LABEL + '(?:은|는)?$')
_LABEL_LINE = re.compile(_LABEL + '(?:\\s*및\\s*(?P<tail>\\S+(?:\\s\\S+)?))?')
_LABEL_TAIL = re.compile('\\s*및\\s*(?P<tail>[^\\s:：]+(?:[ \\t][^\\s:：]+)?)\\s*[:：]')
_LABEL_SECOND = re.compile(_LAB + '\\s*[:：]\\s*')
_LETTER = re.compile('[가-힣A-Za-z]')
_PRE = re.compile(f'\\s*[:：]?\\s*(?:(?:공고일|게시일|공고\\s*시|즉시)\\s*(?:로?부터)?\\s*)?[{_TILDE}]?\\s*')
_CONNECT = re.compile(f'\\s*\\.?\\s*(?:부터|[{_TILDE}]|[\\-–—])\\s*')
_VALUE_END = re.compile('\\s*\\.?\\s*(?:까지|마감)?\\s*(?:입니다)?\\s*\\.?')
_TRAILER = re.compile('\\s*(?:$|[(（※*_,./|·]|\\S{1,12}\\s*[:：]|연장|(?:오전|오후|밤|낮|저녁|새벽)?\\s*\\d{1,2}\\s*(?:시|:\\d{2}))')
_QUAL = re.compile('설명회|박람회|상담|특강|웨비나|세미나|행사|과제|테스트|검사|시험|필기|면접|인터뷰|발표|합격자|입사서류|구비서류|증빙|이의|반환|보완|신청|참가|응시|교육|연수|수강|합격\\s*후|입사\\s*[시후]\\s*제출|커피챗|리크루팅')
_EVENT = re.compile('설명회|박람회|특강|웨비나|세미나|커피챗|리크루팅|과제')
_APPLY_HEAD = re.compile('지원|접수|모집|응모')
_QUAL_STOP = re.compile('[:：|/·•,;()\\[\\]]')
_COL_END = re.compile('(?:기간|일정|일시|기한|일자|날짜|일)$')
_GLUED_LABEL = re.compile('접수기간|마감기한|마감일')
_ONLY_TAIL = re.compile(f'{_S}마감(?:{_S}입니다)?{_S}\\.?{_S}')
_FILL = '\\s:：()\\[\\]<>·•※▶▷■□○ㅇ*\\-–—|,.~∼～〜'
_FILL_END = re.compile(f'(?:[{_FILL}]|공고일|공고\\s*시|게시일|즉시|부터)+$')
_TITLE_BLOCK = re.compile('설명회|박람회|상담회|특강|세미나|웨비나|간담회|발표|행사|과제|합격자|응시|인적성|필기|테스트|면접')
_TITLE_NEG = re.compile('근무|계약(?!직)|면접|활동|교육|연수|수습|설명회|행사|(?:인턴|인턴십)\\s*기간|학점|연봉|급여|경력(?!\\s*(?:직|사원|직원|채용|공채|모집))|연차|금리|수익률|규모|AUM|인터뷰|입사|출근|전형|일정', re.I)
_TITLE_EXT_AFTER = re.compile('[^\\n]*\\d[^\\n]*연장')
_TITLE_AFTER = re.compile('\\s*\\.?\\s*(?:자정|정오)?\\s*(?:까지|마감)?\\s*(?:접수|지원|모집|제출)?\\s*(?:$|[)\\]）(\\[,./|·])')
_DATE_LIKE = re.compile('(?<![\\d./])(\\d{1,2})\\s*[./]\\s*(\\d{1,2})(?![\\d])(?!\\s*(?:년|천|억|조|%|배|개|점|만|원|명|팀|부|본|급|차|기|호|과|인|분))')
_TITLE_NEAR = 10
_TITLE_RANGE_DAYS = 45
_ARROW = re.compile(f'^[{_FILL}]*(?:→|⇒|->|=>)[{_FILL}]*$')
_RANGE_ONLY = re.compile(f'[ \\t.]*(?:부터|[{_TILDE}]|[\\-–—])[ \\t]*')
_FILLER = re.compile(f'[{_FILL}]+')
_PREV_LINE_MAX = 25
_HEADING_WALK = 12
_BACK_DAYS = 62
_FWD_DAYS = 183
_FWD_TITLE = 45
_ON_HIRE = re.compile('(?:채용|충원)\\s*시\\s*(?:까지|마감|조기\\s*마감)|채용\\s*완료\\s*시\\s*(?:까지|마감)')
_ON_HIRE_BODY = re.compile('(?:채용|충원)\\s*(?:완료\\s*)?시\\s*(?:까지|마감)')
_ON_HIRE_OPEN = re.compile('(?:채용|충원)\\s*(?:완료\\s*)?시')
_KEEP = re.compile('보관|파기')
_ALWAYS = re.compile('상시')
_ANYTIME = re.compile('수시')
_STATE_WORD = re.compile('(?:상시|수시)\\s*(?:채용|모집|접수)|상시\\s*/\\s*수시')
_STATE_VAL = re.compile(f'(?:{_ON_HIRE_BODY.pattern})|(?P<a>상시|수시)(?:\\s*/\\s*(?P<b>상시|수시))?')
_STATE_THIS = re.compile('(?:본|해당|이|이번)\\s*(?:채용\\s*)?(?:공고|채용|포지션|모집)\\s*[은는]\\s*(상시|수시)\\s?(?:채용|모집|영입)')
_STATE_PROCEED = re.compile('(상시|수시)\\s?(?:채용|모집)으로\\s*진행')
_STATE_ELSE = re.compile('외에|이외|별도|다른|타\\s')
_STATE_ONLY = re.compile('(상시|수시)\\s?(?:채용|모집)')
_STATE_AFTER = re.compile('\\s*(?:채용|모집|영입|접수)?\\s*(?:$|[(（※*_,./|·~∼～〜])')
_EXT_WORD = re.compile('연장|추가\\s*(?:모집|접수)')
_EXT_ABOUT = re.compile('접수|모집|지원|제출|마감')
_EXT_NOT = re.compile('근무|계약|수습|활동|교육|인턴\\s*기간|인턴십')
_EXT_START = re.compile('(?:기간|기한|마감)?\\s*연장')
_EXT_ARROWS = ('→', '⇒', '->', '=>')
_DATE_HEAD = re.compile('^(\\d{4})-(\\d{2})-(\\d{2})(?:[ T](\\d{2}:\\d{2}))?')

def date_part(value) -> Optional[str]:
    m = _DATE_HEAD.match(str(value or ''))
    return '-'.join(m.group(1, 2, 3)) if m else None

def time_part(value) -> Optional[str]:
    m = _DATE_HEAD.match(str(value or ''))
    return m.group(4) if m else None

def show(value) -> str:
    s = ' '.join(str(value or '').split())
    return s or UNKNOWN

def short(value, ref=None) -> str:
    s = show(value)
    if not date_part(s):
        return s
    return s if ref and str(ref)[:4] != s[:4] else s[5:]

def _ref(ref) -> date:
    try:
        return date.fromisoformat(str(ref)[:10]) if ref else date.today()
    except ValueError:
        return date.today()

def _mk(y: int, mo: int, d: int) -> Optional[date]:
    try:
        return date(y, mo, d)
    except ValueError:
        return None

def _time(text: str, pos: int):
    m = _TIME.match(text, pos)
    if not m:
        return (None, _WD_ONLY.match(text, pos).end())
    h, mi = (int(m.group('h')), int(m.group('mi') or m.group('mi2') or 0))
    ap = (m.group('ampm') or m.group('ap2') or '').replace('.', '').upper()
    ap = {'AM': '오전', 'PM': '오후'}.get(ap, ap)
    if not ap and m.group('mi') is None and (1 <= h <= 11):
        return (None, m.end())
    if h == 12 and ap in ('밤', '저녁'):
        return ('24:00' if mi == 0 else None, m.end())
    if h == 12 and ap in ('오전', '새벽'):
        return (None, m.end())
    if ap == '밤' and h < 6 or (ap == '저녁' and h < 5) or (ap == '낮' and 6 <= h < 12):
        return (None, m.end())
    if ap in ('오후', '밤', '저녁') and h < 12 or (ap == '낮' and h < 6):
        h += 12
    if h < 24 and mi < 60 or (h == 24 and mi == 0):
        return (f'{h:02d}:{mi:02d}', m.end())
    return (None, m.end())

def _tokens(text: str, ymd8: bool) -> list:
    out = []
    for m in _DATE.finditer(text):
        if m.group('full'):
            y, mo, d = (int(m.group('y')), int(m.group('m1')), int(m.group('d1')))
        elif m.group('yy'):
            y, mo, d = (2000 + int(m.group('y2')), int(m.group('m2')), int(m.group('d2')))
        elif m.group('kyy'):
            y, mo, d = (2000 + int(m.group('y5')), int(m.group('m5')), int(m.group('d5')))
        else:
            y, mo, d = (None, int(m.group('m3') or m.group('m4')), int(m.group('d3') or m.group('d4')))
            if m.group('md') and (not _MD_FOLLOW.match(text, m.end())):
                continue
        if not _mk(y or 2024, mo, d):
            continue
        if _QUARTER.match(text, m.end()):
            continue
        tm, end = _time(text, m.end())
        out.append({'start': m.start(), 'end': end, 'y': y, 'mo': mo, 'd': d, 'time': tm, 'near_ref': bool(m.group('kyy'))})
    if ymd8:
        taken = [(t['start'], t['end']) for t in out]
        for m in _YMD8.finditer(text):
            if any((a <= m.start() < b for a, b in taken)):
                continue
            y, mo, d = (int(g) for g in m.groups())
            if _mk(y, mo, d):
                tm, end = _time(text, m.end())
                out.append({'start': m.start(), 'end': end, 'y': y, 'mo': mo, 'd': d, 'time': tm})
        out.sort(key=lambda t: t['start'])

    def inside(a, b):
        return any((t['start'] <= a and b <= t['end'] for t in out))
    kept = []
    for t in out:
        if t['y'] is None:
            b = _NUM_BEFORE_TILDE.search(text[:t['start']])
            if b and (not inside(b.start(1), b.end(1))):
                continue
            a = _NUM_AFTER_TILDE.match(text, t['end'])
            if a and (not _CLOCK.match(text, a.start(1))) and (not any((x['start'] == a.start(1) for x in out))):
                continue
        kept.append(t)
    return kept

def strip_dates(text: str) -> str:
    text = str(text or '')
    out, at = ([], 0)
    for t in _tokens(text, ymd8=False):
        out.append(text[at:t['start']])
        at = t['end']
    return ' '.join(out + [text[at:]])

def _merge_arrows(text: str, toks: list) -> list:
    out = []
    for t in toks:
        if out:
            between = text[out[-1]['end']:t['start']]
            if '\n' not in between and _ARROW.match(between):
                out[-1] = dict(t, start=out[-1]['start'])
                continue
        out.append(dict(t))
    return out

def _mark_ranges(text: str, toks: list):
    for i, t in enumerate(toks):
        t['all'] = toks
        t['floor'] = toks[i - 1]['end'] if i else 0
        t['is_start'] = bool(_RANGE_AFTER.match(text, t['end']) or _TILDE_NEXT_LINE.match(text, t['end']))
        t['tilde'] = bool(_TILDE_BEFORE.search(text[:t['start']]))
        t['range_start'] = None
        t['from'] = None
        if i:
            prev = toks[i - 1]
            between = text[prev['end']:t['start']]
            if prev['is_start'] and _RANGE_ONLY.fullmatch(between):
                t['range_start'] = prev['start']
                t['from'] = prev
                t['floor'] = prev['floor']
                t['tilde'] = True
            elif not t['tilde'] and _DASH_BEFORE.search(text[:t['start']]) and prev['is_start']:
                t['tilde'] = True

def _range_end(a: dict, b: dict, ref: date, fwd: int) -> Optional[date]:
    near = []
    for y in (ref.year - 1, ref.year, ref.year + 1):
        start = _mk(y, a['mo'], a['d'])
        end = _mk(y + 1 if (b['mo'], b['d']) < (a['mo'], a['d']) else y, b['mo'], b['d'])
        if not start or not end:
            continue
        if start <= ref <= end:
            return end
        if (start - ref).days <= fwd and (end - ref).days >= -_BACK_DAYS:
            near.append(end)
    if len(near) == 1 and (near[0] - ref).days <= fwd:
        return near[0]
    return None

def _resolve(toks: list, ref: date, fwd: int):
    for t in toks:
        got = None
        if t['y'] is not None:
            if not (t.get('near_ref') and abs(t['y'] - ref.year) > 1):
                got = _mk(t['y'], t['mo'], t['d'])
        elif t['from'] is not None and t['from']['y'] is not None and t['from'].get('day'):
            start = t['from']['day']
            got = _mk(start.year + 1 if (t['mo'], t['d']) < (start.month, start.day) else start.year, t['mo'], t['d'])
        elif t['from'] is not None and t['from']['y'] is None:
            got = _range_end(t['from'], t, ref, fwd)
        else:
            for y in (ref.year - 1, ref.year, ref.year + 1):
                cand = _mk(y, t['mo'], t['d'])
                if cand and -_BACK_DAYS <= (cand - ref).days <= fwd:
                    got = cand
                    break
        t['day'] = got
        t['date'] = got.isoformat() if got else None

def _title_label(text: str, at: int, lo: int) -> bool:
    core = _FILL_END.sub('', text[lo:at])
    m = _LABEL_END.search(core) if core else None
    if not m:
        return False
    pre = core[:m.start()]
    stops = [s.end() for s in _QUAL_STOP.finditer(pre)]
    return not any((_QUAL.search(w) for w in pre[stops[-1] if stops else 0:].split()[-2:]))

def _title_ok(text: str, t: dict, ref: date) -> bool:
    at = t['range_start'] if t['range_start'] is not None else t['start']
    head = text[:at]
    opened = max(head.rfind('('), head.rfind('['), head.rfind('（'))
    closed = max(head.rfind(')'), head.rfind(']'), head.rfind('）'))
    phrase = head[opened + 1:] if opened > closed else head[-_TITLE_NEAR:]
    if _TITLE_EXT_AFTER.match(text, t['end']):
        return False
    if _TITLE_NEG.search(phrase):
        return False
    if not _TITLE_AFTER.match(text, t['end']):
        return False
    if _title_label(text, at, max(t['floor'], opened + 1 if opened > closed else 0)):
        return True
    if _SUFFIX.match(text, t['end']):
        return True
    if not t['tilde']:
        return False
    if t['from'] is None:
        return True
    a = t['from']['day']
    return bool(a) and a <= ref and ((t['day'] - a).days <= _TITLE_RANGE_DAYS)

def _title_dates(text: str, toks: list) -> int:
    n = sum((1 for t in toks if not t['is_start']))
    for m in _DATE_LIKE.finditer(text):
        if any((t['start'] <= m.start() < t['end'] for t in toks)):
            continue
        if 1 <= int(m.group(1)) <= 12 and 1 <= int(m.group(2)) <= 31:
            n += 1
    return n

def _pick(cands: list) -> Optional[str]:
    days = list(dict.fromkeys((c['date'] for c in cands)))
    if len(days) != 1:
        return None
    times = list(dict.fromkeys((c['time'] for c in cands if c['time'])))
    return f'{days[0]} {times[0]}' if len(times) == 1 else days[0]

def _on_hire(text: str) -> bool:
    for m in _ON_HIRE.finditer(text):
        if not _KEEP.search(text[m.end():].split('\n', 1)[0]):
            return True
    return False

def _state(text: str, mode: str) -> Optional[str]:
    if _on_hire(text):
        return ON_HIRE
    for line in text.split('\n'):
        if mode == 'title' and (not (_STATE_WORD.search(line) or _FILLER.sub('', line) in ('상시', '수시'))):
            continue
        a, b = (_ALWAYS.search(line), _ANYTIME.search(line))
        if a and b:
            return '상시/수시'
        if a or b:
            return '상시' if a else '수시'
    return None

def _split_head(line: str):
    s = line.strip()
    m = _HEAD.match(s)
    return (s[m.end():], s[:m.end()]) if m else (s, '')

def _head_kind(line: str) -> str:
    s = line.strip()
    for name, rx in _HEAD_KINDS:
        if rx.match(s):
            return name
    return s[0] if s and s[0] in _HEAD_SYMBOLS else ''

def _is_label_line(line: str) -> bool:
    s = _SYM_END.sub('', _split_head(line)[0])
    m = _LABEL_LINE.fullmatch(s)
    if not m or len(s) > _PREV_LINE_MAX:
        return False
    tail = m.group('tail')
    return not tail or not (_COL_END.search(tail) or _QUAL.search(tail))

def _near(lines: list, i: int, step: int):
    j = i + step
    while 0 <= j < len(lines):
        if lines[j].strip():
            return j
        j += step
    return None

def _heading_text(raw: str) -> str:
    return _SYM_END.sub('', _PAREN_TEXT.sub('', _split_head(raw)[0])).strip()

def _heading_like(raw: str) -> bool:
    if re.search('[:：]\\s*\\S', _split_head(raw)[0]):
        return False
    text = _heading_text(raw)
    return bool(text) and len(text) <= _PREV_LINE_MAX and (not _tokens(text, False))

def _colon_head(raw: str) -> str:
    return _heading_text(re.split('[:：]', _split_head(raw)[0], maxsplit=1)[0])

def _event_item(raw: str) -> bool:
    if '→' in raw:
        return False
    if re.search('[:：]', _split_head(raw)[0]):
        return bool(_EVENT.search(_colon_head(raw)))
    text = _heading_text(raw)
    return bool(text) and len(text) <= _PREV_LINE_MAX and bool(_EVENT.search(text))

def _heading_ok(lines: list, i: int, near_only: bool=False) -> bool:
    mine = _head_kind(lines[i])
    bullet = mine in _BULLETS
    found, held, j, steps = (None, False, i, 0)
    top, first, own = (None, True, False)
    while steps < (1 if near_only else _HEADING_WALK):
        j = _near(lines, j, -1)
        if j is None:
            break
        steps += 1
        raw = lines[j]
        kind = _head_kind(raw)
        if top is not None:
            level = '[' if _BRACKET_HEAD.match(raw) else kind
            if kind in _BULLETS or not (level == '[' or kind in _SECTION_KINDS):
                continue
            if '→' in raw:
                continue
            if _heading_like(raw):
                other = bool(_QUAL.search(_heading_text(raw)))
            else:
                other = '→' not in raw and bool(_QUAL.search(_colon_head(raw)))
            if other and (level != top or (first and (not own))):
                return False
            if level != top:
                return True
            first = False
            continue
        if mine and kind == mine:
            if bullet and (not near_only) and _event_item(raw):
                return False
            found, held = (None, False)
            continue
        if found is not None or held or kind in _BULLETS:
            continue
        if _heading_like(raw):
            found = raw
            if not mine:
                break
            if bullet:
                if _QUAL.search(_heading_text(raw)):
                    return False
                if kind in _SECTION_KINDS or _BRACKET_HEAD.match(raw):
                    top = '[' if _BRACKET_HEAD.match(raw) else kind
                    own = bool(_APPLY_HEAD.search(_heading_text(raw)))
        elif not near_only and kind in _SECTION_KINDS and ('→' not in raw) and _QUAL.search(_colon_head(raw)):
            if bullet or not mine:
                return False
            held = True
    return not held and (found is None or not _QUAL.search(_heading_text(found)))

def _line_date(tok: dict, start, ref: date) -> Optional[str]:
    tok['from'] = start
    if start is not None:
        start['from'] = None
    _resolve(([start] if start is not None else []) + [tok], ref, _FWD_DAYS)
    return tok['date']

def _value(line: str, pos: int, toks: list, ref: date, glued: bool=False):
    first = next((t for t in toks if t['start'] == pos), None)
    if first is None:
        m = _STATE_VAL.match(line, pos)
        if not m:
            return None
        if not m.group('a'):
            return ('state', ON_HIRE)
        if not glued and (not _STATE_AFTER.match(line, m.end())):
            return None
        both = {m.group('a'), m.group('b')} - {None}
        return ('state', '상시/수시' if len(both) == 2 else m.group('a'))
    start, end = (None, first)
    c = _CONNECT.match(line, first['end'])
    if c and c.end() > first['end']:
        second = next((t for t in toks if t['start'] == c.end()), None)
        if second is None:
            return ('state', ON_HIRE) if _ON_HIRE_BODY.match(line, c.end()) else ('blocked', None)
        start, end = (first, second)
    if glued and end['y'] is None and (start is None or start['y'] is None):
        return None
    got = _line_date(end, start, ref)
    if not got:
        return ('blocked', None)
    if any((t['start'] >= end['end'] for t in toks)):
        return ('blocked', None)
    if not glued and (not _TRAILER.match(line, _VALUE_END.match(line, end['end']).end())):
        return ('blocked', None)
    return ('date', f"{got} {end['time']}" if end['time'] else got)

def _labelled_line(rest: str, toks: list, ref: date):
    m = _LABEL_AT.match(rest)
    if not m:
        return False
    p = m.end()
    tail = _LABEL_TAIL.match(rest, p)
    if tail and (not (_COL_END.search(tail.group('tail')) or _QUAL.search(tail.group('tail')))):
        p = tail.end()
    elif p < len(rest) and _LETTER.match(rest[p]) and (not _STATE_VAL.match(rest, p)) and (not any((t['start'] == p for t in toks))):
        return False
    p = _PRE.match(rest, p).end()
    second = _LABEL_SECOND.match(rest, p)
    if second:
        p = _PRE.match(rest, second.end()).end()
    return _value(rest, p, toks, ref)

def _under_label(lines: list, i: int, rest: str, toks: list, ref: date):
    pj = _near(lines, i, -1)
    if pj is None or not _is_label_line(lines[pj]):
        return None
    q = _PRE.match(rest).end() if rest[:1] and rest[0] in _TILDE else 0
    if toks and toks[0]['start'] != q:
        return None
    v = _value(rest, q, toks, ref)
    if v is None or v[0] == 'blocked':
        return v
    if v[0] == 'date':
        ppj, nj = (_near(lines, pj, -1), _near(lines, i, 1))
        above = _SYM_END.sub('', _split_head(lines[ppj])[0]) if ppj is not None else ''
        column = bool(above) and len(above) <= _PREV_LINE_MAX and bool(_COL_END.search(above)) and (not _is_label_line(lines[ppj])) and (not _tokens(above, False))
        if column or (nj is not None and (_bare_date_line(lines[nj]) or lines[nj].strip()[:1] in _TILDE)):
            return ('blocked', None)
    if not _heading_ok(lines, pj, near_only=_head_kind(lines[pj]) not in _ITEM_KINDS):
        return ('other', None)
    return v

def _bare_date_line(line: str) -> bool:
    s = _split_head(line)[0]
    toks = _tokens(s, False)
    return len(toks) == 1 and toks[0]['start'] == 0 and (not s[toks[0]['end']:].strip(' .'))

def _only_deadline_line(lines: list, i: int, rest: str, toks: list, ref: date):
    q = _PRE.match(rest).end() if rest[:1] and rest[0] in _TILDE else 0
    if len(toks) != 1 or toks[0]['start'] != q or (not _ONLY_TAIL.fullmatch(rest[toks[0]['end']:])):
        return None
    pj = _near(lines, i, -1)
    if pj is not None:
        above = lines[pj].strip()
        body = _SYM_END.sub('', _split_head(above)[0])
        if len(body) <= _PREV_LINE_MAX and above[:1] not in _LIST_MARK:
            return None
        if _QUAL.search(above):
            return None
    got = _line_date(toks[0], None, ref)
    if not got:
        return None
    return ('date', f"{got} {toks[0]['time']}" if toks[0]['time'] else got)

def _glued(rest: str, toks: list, ref: date):
    for m in _GLUED_LABEL.finditer(rest):
        if m.start() == 0:
            continue
        words = [w.strip('[]()<>【】·•,.:：') for w in rest[:m.start()].split()][-2:]
        if any((_QUAL.search(w) for w in words)):
            continue
        v = _value(rest, m.end(), toks, ref, glued=True)
        if v and v[0] in ('date', 'state'):
            return v
    return None

def _state_sentence(rest: str) -> Optional[str]:
    m = _STATE_THIS.search(rest)
    if m:
        return m.group(1)
    m = _STATE_PROCEED.search(rest)
    if m and (not _STATE_ELSE.search(rest[:m.start()])):
        return m.group(1)
    bare = _SYM_END.sub('', rest)
    m = _STATE_ONLY.fullmatch(bare)
    if m:
        return m.group(1)
    return ON_HIRE if _ON_HIRE_BODY.fullmatch(bare) else None

def _continues(lines: list, i: int) -> bool:
    nj = _near(lines, i, 1)
    return nj is not None and lines[nj].strip()[:1] in _TILDE

def _ext_notice(raw: str, toks: list) -> bool:
    if not toks or not _EXT_WORD.search(raw) or _EXT_NOT.search(raw):
        return False
    return bool(_EXT_ABOUT.search(raw)) or raw.lstrip().startswith(_EXT_ARROWS) or bool(_EXT_START.match(_split_head(raw)[0]))

def _parse_body(text: str, ref: date) -> Optional[str]:
    lines = text.split('\n')
    dates, states, blocked, extended = ([], [], False, False)
    for i, raw in enumerate(lines):
        if not raw.strip():
            continue
        rest, _ = _split_head(raw)
        toks = _merge_arrows(rest, _tokens(rest, ymd8=False))
        got = _labelled_line(rest, toks, ref)
        if got is False:
            got = None
            if toks or _STATE_VAL.match(rest) or _GLUED_LABEL.search(rest):
                got = _under_label(lines, i, rest, toks, ref) or _only_deadline_line(lines, i, rest, toks, ref) or _glued(rest, toks, ref)
        elif got and got[0] == 'date' and _continues(lines, i):
            got = ('blocked', None)
        elif got and got[0] != 'blocked' and (not _heading_ok(lines, i)):
            got = ('other', None)
        if (got is None or got[0] != 'date') and _ext_notice(raw, toks):
            extended = True
        if got is None:
            word = _state_sentence(rest)
            got = ('state', word) if word else None
        if got is None:
            continue
        if got[0] == 'date':
            dates.append(got[1])
        elif got[0] == 'state':
            states.append(got[1])
        elif got[0] == 'blocked':
            blocked = True
    if dates:
        days = list(dict.fromkeys((date_part(d) for d in dates)))
        if len(days) != 1 or extended:
            return None
        times = list(dict.fromkeys((time_part(d) for d in dates if time_part(d))))
        return f'{days[0]} {times[0]}' if len(times) == 1 else days[0]
    if blocked or extended:
        return None
    if ON_HIRE in states:
        return ON_HIRE
    words = {w for s in states for w in s.split('/')}
    return '상시/수시' if len(words) == 2 else next(iter(words), None)

def parse(text, ref=None, mode: str='body') -> Optional[str]:
    if not text:
        return None
    text = str(text).replace('\r\n', '\n').replace('\r', '\n')
    base = _ref(ref)
    if mode not in ('field', 'title'):
        return _parse_body(text, base)
    if mode == 'field':
        m = _ISO_T.search(text)
        if m:
            got = _mk(*(int(g) for g in m.groups()))
            return got.isoformat() if got else None
    toks = _merge_arrows(text, _tokens(text, ymd8=mode == 'field'))
    _mark_ranges(text, toks)
    _resolve(toks, base, _FWD_TITLE if mode == 'title' else _FWD_DAYS)
    ends = [t for t in toks if not t['is_start']]
    if mode == 'field':
        strong = [t for t in ends if t['tilde'] or len(toks) == 1]
        if any((not t['date'] for t in strong)):
            return None
        if any((t['is_start'] for t in toks)) and (not strong):
            opened = next((t for t in toks if t['is_start']))
            after = _CONNECT.match(text, opened['end'])
            return ON_HIRE if after and _ON_HIRE_OPEN.match(text, after.end()) else None
        return _pick(strong) or _state(text, mode)
    if _TITLE_BLOCK.search(text) or _title_dates(text, toks) > 1:
        return _state(text, mode)
    cands = [t for t in ends if t['date'] and _title_ok(text, t, base)]
    return _pick(cands) or _state(text, mode)

def best(parts, ref=None) -> Optional[str]:
    state = None
    for text, mode in parts:
        got = parse(text, ref, mode)
        if date_part(got):
            return got
        state = state or got
    return state
