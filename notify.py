
import json
import re
import sys
import urllib.request
import deadline as dl
LIMIT = 4000
CAP_TITLES = 5
CAP_TITLE_MAX = 40

class NotifyError(Exception):
    pass
NOTE_HINT = '원문에서 지원 조건을 확인하세요'

def _rid(rid) -> str:
    s = str(rid)
    return s if s.startswith('R-') else f'R-{s}'

def _first_sentence(reason: str) -> str:
    return re.split('[.。\\n]', (reason or '').strip(), maxsplit=1)[0].strip()

def _rec_line(r: dict, day=None) -> str:
    inner = f"마감 {dl.short(r.get('deadline'), day)}"
    warn = [str(x) for x in r.get('risks') or [] if str(x).startswith(('자격⚠', '마감 변경'))]
    if warn:
        inner += ', ' + ', '.join(warn)
    head = ' '.join(' '.join((str(r.get(k) or '') for k in ('company', 'title'))).split())
    line = ' '.join((x for x in (_rid(r['rid']), head, f'({inner})') if x))
    why = _first_sentence(r.get('reason', ''))
    line = f'{line} — {why}' if why else line
    return '\n'.join([line]+list(r.get('cafe_telegram_links') or []))

def verified_personal(cfg, env, urlopen=urllib.request.urlopen):
    """Explicit owner assertion plus Telegram private-chat identity check."""
    selected=cfg.get('private_cafe_chat_id')
    if cfg.get('allow_private_cafe') is not True:
        return False
    if env.get('ENABLE_TELEGRAM')!='true' or not isinstance(selected,str) or not selected.isdigit() or selected!=env.get('TELEGRAM_CHAT_ID'):
        raise NotifyError('Private recipient configuration rejected')
    try:
        req=urllib.request.Request('https://api.telegram.org/bot'+env['TELEGRAM_BOT_TOKEN']+'/getChat',data=json.dumps({'chat_id':selected}).encode(),headers={'Content-Type':'application/json'})
        response=urlopen(req,timeout=20)
        try: obj=json.loads(response.read(65536))
        finally: response.close()
        if obj.get('ok') is not True or obj.get('result',{}).get('type')!='private' or str(obj['result']['id'])!=selected:
            raise ValueError()
        return True
    except Exception:
        raise NotifyError('Private recipient verification failed') from None

def _cap_line(capped: list, n_titles: int) -> str:
    if not capped:
        return ''
    head = f'상한에서 잘림 {len(capped)}건(AI 검토 안 함, 보고 파일에 전부)'
    items = []
    for r in capped[:max(0, n_titles)]:
        name = ' '.join(f"{r.get('company') or ''} {r.get('title') or ''}".split())
        if len(name) > CAP_TITLE_MAX:
            name = name[:CAP_TITLE_MAX - 1] + '…'
        items.append(' '.join((x for x in (str(r.get('rid') or ''), name, str(r.get('url') or '')) if x)))
    if not items:
        return head
    rest = len(capped) - len(items)
    return f'{head}: ' + ' / '.join(items) + (f' 외 {rest}건' if rest > 0 else '')

def format_summary(day, new_count, result, adapter_notes, manual_links=(), cap_titles=CAP_TITLES) -> str:
    recs = list(result.recommended)
    capped = list(getattr(result, 'capped', None) or [])
    head = f'[공고] {day[5:10]} 신규 {new_count}건 → 추천 {len(recs)}'
    repeats = getattr(result, 'repeats', 0) or 0
    if repeats:
        head += f' · 이미 추천 {repeats}'
    lines = [_rec_line(r, day) for r in recs]
    tail = []
    if result.model_failed:
        tail.append('사유 생략(모델 오류)')
    if recs:
        tail.append(' / '.join(list(adapter_notes) + [NOTE_HINT]))
    elif adapter_notes:
        tail.append(' / '.join(adapter_notes))
    tail += list(manual_links or ())

    def build(n_keep, n_cap):
        body = lines[:n_keep]
        if n_keep < len(lines):
            body = body + [f'… 외 {len(lines) - n_keep}건']
        cap = _cap_line(capped, n_cap)
        return '\n'.join([head] + body + ([cap] if cap else []) + tail)
    if isinstance(cap_titles, bool) or not isinstance(cap_titles, (int, float)) or (not cap_titles >= 0) or (cap_titles == float('inf')):
        cap_titles = CAP_TITLES
    n, k = (len(lines), min(int(cap_titles), len(capped)))
    text = build(n, k)
    while len(text) > LIMIT and (k > 0 or n > 0):
        if k > 0:
            k -= 1
        else:
            n -= 1
        text = build(n, k)
    return text[:LIMIT]

def format_failure(stage, err, auth) -> str:
    first = (err or '').strip().splitlines()[0] if (err or '').strip() else ''
    text = f'[공고] 실패: {stage} {first}'.rstrip()
    if auth:
        text += '\n복구: 터미널에서 claude 실행 → /login'
    return text

def scrub_secret(text, env) -> str:
    token = (env or {}).get('TELEGRAM_BOT_TOKEN')
    return text.replace(token, '***') if token else text

def send_telegram(text, env, urlopen=urllib.request.urlopen) -> None:
    if env.get('ENABLE_TELEGRAM') != 'true':
        raise NotifyError('Telegram is disabled')
    token = env['TELEGRAM_BOT_TOKEN']
    payload = {'chat_id': env['TELEGRAM_CHAT_ID'], 'text': scrub_secret(text, env), 'disable_web_page_preview': True}
    try:
        req = urllib.request.Request(f'https://api.telegram.org/bot{token}/sendMessage', data=json.dumps(payload, ensure_ascii=False).encode('utf-8'), headers={'Content-Type': 'application/json'}, method='POST')
        resp = urlopen(req, timeout=20)
        close = getattr(resp, 'close', None)
        if close:
            close()
    except Exception as e:
        raise NotifyError(scrub_secret(f'{type(e).__name__}: {e}', env)) from None
