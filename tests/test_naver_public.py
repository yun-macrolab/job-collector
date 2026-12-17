import json
import tempfile
import unittest
from pathlib import Path
from datetime import datetime
from collect import naver_drive as nd
from state import Store

class CafeTests(unittest.TestCase):
    def test_local_receipt_privacy_retry(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/'browser_jobs_20300101_0900.json'
            obj=dict(checked_at='2030-01-01T09:00:00+09:00',sources=[dict(cafe='가상',board='예제',status='확인',posts_checked=1,note='')],jobs=[dict(cafe='가상',board='예제',article_id='1',url='https://cafe.naver.com/example/1?token=fake',members_only=True,company='가상회사',role='개발',employment='신입')])
            p.write_text(json.dumps(obj),encoding='utf-8')
            store=Store(Path(tmp)/'state.db')
            try:
                now=datetime(2030,1,1,10,tzinfo=nd.KST)
                batch=nd.local(store,p,now)
                self.assertEqual(len(batch.postings),1)
                self.assertEqual(batch.postings[0].url,'')
                self.assertNotIn('token',repr(batch))
                batch.commit(store)
                self.assertFalse(nd.local(store,p,now).postings)
                p.write_text('{}')
                self.assertFalse(nd.local(store,p,now).receipts)
            finally: store.close()

    def test_disabled_and_retry(self):
        self.assertFalse(nd.fetch(None,run=lambda *a: self.fail('external')).postings)
        calls=[]
        def run(*args):
            calls.append(1)
            if len(calls)<3: raise nd.TransientCLI('timeout')
            return {}
        self.assertEqual(nd.list_with_retry(run,[],[],sleep=lambda _:None),{})
        self.assertEqual(len(calls),3)
