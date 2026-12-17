import json
import tempfile
import unittest
from pathlib import Path
from datetime import datetime
from types import SimpleNamespace
from collect import naver_drive as nd
from state import Store
from common import Posting
import notify, run_daily

class Integration(unittest.TestCase):
    def test_private_rule_repeat_and_no_ai(self):
        from common import load_config
        import llm
        cfg=load_config(); cfg['enable_ai']=True
        original=llm.run_claude
        def forbidden(*a,**k): self.fail('Cafe input reached AI')
        llm.run_claude=forbidden
        try:
            with tempfile.TemporaryDirectory() as tmp:
                store=Store(Path(tmp)/'test.db')
                try:
                    p=Posting('naver','example.rev1','','가상회사','개발 신입 (네이버 카페 회원 전용)','개발 신입',None,None,'신입','',None)
                    first=run_daily.process([p],cfg,store,'2030-01-01')
                    self.assertEqual(len(first.recommended),1)
                    self.assertFalse(nd.Batch().notification(first).recommended)
                    p.source_id='example.rev2'
                    self.assertFalse(run_daily.process([p],cfg,store,'2030-01-02').recommended)
                finally: store.close()
        finally: llm.run_claude=original

    def test_drive_matrix(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp); cfg=root/'config.json'
            cfg.write_text(json.dumps(dict(enabled=True,account='sample@example.invalid',folder_id='example')))
            store=Store(root/'db.sqlite')
            name='browser_jobs_20300101_0900.json'
            job=dict(cafe='예제',board='예제',article_id='1',url='https://cafe.naver.com/example/1',members_only=True,company='가상회사',role='개발',employment='신입')
            obj=dict(checked_at='2030-01-01T09:00:00+09:00',sources=[dict(cafe='예제',board='예제',status='확인',posts_checked=1,note='')],jobs=[job])
            now=datetime(2030,1,1,10,tzinfo=nd.KST)
            mode=['ok']; calls=[]
            def run(args,timeout):
                calls.append(args[1]); raw=json.dumps(obj).encode()
                meta=dict(id='example',name=name,mimeType='application/json',size=len(raw),modifiedAt=1,parents=['example'])
                if args[1]=='list':
                    if mode[0]=='auth': raise PermissionError()
                    return dict(account='wrong' if mode[0]=='account' else 'sample@example.invalid',folder={'id':'wrong' if mode[0]=='folder' else 'example'},files=[meta,meta])
                target=Path(args[args.index('--out')+1]); target.write_bytes(raw)
                if mode[0]=='changed': meta['modifiedAt']=2
                if mode[0]=='short': target.write_bytes(b'{}')
                return dict(file=meta,name=name,savedTo=str(target))
            try:
                for bad in ('account','folder','auth','changed','short'):
                    mode[0]=bad
                    self.assertFalse(nd.fetch(store,now,run,cfg).receipts)
                mode[0]='ok'; batch=nd.fetch(store,now,run,cfg)
                self.assertEqual(len(batch.postings),1)
                row=dict(key=batch.postings[0].key,url='',company='가상회사',title='개발')
                result=SimpleNamespace(recommended=[row],capped=[])
                self.assertFalse(batch.notification(result).recommended)
                self.assertIn('/example/1',batch.notification(result,True).recommended[0]['cafe_telegram_links'][0])
                batch.commit(store); self.assertFalse(nd.fetch(store,now,run,cfg).postings)
                obj['jobs'].append({})
                retry=nd.fetch(store,now,run,cfg)
                self.assertFalse(retry.receipts)
            finally: store.close()

    def test_merge_requires_public_evidence(self):
        p=Posting('naver','test','https://cafe.naver.com/example/1','가상회사','개발','개발',None,None,'신입','',None)
        q=Posting('example','test','https://example.invalid/job','가상회사','개발 신입','',None,None,'신입','',None)
        b=nd.Batch(postings=[p],evidence={p.key:(q.url,'개발')})
        self.assertEqual(b.merge([q]),[])
        p.url=''; self.assertEqual(b.merge([q]),[p])

    def test_modes_and_recipient(self):
        with self.assertRaises(SystemExit): run_daily.main(['--naver-json','example','--naver-drive-config','example'])
        self.assertFalse(notify.verified_personal({},{}))
        cfg=dict(allow_private_cafe=True,private_cafe_chat_id='1')
        env=dict(ENABLE_TELEGRAM='true',TELEGRAM_CHAT_ID='1',TELEGRAM_BOT_TOKEN='fake')
        class Response:
            def read(self,n): return b'{"ok":true,"result":{"id":1,"type":"private"}}'
            def close(self): pass
        self.assertTrue(notify.verified_personal(cfg,env,urlopen=lambda *a,**k:Response()))
        env['TELEGRAM_CHAT_ID']='2'
        with self.assertRaises(notify.NotifyError): notify.verified_personal(cfg,env)
