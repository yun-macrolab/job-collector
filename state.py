
import json
import sqlite3
from pathlib import Path
from common import Posting
_REC_COLS = ['rid', 'day', 'key', 'company', 'title', 'url', 'origin_url', 'deadline', 'score', 'industry', 'role', 'employment', 'reason', 'risks', 'body', 'status', 'alt_urls', 'already_applied_company']
_ADDED_COLS = {'alt_urls': 'TEXT', 'already_applied_company': 'INTEGER'}
_JSON_COLS = ('risks', 'alt_urls')

class Store:

    def __init__(self, path: Path):
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        self.conn = sqlite3.connect(str(path))
        self.conn.row_factory = sqlite3.Row
        self.conn.execute('CREATE TABLE IF NOT EXISTS seen(key TEXT PRIMARY KEY, url TEXT, first_seen TEXT)')
        self.conn.execute('CREATE TABLE IF NOT EXISTS recommend(rid TEXT PRIMARY KEY, day TEXT, key TEXT, company TEXT, title TEXT, url TEXT, origin_url TEXT, deadline TEXT, score INTEGER, industry TEXT, role TEXT, employment TEXT, reason TEXT, risks TEXT, body TEXT, status TEXT)')
        for col, typ in _ADDED_COLS.items():
            try:
                self.conn.execute(f'ALTER TABLE recommend ADD COLUMN {col} {typ}')
            except sqlite3.OperationalError:
                pass
        self.conn.commit()

    def seen_keys(self) -> set:
        return {r[0] for r in self.conn.execute('SELECT key FROM seen')}

    def seen_urls(self) -> set:
        return {r[0] for r in self.conn.execute('SELECT url FROM seen') if r[0]}

    def mark_seen(self, postings: list, day: str):
        self.conn.executemany('INSERT OR IGNORE INTO seen(key, url, first_seen) VALUES (?, ?, ?)', [(p.key, p.url, day) for p in postings])
        self.conn.commit()

    def mark_seen_urls(self, urls: list, day: str):
        self.conn.executemany('INSERT OR IGNORE INTO seen(key, url, first_seen) VALUES (?, ?, ?)', [(f"zighang-miss:{u.rstrip('/').rsplit('/', 1)[-1]}", u, day) for u in urls])
        self.conn.commit()

    def next_rid(self, day: str) -> str:
        n = self.conn.execute("SELECT COUNT(*) FROM recommend WHERE day = ? AND rid LIKE 'R-%'", (day,)).fetchone()[0]
        mmdd = day[5:7] + day[8:10]
        prefix = f'R-{mmdd}-'
        while self.conn.execute('SELECT 1 FROM recommend WHERE rid = ?', (f'{prefix}{n + 1:02d}',)).fetchone():
            n += 1
        return f'{prefix}{n + 1:02d}'

    def save_recommend(self, row: dict):
        data = {c: row.get(c) for c in _REC_COLS}
        for c in _JSON_COLS:
            if not isinstance(data[c], (str, type(None))):
                data[c] = json.dumps(data[c], ensure_ascii=False)
        if data['already_applied_company'] is not None:
            data['already_applied_company'] = int(bool(data['already_applied_company']))
        self.conn.execute(f"INSERT OR REPLACE INTO recommend({', '.join(_REC_COLS)}) VALUES ({', '.join('?' * len(_REC_COLS))})", [data[c] for c in _REC_COLS])
        self.conn.commit()

    @staticmethod
    def _to_dict(r) -> dict:
        d = dict(r)
        for c in _JSON_COLS:
            if d.get(c):
                try:
                    d[c] = json.loads(d[c])
                except ValueError:
                    pass
        d['alt_urls'] = d.get('alt_urls') or []
        d['already_applied_company'] = bool(d.get('already_applied_company'))
        return d

    def get_recommend(self, rid: str):
        r = self.conn.execute('SELECT * FROM recommend WHERE rid = ?', (rid,)).fetchone()
        return self._to_dict(r) if r else None

    def list_day(self, day: str) -> list:
        return [self._to_dict(r) for r in self.conn.execute('SELECT * FROM recommend WHERE day = ? ORDER BY rid', (day,))]

    def recommended_since(self, since_day: str) -> list:
        return [self._to_dict(r) for r in self.conn.execute("SELECT * FROM recommend WHERE rid LIKE 'R-%' AND day >= ? ORDER BY day DESC, rid DESC", (since_day,))]

    def close(self):
        self.conn.close()
