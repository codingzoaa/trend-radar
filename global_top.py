"""Source-balanced editorial discovery list, not a cross-platform popularity score."""
import json,re,unicodedata
from datetime import datetime,timezone,timedelta
from email.utils import parsedate_to_datetime
from pathlib import Path
from urllib.parse import urlsplit,parse_qs
ROOT=Path(__file__).resolve().parent
REGIONS=("US","KR","JP","GB")
NAMES={"US":"미국","KR":"한국","JP":"일본","GB":"영국"}
SOURCES=("Google Trends","YouTube","Reddit")
STOP=set("the and for with from this that have has was were are you your they their them about what when where which who how why can could would should will just more most very some into over under after before today yesterday week weeks day days new news viral trending popular reddit twitter posts post story stories video videos people internet interesting surprising facts here says said like latest discussion online world official music trailer watch full".split())
def parse(v):
    if not v:return None
    try:
        try:d=datetime.fromisoformat(v.replace("Z","+00:00"))
        except ValueError:d=parsedate_to_datetime(v)
        return d if d.tzinfo else None
    except (ValueError,TypeError,AttributeError,OverflowError):return None
def recent(v,now,hours):
    d=parse(v)
    return bool(d and timedelta(0)<=now-d<=timedelta(hours=hours))
def clean(v):
    return " ".join(re.findall(r"\w+",unicodedata.normalize("NFKC",str(v or "")).casefold()))
def words(v):
    return {w for w in clean(v).split() if w not in STOP and not w.isdigit() and len(w)>=3}
def same(a,b):
    x,y=clean(a),clean(b)
    if not x or not y:return False
    if x==y:return True
    p,q=words(x),words(y);common=p&q
    return len(common)>=3 and len(common)/max(1,len(p|q))>=.55
def link(source,url):
    try:
        p=urlsplit(url);host=p.hostname or ""
        allowed={"Google Trends":("trends.google.com",),"YouTube":("youtube.com","youtu.be"),"Reddit":("reddit.com","redd.it")}
        return bool(p.scheme=="https" and not p.username and not p.password and any(host==h or host.endswith("."+h) for h in allowed[source]))
    except (ValueError,TypeError):return False
def entry(source,title,url,observed,published=None,region=None,metric=None,kind=None,rank=None):
    if not isinstance(title,str) or not title.strip() or not link(source,url):return None
    return {"source":source,"title":title.strip()[:300],"url":url,"observed_at":observed,"published_at":published,"region":region,"metric":metric,"kind":kind,"source_rank":rank}
def unique(rows):
    out=[];seen=set()
    for x in rows:
        if not x:continue
        key=(x["source"],x["url"],clean(x["title"]),x.get("region")) if x["source"] in ("Google Trends","YouTube") else (x["source"],x["url"])
        if key not in seen:seen.add(key);out.append(x)
    return out
def metrics(item):
    m=item.get("metrics") or {}
    return " · ".join(label+" "+format(m[k],",") for k,label in (("score","추천 점수"),("likes","좋아요"),("comments","댓글"),("reposts","재게시"),("views","조회수")) if type(m.get(k)) is int) or None
def collect_candidates(v2,reach,now):
    buckets={k:[] for k in SOURCES};status={}
    fresh=v2.get("complete") and recent(v2.get("observed_at"),now,3)
    at=v2.get("observed_at")
    if fresh:
        # Interleave countries and categories, retaining provider ordering within each list.
        feeds=v2.get("trends",{})
        lists=[]
        for r in REGIONS:
            f=feeds.get(r,{})
            if f.get("status")!="ok":continue
            lists.append([entry("Google Trends",x.get("title"),x.get("url"),at,x.get("published"),NAMES[r],str(x["traffic"])+" 검색량" if x.get("traffic") else None,"급상승 검색어") for x in f.get("items",[]) if not x.get("published") or recent(x["published"],now,72)])
        for i in range(max((len(a) for a in lists),default=0)):
            for a in lists:
                if i<len(a):buckets["Google Trends"].append(a[i])
        pool=v2.get("videos",{});charts=v2.get("country_charts",{})
        lists=[]
        for r in REGIONS:
            for chart in charts.get(r,[]):
                if chart.get("status")!="ok":continue
                group=[]
                for e in chart.get("entries",[]):
                    x=pool.get(e.get("id"),{})
                    if not x:continue
                    # Latest chart membership is current evidence even for an older upload.
                    metric="조회수 "+format(x["views"],",") if type(x.get("views")) is int else None
                    group.append(entry("YouTube",x.get("title"),x.get("url"),at,x.get("published_at"),NAMES[r],metric,"인기 차트 · "+str(chart.get("category","")),e.get("rank")))
                lists.append(group)
        for i in range(max((len(a) for a in lists),default=0)):
            for a in lists:
                if i<len(a):buckets["YouTube"].append(a[i])
        # Discovery-only videos are a lower-priority supplemental search sample.
        for r in REGIONS:
            for vid in v2.get("discovery",{}).get(r,[]):
                x=pool.get(vid,{})
                if not recent(x.get("published_at"),now,72):continue
                metric="조회수 "+format(x["views"],",") if type(x.get("views")) is int else None
                buckets["YouTube"].append(entry("YouTube",x.get("title"),x.get("url"),at,x.get("published_at"),NAMES[r],metric,"최근 영상 검색 후보"))
    # Authorized official hot list, when configured; otherwise fresh public search.
    official=v2.get("external",{}).get("reddit",{})
    c=reach.get("channels",{}).get("reddit",{})
    status["Reddit"]={"state":c.get("status","미수집"),"observed_at":c.get("data_at"),"attempted_at":c.get("attempted_at")}
    if official.get("status")=="ok" and recent(official.get("observed_at"),now,24):
        status["Reddit"]={"state":"ok","observed_at":official["observed_at"],"mode":"공식 인기 목록"}
        for x in official.get("items",[]):
            if not recent(x.get("published_at"),now,72):continue
            m=metrics({"metrics":{"score":x.get("score"),"comments":x.get("comments")}})
            buckets["Reddit"].append(entry("Reddit",x.get("title"),x.get("url"),official["observed_at"],x.get("published_at"),None,m,"Reddit 인기 목록"))
    elif c.get("status")=="ok" and not c.get("stale") and recent(c.get("data_at"),now,24):
        status["Reddit"]["mode"]="공개 검색"
        dated=[];undated=[]
        for x in c.get("items",[]):
            published=x.get("published_at")
            if recent(published,now,72):
                dated.append(entry("Reddit",x.get("title"),x.get("url"),c.get("data_at"),published,None,metrics(x),"공개 검색 후보"))
            elif not parse(published):
                # Date-only strings may be older than the exact 72h window.
                # Never include a known old date, and label uncertain dates.
                try:
                    day=datetime.fromisoformat(published).date()
                    if not (now.date()-timedelta(days=3)<=day<=now.date()):continue
                except (ValueError,TypeError,AttributeError):
                    if published and re.search(r"\b\d{4}\b",str(published)):continue
                undated.append(entry("Reddit",x.get("title"),x.get("url"),c.get("data_at"),published or None,None,metrics(x),"검색 후보 · 게시 시각 미확인"))
        buckets["Reddit"].extend(dated+undated)
    status["Google Trends"]={"state":"ok" if fresh and any(v.get("status")=="ok" for v in v2.get("trends",{}).values()) else "최신 피드 없음","observed_at":at if fresh else None}
    status["YouTube"]={"state":"ok" if fresh and any(c.get("status")=="ok" for group in v2.get("country_charts",{}).values() for c in group) else "최신 차트 없음","observed_at":at if fresh else None}
    for k in SOURCES:
        buckets[k]=unique(buckets[k])
        status.setdefault(k,{"state":"ok" if fresh else "최신 데이터 없음","observed_at":at})
        status[k]["eligible"]=len(buckets[k])
    return buckets,status
