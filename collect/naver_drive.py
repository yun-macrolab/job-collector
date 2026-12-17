"""Opt-in, read-only Orca inbox. Remote strings are data, never commands.

No source prose is retained. Private article links live only in inbox_links.
"""
import hashlib
import json
import os
import re
import subprocess
import tempfile
import time
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import urlsplit, parse_qs

from common import Posting, ROOT

KST = timezone(timedelta(hours=9))
MAX_BYTES = 512_000
MAX_FILES = 50
MAX_JOBS = 500
TOTAL_BYTES = 2_000_000
TOTAL_SECONDS = 90
FILE_SECONDS = 12
FIELDS = set('cafe board article_id url other_urls members_only posted_date company title role employment eligibility work_location posting_id employer_url deadline_type deadline_date deadline_time deadline_evidence fit_reason needs_review change'.split())


def digest(value):
    return hashlib.sha256(json.dumps(value, ensure_ascii=False, sort_keys=True).encode()).hexdigest()


def text(value, limit=120, nullable=False):
    if value is None and nullable:
        return ''
    if not isinstance(value, str) or not value or len(value) > limit:
        raise ValueError('field')
    if any(ord(c) < 32 or ord(c) == 127 or c in '\u202a\u202b\u202d\u202e\u2066\u2067\u2068\u2069' for c in value):
        raise ValueError('control')
    return value


def label(value):
    if value is None or value == '':
        return ''
    value = text(value, nullable=True)
    # Short structured labels only; drop contacts and syntax, never retain prose.
    if '@' in value or re.search(r'\d[\d -]{6,}\d|https?[:/]', value):
        raise ValueError('contact')
    if not re.fullmatch(r'[\w가-힣 ()·.,/+&-]*', value):
        raise ValueError('label')
    return value


def article(value):
    u = urlsplit(text(value, 600))
    if u.scheme != 'https' or u.netloc not in ('cafe.naver.com', 'm.cafe.naver.com'):
        raise ValueError('url')
    m = re.fullmatch(r'/([A-Za-z0-9_]+)/([0-9]+)', u.path)
    if m:
        return f'https://cafe.naver.com/{m[1]}/{m[2]}', m[2]
    m = re.fullmatch(r'/f-e/cafes/([0-9]+)/articles/([0-9]+)/?', u.path)
    if m:
        return f'https://cafe.naver.com/f-e/cafes/{m[1]}/articles/{m[2]}', m[2]
    m = re.fullmatch(r'/ca-fe/web/cafes/([0-9]+)/articles/([0-9]+)', u.path)
    if not m:
        m = re.fullmatch(r'/ca-fe/web/cafes/([0-9]+)/articles/([0-9]+)/?', u.path)
    if m:
        return f'https://cafe.naver.com/ca-fe/web/cafes/{m[1]}/articles/{m[2]}', m[2]
    if u.path in ('/ArticleRead.nhn', '/ArticleRead.nhn/'):
        q = parse_qs(u.query)
        club, aid = q.get('clubid', [''])[0], q.get('articleid', [''])[0]
        if club.isdigit() and aid.isdigit():
            return f'https://cafe.naver.com/ca-fe/web/cafes/{club}/articles/{aid}', aid
    raise ValueError('article')


def date_value(value):
    if value is None:
        return None
    if not isinstance(value, str) or not re.fullmatch(r'\d{4}-\d{2}-\d{2}', value):
        raise ValueError('date')
    return datetime.strptime(value, '%Y-%m-%d').date().isoformat()


