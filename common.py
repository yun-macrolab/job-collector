
import json
import os
import re
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from typing import Optional
import deadline as _deadline
ROOT = Path(__file__).resolve().parent

def load_config(path=None) -> dict:
    path = Path(path) if path is not None else ROOT / 'config.example.json'
    return json.loads(path.read_text(encoding='utf-8'))

def manual_link_lines(cfg: dict) -> list:
    out = []
    for item in (cfg or {}).get('manual_links') or []:
        if not isinstance(item, dict):
            continue
        label, url = (str(item.get('label') or '').strip(), str(item.get('url') or '').strip())
        if url:
            out.append(f'직접 확인: {label} {url}' if label else f'직접 확인: {url}')
    return out

def cfg_int(cfg: dict, key: str, default: int) -> int:
    v = (cfg or {}).get(key)
    if isinstance(v, bool) or not isinstance(v, (int, float)) or v != v or (v < 0) or (v == float('inf')):
        return default
    return int(v)

def today() -> str:
    return date.today().isoformat()

def parse_deadline(text: Optional[str]) -> Optional[str]:
    return _deadline.date_part(_deadline.parse(text, mode='field'))
SOURCE_LABEL = {'inthiswork': '인디스워크', 'zighang': '직행', 'kofia': '금투협', 'korea': '고려대', 'snu': '서울대', 'yonsei': '연세대'}
_HOSTS = {'inthiswork.com': 'inthiswork', 'zighang.com': 'zighang', 'kofia.or.kr': 'kofia', 'job.korea.ac.kr': 'korea', 'career.snu.ac.kr': 'snu', 'career.yonsei.ac.kr': 'yonsei'}

def source_label(key_or_url) -> str:
    s = str(key_or_url or '')
    m = re.match('https?://([^/]+)', s)
    if m:
        host = m.group(1).lower()
        return next((SOURCE_LABEL[v] for k, v in _HOSTS.items() if host == k or host.endswith('.' + k)), '')
    return SOURCE_LABEL.get(s.split(':', 1)[0], '')

@dataclass
class Posting:
    source: str
    source_id: str
    url: str
    company: str
    title: str
    body: str
    posted_at: Optional[str]
    deadline: Optional[str]
    employment_raw: str
    region: str
    origin_url: Optional[str]

    @property
    def key(self) -> str:
        return f'{self.source}:{self.source_id}'