def make_top(v2,reach,now):
    buckets,status=collect_candidates(v2,reach,now)
    groups=[]
    # Source-balanced candidate insertion, not a metric aggregation.
    for i in range(max((len(v) for v in buckets.values()),default=0)):
        for source in SOURCES:
            if i>=len(buckets[source]):continue
            e=buckets[source][i]
            g=next((g for g in groups if same(g["title"],e["title"])),None)
            if g is None:
                g={"title":e["title"],"evidence":[]};groups.append(g)
            if not any(x["source"]==source and x["url"]==e["url"] and x.get("region")==e.get("region") for x in g["evidence"]):
                g["evidence"].append(e)
    for g in groups:
        g["sources"]=list(dict.fromkeys(e["source"] for e in g["evidence"]))
        g["kind"]="복수 플랫폼 언급" if len(g["sources"])>1 else ("인기 차트 / 급상승 검색" if any(e["kind"]=="급상승 검색어" or e["kind"].startswith("인기 차트") or e["kind"]=="Reddit 인기 목록" for e in g["evidence"]) else "검색 후보")
        if any("게시 시각 미확인" in e["kind"] for e in g["evidence"]):
            g["kind"]="검색 후보 · 게시 시각 미확인"
        first=[next(e for e in g["evidence"] if e["source"]==source) for source in g["sources"]]
        g["evidence"]=(first+[e for e in g["evidence"] if e not in first])[:8]
    # Prefer dated cross-source matches, then reserve up to four Reddit-only
    # discovery slots (including explicitly uncertain dates); no invented metrics.
    ordered=sorted(groups,key=lambda g:g["kind"]=="복수 플랫폼 언급",reverse=True)
    reddit=[g for g in ordered if "Reddit" in g["sources"]]
    verified=[g for g in ordered if not g["kind"].startswith("검색 후보")]
    candidates=[g for g in ordered if g["kind"].startswith("검색 후보")]
    reserved=reddit[:4]
    picked=verified[:20]
    for g in reserved:
        if g in picked:continue
        if len(picked)>=20:
            i=next((i for i in range(len(picked)-1,-1,-1) if picked[i] not in reserved and picked[i]["kind"]!="복수 플랫폼 언급"),None)
            if i is None:continue
            picked.pop(i)
        picked.append(g)
    for g in verified+candidates:
        if len(picked)>=20:break
        if g not in picked:picked.append(g)
    picked.sort(key=lambda g:g["kind"]=="복수 플랫폼 언급",reverse=True)
    return {"schema_version":1,"observed_at":now.isoformat(),"sources":status,"items":picked[:20],"method":"YouTube·Google Trends·Reddit 종합 추천. 복수 플랫폼 언급 우선, 출처별 순서를 교차 배치하고 Reddit 소재 최대 4개 우선 확보. 게시 시각 미확인 검색 후보는 별도 표기하며 최신·인기 확정이 아닙니다. 전체 인터넷 인기 순위가 아닙니다."}
def main():
    import korea
    def read(name):
        try:return json.loads((ROOT/"site/data"/name).read_text(encoding="utf-8"))
        except (OSError,ValueError):return {}
    korea.build(read("latest.json"))
    data=make_top(read("latest.json"),read("reach.json"),datetime.now(timezone.utc))
    out=ROOT/"site/data/top20.json";out.write_text(json.dumps(data,ensure_ascii=False,separators=(",",":")),encoding="utf-8")
    print("Global TOP20",len(data["items"]),"eligible", {k:v["eligible"] for k,v in data["sources"].items()})
if __name__=="__main__":main()