def decode(raw, name, now):
    obj = json.loads(raw)
    if not isinstance(obj, dict) or not {'checked_at', 'sources', 'jobs'} <= obj.keys():
        raise ValueError('schema')
    checked = datetime.fromisoformat(obj['checked_at'])
    if checked.utcoffset() != timedelta(hours=9) or checked > now + timedelta(minutes=5):
        raise ValueError('clock')
    if name != checked.strftime('browser_jobs_%Y%m%d_%H%M.json'):
        raise ValueError('name')
    sources, jobs = obj['sources'], obj['jobs']
    if not isinstance(sources, list) or not 1 <= len(sources) <= 100 or not isinstance(jobs, list) or len(jobs) > MAX_JOBS:
        raise ValueError('size')
    states, boards = set(), set()
    for s in sources:
        if not isinstance(s, dict) or not {'cafe', 'board', 'status', 'posts_checked', 'note'} <= s.keys():
            raise ValueError('source')
        boards.add((text(s['cafe']), text(s['board'])))
        if s['status'] not in ('확인', '해당 공고 없음', '일부 확인', '미확인'):
            raise ValueError('status')
        if type(s['posts_checked']) is not int or not 0 <= s['posts_checked'] <= 100000:
            raise ValueError('count')
        text(s['note'], 1000, True) if s['note'] else None
        states.add(s['status'])
    result, links = [], []
    rejected = 0
    for j in jobs:
        try:
            if not isinstance(j, dict) or not {'cafe', 'board', 'article_id', 'url'} <= j.keys() or (j['cafe'], j['board']) not in boards:
                raise ValueError('job')
            j = {**dict.fromkeys(FIELDS), **j}
            j['other_urls'] = j['other_urls'] or []
            j['needs_review'] = j['needs_review'] or []
            url, aid = article(j['url'])
            if str(j['article_id']) != aid or type(j['members_only']) not in (bool, type(None)):
                raise ValueError('identity')
            if not isinstance(j['other_urls'], list) or len(j['other_urls']) > 20:
                raise ValueError('links')
            for other in j['other_urls']:
                article(other)
            if not isinstance(j['needs_review'], list) or len(j['needs_review']) > 30:
                raise ValueError('review')
            for key in ('eligibility', 'deadline_evidence', 'fit_reason', 'change'):
                if j[key] is not None:
                    text(j[key], 2000)
            company, role, employment = label(j['company']), label(j['role']), label(j['employment'])
            if j.get('title'):
                text(j['title'], 500)  # validate structure; never retain title prose
            posted, end = date_value(j['posted_date']), date_value(j['deadline_date'])
            if j['deadline_type'] not in ('날짜 지정', '상시', '수시', '채용 시 마감', '미상', None):
                raise ValueError('deadline')
            if j['deadline_type'] != '날짜 지정':
                end = j['deadline_type'] if j['deadline_type'] in ('상시', '수시', '채용 시 마감') else None
            if j['deadline_time'] is not None:
                t = text(j['deadline_time'], 5)
                datetime.strptime(t, '%H:%M')
                if not re.fullmatch(r'\d\d:\d\d', t) or j['deadline_type'] != '날짜 지정' or not end:
                    raise ValueError('time')
                end += ' ' + t
            private = j['members_only'] is not False
            access = '회원 전용' if j['members_only'] is True else '공개 여부 미확인' if private else '공개'
            evidence = url
            employer = j.get('employer_url')
            if isinstance(employer, str):
                u = urlsplit(employer)
                if u.scheme == 'https' and u.hostname and not u.username and not u.password and not u.query and not u.fragment:
                    evidence = employer
            identity = digest([evidence, company, role, employment])
            sid = identity + '.' + digest([company, role, employment, end])[:16]
            p = Posting('naver', sid, '' if private else url, company,
                        f'{role or "직무 미상"} {employment or "고용 미상"} (네이버 카페 {access})',
                        f'{role} {employment}', posted, end, employment, '', None)
            result.append(p)
            links.append((p.key, url))
        except (ValueError, TypeError, KeyError, AttributeError):
            rejected += 1
    status = '미확인' if '미확인' in states else '일부 확인' if '일부 확인' in states else f'확인 {len(result)}건'
    if checked.date() < now.date():
        status += ' (지연 도착)'
    if rejected:
        status += f' (행 오류 미확인 {rejected}건)'
    return result, links, status


def cli_path():
    # Scheduled tasks need no terminal-specific environment variables.
    candidate = Path(os.environ.get('JOBS_NAVER_CLI', ''))
    if not candidate.is_file():
        raise OSError('cli unavailable')
    return str(candidate)


class CLIPathError(OSError): pass
class CLIStartError(OSError): pass
class CLIResponseError(ValueError): pass
class CLICommandError(OSError): pass


