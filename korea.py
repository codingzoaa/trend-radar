"""Korean public index snapshots. No post bodies or author data."""
import concurrent.futures, html, json, re, time, urllib.robotparser
import xml.etree.ElementTree as ET
from urllib.parse import urljoin, urlsplit
from radar_v2 import request, PREVIOUS, ROOT

sources = {
    '더쿠':'https://theqoo.net/hot',
    '디시':'https://gall.dcinside.com/board/lists/?id=dcbest',
    '보배드림':'https://www.bobaedream.co.kr/list?code=best',
    '루리웹':'https://bbs.ruliweb.com/best/all',
    '연합뉴스':'https://www.yna.co.kr/rss/news.xml',
    'SBS':'https://news.sbs.co.kr/news/SectionRssFeed.do?sectionId=01&plink=RSSREADER'
}
patterns = [
    r'<a href="(/hot/\d+)">([^<]+)</a>',
    r'<a href="(/board/view/\?id=dcbest&no=\d+[^"]*)"[^>]*>[^<]*(?:(?!</a>).)*?icon_b[^>]*></em>(.*?)</a>',
    r'<a class="bsubject"[^>]*href="([^"]+)"[^>]*>(.*?)</a>',
    r'<a class="subject_link[^"]*" href="(/best/[^"]+)">.*?<(?:strong|span) class="text_over">(.*?)</(?:strong|span)>'
]

def parse(name, raw):
    i=list(sources).index(name)
    if i<4:
        pairs=re.findall(patterns[i],raw.decode('utf8','replace'),re.S)
    else:
        pairs=[(x.findtext('link'),x.findtext('title')) for x in ET.fromstring(re.sub(rb'&(?=[a-zA-Z]+=)',b'&amp;',raw)).findall('.//item')]
    out={}
    for link,title in pairs:
        url=urljoin(sources[name],html.unescape((link or '').strip()))
        title=' '.join(html.unescape(re.sub('<[^>]+>','',title or '')).split())
        if title and link and urlsplit(url).hostname==urlsplit(sources[name]).hostname:
            out[url]=title[:150]
    return [[v,k] for k,v in list(out.items())[:30]]

def get(name):
    try:
        url=sources[name]
        rules=urllib.robotparser.RobotFileParser()
        rules.parse(request(urljoin(url,'/robots.txt')).decode('utf8','replace').splitlines())
        if not rules.can_fetch('TrendRadar',url): return []
        return parse(name,request(url))
    except Exception as e:
        print(name,type(e).__name__)
        return []

def build(report):
    now=int(time.time())
    try:
        old=json.loads(request(PREVIOUS.replace('latest.json','kr.json')+'?t='+str(now)))
        history=[x for x in old['history'] if 0<now-x['at']<86400]
    except Exception:
        history=[]
    with concurrent.futures.ThreadPoolExecutor(6) as pool:
        rows=dict(zip(sources,pool.map(get,sources)))
    rows['Google']=[[x['title'],x['url'],x.get('traffic')] for x in report.get('trends',{}).get('KR',{}).get('items',[])]
    if any(rows.values()):
        history.append(dict(at=now,rows=rows))
    print('KR', {k:len(v) for k,v in rows.items()})
    (ROOT/'site/data/kr.json').write_text(json.dumps(dict(at=now,history=history[-48:]),ensure_ascii=False))
