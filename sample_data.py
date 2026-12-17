"""Entirely fictional responses; no captured pages."""
import json
from common import Posting
from collect import inthiswork,kofia,korea,snu,yonsei,zighang,univ
ITW=json.dumps([dict(id=1,date='2030-01-01',link='https://example.invalid/1',title={'rendered':'가상회사 | 개발 신입'},content={'rendered':'신입 개발<br>마감: 2030-01-07'})],ensure_ascii=False)
KOFIA='<th>제목</th><td>개발 신입</td><th>회원사명</th><td>가상회사</td><div id="write">신입 개발<br>마감: 2030-01-07<div id="confirm1">'
KOREA='<div class="rcrt_wrap"><div class="rcrt_cont"><span class="rcrt_label">채용</span><a href="view.do?dataSeq=1"><p class="tit"><span class="comp_name">가상회사</span>개발 신입</p><span class="date">2030-01-01</span></a></div>'
SNU='<div class="cont tab_cont" id="noti1"><li class="swiper-slide"><a href="/view?id=1" class="tit">[가상회사] 개발 신입</a><span class="date">2030-01-07</span></li></div>'
YONSEI='<div class="swiper-wrapper"><a href="findCampRcrtInfo.do?rcrtSeq=1"><h3>[가상회사] 개발 신입</h3><p>[채용/신입] 2030-01-07</p></a></div>'
ZIG='<script type="application/ld+json">'+json.dumps({'@type':'JobPosting','title':'개발 신입','hiringOrganization':{'name':'가상회사'},'description':'신입 개발','datePosted':'2030-01-01','validThrough':'2030-01-07'},ensure_ascii=False)+'</script>'

def postings():
    rows=inthiswork.parse_posts(ITW)
    rows.append(kofia.parse_detail(KOFIA,{'id':'1','href':'https://example.invalid/2'}))
    for mod,raw in ((korea,KOREA),(snu,SNU),(yonsei,YONSEI)):
        rows.extend(univ.to_posting(mod.SOURCE,r) for r in mod.parse_list(raw))
    rows.append(zighang.parse_jobposting(ZIG,'https://example.invalid/recruitment/1'))
    for p in rows: p.url='https://example.invalid/'+p.source
    return rows