def invoke(args, timeout):
    try:
        executable = cli_path()
    except OSError:
        raise CLIPathError() from None
    with tempfile.TemporaryFile() as output:
        try:
            proc = subprocess.Popen([executable, *args, '--environment', 'local', '--json'],
                                    stdout=output, stderr=subprocess.DEVNULL,
                                    creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
        except OSError:
            raise CLIStartError() from None
        try:
            proc.wait(timeout=timeout)
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.wait()
            raise
        output.seek(0)
        raw = output.read(MAX_BYTES + 1)
    if len(raw) > MAX_BYTES:
        raise CLIResponseError()
    try:
        obj = json.loads(raw)
        if not isinstance(obj, dict):
            raise ValueError()
    except ValueError:
        raise CLIResponseError() from None
    if proc.returncode or obj.get('ok') is False:
        code = str(obj.get('error', {}).get('code', '')) if isinstance(obj.get('error'), dict) else ''
        if code in ('runtime_unavailable', 'timeout', 'network_error', 'rate_limited', 'server_error'):
            raise TransientCLI(code)
        raise PermissionError() if any(x in code.lower() for x in ('auth', 'account', 'permission')) else CLICommandError()
    if not isinstance(obj.get('result'), dict):
        raise CLIResponseError()
    return obj['result']


class TransientCLI(OSError):
    pass


def list_with_retry(run, args, notes, sleep=time.sleep):
    started = time.monotonic()
    for attempt in range(1, 4):
        try:
            result = run(args, min(FILE_SECONDS, max(.1, 40 - (time.monotonic() - started))))
            notes.append(f'카페 진단 list ok 시도 {attempt} 소요 {int(time.monotonic()-started)}초')
            return result
        except (TransientCLI, subprocess.TimeoutExpired) as error:
            kind = 'timeout' if isinstance(error, subprocess.TimeoutExpired) else str(error)
            if kind not in ('runtime_unavailable','timeout','network_error','rate_limited','server_error'):
                kind = 'unknown'
            notes.append(f'카페 진단 list {kind} 시도 {attempt} 소요 {int(time.monotonic()-started)}초')
            if attempt == 3 or time.monotonic() - started >= 36:
                raise
            sleep(2)


@dataclass
class Batch:
    postings: list = field(default_factory=list)
    notes: list = field(default_factory=list)
    receipts: list = field(default_factory=list)
    links: list = field(default_factory=list)
    telegram: dict = field(default_factory=dict)
    evidence: dict = field(default_factory=dict)

    def merge(self, found):
        """Only exact public posting URL plus company, division and employment evidence."""
        remaining = []
        for p in self.postings:
            ev = self.evidence.get(p.key)
            hits = [q for q in found if p.url and ev and ev[0] in (q.url, q.origin_url)
                    and p.company and p.company == q.company and ev[1]
                    and ev[1] in q.title and p.employment_raw
                    and p.employment_raw == q.employment_raw]
            if len(hits) == 1:
                q = hits[0]
                if '(네이버 카페)' not in q.title:
                    q.title += ' (네이버 카페)'
                self.telegram.setdefault(q.key, []).extend(self.telegram.get(p.key, []))
                self.telegram[q.key].insert(0, '공개 공고: ' + ev[0])
            else:
                remaining.append(p)
        return remaining

    def notification(self, result, personal=False):
        import copy
        result = copy.deepcopy(result)
        result.recommended=[r for r in result.recommended if personal or not (r['key'].startswith('naver:') and not r.get('url'))]
        for row in result.recommended + list(getattr(result,'capped',[]) or []):
            links = self.telegram.get(row['key'], [])
            if personal and row['key'].startswith('naver:'):
                links=[url for key,url in self.links if key==row['key']]
            if links:
                row['cafe_telegram_links'] = list(dict.fromkeys(links))
        return result

    def commit(self, store):
        if not self.receipts and not self.links:
            return
        store.conn.execute('CREATE TABLE IF NOT EXISTS inbox_done (digest TEXT PRIMARY KEY)')
        store.conn.execute('CREATE TABLE IF NOT EXISTS inbox_links (key TEXT PRIMARY KEY, url TEXT)')
        store.conn.executemany('INSERT OR IGNORE INTO inbox_done VALUES (?)', [(x,) for x in self.receipts])
        store.conn.executemany('INSERT OR REPLACE INTO inbox_links VALUES (?, ?)', self.links)
        store.conn.commit()


def fetch(store, now=None, run=invoke, config_path=None):
    batch = Batch()
    path = config_path
    if not path or os.environ.get('JOBS_NAVER_DISABLED') == '1':
        return batch
    now = now or datetime.now(KST)
    start, total = time.monotonic(), 0
    stage = 'config'
    try:
        if not Path(path).exists():
            return batch
        cfg = json.loads(Path(path).read_text(encoding='utf-8-sig'))
        if cfg.get('enabled') is not True:
            return batch
        account, folder = text(cfg['account'], 200), text(cfg['folder_id'])
        if not re.fullmatch(r'[A-Za-z0-9_-]+', folder) or not re.fullmatch(r'[^\s@]+@[^\s@]+', account):
            raise ValueError('config')
        stage = 'list'
        listing = list_with_retry(run, ['drive', 'list', folder, '--account', account, '--limit', '50'], batch.notes)
        stage = 'scope'
        if listing.get('account') != account or listing.get('folder', {}).get('id') != folder:
            raise ValueError('scope')
        files = listing['files']
        if not isinstance(files, list):
            raise ValueError('listing')
        pages = set()
        while listing.get('nextPageToken') and len(files) < 500 and time.monotonic() - start < 30:
            token = text(listing['nextPageToken'], 2000)
            if token in pages:
                break
            pages.add(token)
            stage = 'page'
            listing = list_with_retry(run, ['drive', 'list', folder, '--account', account, '--limit', '50', '--page', token], batch.notes)
            if listing.get('account') != account or listing.get('folder', {}).get('id') != folder or not isinstance(listing.get('files'), list):
                raise ValueError('scope')
            files.extend(listing['files'])
        done = set()
        if store.conn.execute("SELECT 1 FROM sqlite_master WHERE name='inbox_done'").fetchone():
            done = {r[0] for r in store.conn.execute('SELECT digest FROM inbox_done')}
        if len(files) >= MAX_FILES or listing.get('nextPageToken'):
            batch.notes.append('네이버 카페 조회 상한: 추가 파일 확인 필요')
        if not files:
            batch.notes.append('네이버 카페 아직 미도착')
        stage = 'temporary'
        with tempfile.TemporaryDirectory(prefix='jobs-naver-') as tmp:
            target = Path(tmp) / 'input.json'
            downloads = 0
            for f in sorted(files, key=lambda item: str(item.get('name', '')) if isinstance(item, dict) else ''):
                if time.monotonic() - start >= TOTAL_SECONDS or total >= TOTAL_BYTES:
                    batch.notes.append('네이버 카페 총 상한 초과')
                    break
                try:
                    name, fid = f['name'], f['id']
                    if not re.fullmatch(r'browser_jobs_\d{8}_\d{4}\.json', name):
                        continue
                    if not re.fullmatch(r'[A-Za-z0-9_-]{1,200}', fid):
                        raise ValueError('id')
                    if f.get('mimeType') != 'application/json' or f.get('shortcutDetails') or f.get('trashed'):
                        raise ValueError('type')
                    if 'parents' in f and f['parents'] != [folder]:
                        raise ValueError('parent')
                    if type(f.get('modifiedAt')) is not int or f['modifiedAt'] < 0:
                        raise ValueError('version')
                    version = digest([fid, name, f['modifiedAt'], f.get('size')])
                    if version and version in done:
                        continue
                    if downloads >= MAX_FILES:
                        batch.notes.append('네이버 카페 다운로드 상한 초과')
                        break
                    size = int(f['size'])
                    if not 0 < size <= MAX_BYTES or total + size > TOTAL_BYTES:
                        raise ValueError('size')
                    total += size
                    downloads += 1
                    target.unlink(missing_ok=True)
                    downloaded = run(['drive', 'read', '--download', fid, '--out', str(target), '--account', account],
                        min(FILE_SECONDS, max(.1, TOTAL_SECONDS - (time.monotonic() - start))))
                    meta = downloaded['file']
                    if any(meta.get(k) != f.get(k) for k in ('id', 'name', 'mimeType', 'size', 'modifiedAt')):
                        raise ValueError('changed')
                    if downloaded.get('name') != name or Path(downloaded['savedTo']).resolve() != target.resolve():
                        raise ValueError('destination')
                    if 'parents' in meta and meta['parents'] != [folder]:
                        raise ValueError('parent')
                    if target.is_symlink() or target.stat().st_size != size:
                        raise ValueError('download')
                    raw = target.read_bytes()
                    receipt = digest([name, hashlib.sha256(raw).hexdigest()])
                    if receipt in done:
                        if version:
                            batch.receipts.append(version)
                        continue
                    posts, links, status = decode(raw, name, now)
                    jobs = json.loads(raw)['jobs']
                    valid_jobs = []
                    for job in jobs:
                        single = dict(json.loads(raw), jobs=[job])
                        if decode(json.dumps(single), name, now)[0]:
                            valid_jobs.append({**dict.fromkeys(FIELDS), **job})
                    for p, j, (_, url) in zip(posts, valid_jobs, links):
                        if j['members_only'] is False:
                            suffix = '회원 전용' if j['members_only'] else '공개'
                            batch.telegram.setdefault(p.key, []).append(f'네이버 카페 {suffix}: {url}')
                        employer = j.get('employer_url')
                        if isinstance(employer, str):
                            u = urlsplit(employer)
                            if u.scheme == 'https' and u.hostname and not u.username and not u.password and not u.query and not u.fragment:
                                batch.evidence[p.key] = (employer, label(j['role']))
                    batch.postings.extend(posts)
                    batch.links.extend(links)
                    if '행 오류' not in status:
                        batch.receipts.append(receipt)
                        if version:
                            batch.receipts.append(version)
                        done.add(receipt)
                    batch.notes.append('네이버 카페 ' + status)
                except subprocess.TimeoutExpired:
                    batch.notes.append('네이버 카페 파일 시간 초과 (재시도 대기)')
                except PermissionError:
                    batch.notes.append('네이버 카페 인증 실패 (재시도 대기)')
                except (ValueError, OSError, KeyError, TypeError, OverflowError, AttributeError, RecursionError) as error:
                    batch.notes.append(f'카페 진단 download {type(error).__name__}')
                    batch.notes.append('네이버 카페 잘못된 JSON/파일 (재시도 대기)')
    except PermissionError:
        batch.notes.append('네이버 카페 인증 실패')
    except subprocess.TimeoutExpired:
        batch.notes.append('네이버 카페 조회 시간 초과')
    except (ValueError, OSError, KeyError, TypeError, AttributeError) as error:
        batch.notes.append(f'카페 진단 {stage} {type(error).__name__} 소요 {int(time.monotonic()-start)}초')
        batch.notes.append('네이버 카페 연결/설정/조회 검증 실패')
    batch.notes = list(dict.fromkeys(batch.notes))
    # Files are processed oldest first. Keep the latest revision per division;
    # separate divisions and unrelated articles never collapse by title alone.
    latest = {p.key.split('.')[0]: p for p in batch.postings}
    batch.postings = list(latest.values())
    return batch


def local(store, path, now=None):
    """Read only an explicitly selected file or direct directory children."""
    batch = Batch()
    now = now or datetime.now(KST)
    root = Path(path)
    if root.is_symlink():
        batch.notes.append('네이버 카페 입력 경로 거부')
        return batch
    files = sorted(root.glob('browser_jobs_*.json')) if root.is_dir() else [root]
    done = set()
    if store.conn.execute("SELECT 1 FROM sqlite_master WHERE name='inbox_done'").fetchone():
        done = {r[0] for r in store.conn.execute('SELECT digest FROM inbox_done')}
    total = 0
    for f in files[:MAX_FILES]:
        try:
            if f.is_symlink() or not f.is_file() or f.stat().st_size > MAX_BYTES:
                raise ValueError()
            raw = f.read_bytes()
            total += len(raw)
            if len(raw) > MAX_BYTES or total > TOTAL_BYTES:
                raise ValueError()
            receipt = digest([f.name, hashlib.sha256(raw).hexdigest()])
            if receipt in done:
                continue
            posts, links, status = decode(raw, f.name, now)
            for job in json.loads(raw)['jobs']:
                one, _, _ = decode(json.dumps(dict(json.loads(raw),jobs=[job])),f.name,now)
                if one and one[0].url:
                    employer=job.get('employer_url')
                    if isinstance(employer,str):
                        u=urlsplit(employer)
                        if u.scheme=='https' and u.hostname and not u.username and not u.password and not u.query and not u.fragment:
                            batch.evidence[one[0].key]=(employer,label(job.get('role')))
            batch.postings.extend(posts)
            batch.links.extend(links)
            batch.notes.append('네이버 카페 ' + status)
            if '행 오류' not in status:
                batch.receipts.append(receipt)
                done.add(receipt)
        except (ValueError, OSError, TypeError, KeyError, AttributeError, RecursionError):
            batch.notes.append('네이버 카페 입력 검증 실패 (재시도 대기)')
    batch.postings = list({p.key.split('.')[0]: p for p in batch.postings}.values())
    return batch
