import unittest
import tempfile
from pathlib import Path
from dataclasses import replace
from common import load_config
from sample_data import postings, ITW,KOFIA,KOREA,SNU,YONSEI,ZIG
from collect import inthiswork,kofia,korea,snu,yonsei,zighang
from state import Store
from run_daily import process,collect,main
import score

class WorkflowTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.store=Store(Path(self.tmp.name)/'test.db')
        self.addCleanup(self.store.close)
        self.cfg=load_config()
    def test_each_parser(self):
        rows=postings()
        self.assertEqual({p.source for p in rows},{'inthiswork','zighang','kofia','korea','snu','yonsei'})
        for p in rows:
            with self.subTest(source=p.source):
                self.assertEqual(p.company,'가상회사')
                self.assertIn('개발',p.title)
                self.assertTrue(p.body)
    def test_pipeline_and_repeat(self):
        first=process(postings(),self.cfg,self.store,'2030-01-01')
        self.assertEqual(len(first.recommended),1)
        self.assertEqual(len(self.store.seen_keys()),6)
        self.assertEqual(process(postings(),self.cfg,self.store,'2030-01-02').repeats,1)
    def test_repeat_window(self):
        rows=[replace(postings()[0],deadline=None)]
        self.assertEqual(len(process(rows,self.cfg,self.store,'2030-01-01').recommended),1)
        self.assertEqual(len(process(rows,self.cfg,self.store,'2030-02-02').recommended),1)
    def test_closed_and_score(self):
        p=postings()[0]
        self.assertEqual(process([replace(p,deadline='2029-12-31')],self.cfg,self.store,'2030-01-01').recommended,[])
        self.assertIsNotNone(score.score(replace(p,title='지원불가예시'),self.cfg,'2030-01-01').excluded)
    def test_fetch_wiring(self):
        for n in ('inthiswork','zighang','kofia','korea','snu','yonsei'): self.cfg[n]['enabled']=True
        self.cfg['kofia'].update(max_list_pages=1,delay_sec=0)
        self.cfg['zighang']['delay_sec']=0
        def get(url,cfg):
            if 'wp-json' in url:return ITW
            if 'sitemap-index' in url:return '<sitemapindex><sitemap><loc>https://example.invalid/sitemap-recruitment-1.xml</loc><lastmod>2030-01-01</lastmod></sitemap></sitemapindex>'
            if 'sitemap-recruitment' in url:return '<urlset><url><loc>https://example.invalid/recruitment/1</loc><lastmod>2030-01-01</lastmod></url></urlset>'
            if '/recruitment/' in url:return ZIG
            if 'list.do' in url:return '<div>회원사명</div><tbody><tr><td>1</td><td>가상회사</td><td><a href="view.do?seq=1">개발 신입</a></td><td>2030-01-01</td></tr></tbody>'
            if 'kofia' in url:return KOFIA
            if 'snu' in url:return SNU
            if 'yonsei' in url:return YONSEI
            raise AssertionError('Unknown fake URL')
        rows,notes=collect(self.cfg,self.store,'2030-01-01',get,lambda *a:KOREA)
        self.assertEqual(notes,[])
        self.assertEqual(len(rows),6)
    def test_live_gate(self):
        with self.assertRaises(SystemExit): main(['--live'])
        with self.assertRaises(SystemExit): main(['--send'])
    def test_disabled_collect(self):
        self.assertEqual(collect(self.cfg,self.store,'2030-01-01',lambda *a:self.fail(),lambda *a:self.fail()),([],[]))
