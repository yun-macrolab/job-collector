"""Synthetic, deterministic offline example."""
import ssl
import socket
def blocked(*args, **kwargs):
    raise RuntimeError('Offline example: network blocked')
socket.socket = blocked
socket.create_connection = blocked
from types import SimpleNamespace
from common import Posting, load_config
from dedup import group_duplicates
from score import score, is_candidate
from notify import format_summary
import deadline

def run():
    cfg = load_config()
    def posting(i, end):
        return Posting('sample', str(i), 'https://example.invalid/jobs/demo',
                       '가상회사', '개발 신입 채용', '신입 개발 담당자를 모집합니다.',
                       '2030-01-01', end, '신입', '', None)
    posts = [posting(1, '2030-01-07'), posting(2, '2030-01-07'), posting(3, '2029-12-31')]
    active = [p for p in posts if not deadline.date_part(p.deadline) or deadline.date_part(p.deadline) >= '2030-01-01']
    recs = []
    for group in group_duplicates(active):
        p = group[0]
        result = score(p, cfg, '2030-01-01')
        if is_candidate(result, cfg):
            recs.append(dict(rid=len(recs)+1,company=p.company,title=p.title,deadline=p.deadline,reason='가상 규칙 평가',risks=result.flags))
    return format_summary('2030-01-01',len(posts),SimpleNamespace(recommended=recs,model_failed=False),[])
if __name__ == '__main__':
    print(run())
