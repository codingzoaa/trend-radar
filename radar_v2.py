"""Trend Radar V2. Public data only; previous successful Pages report provides rolling state."""
import os, json, sys, re, base64, urllib.request, urllib.parse, urllib.error
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo
from pathlib import Path
from collections import defaultdict
from collect import get, count, secs, CollectionError, evaluate

ROOT=Path(__file__).resolve().parent
REGIONS=("US","KR","JP","GB")
KST=ZoneInfo("Asia/Seoul")
PACIFIC=ZoneInfo("America/Los_Angeles")
PREVIOUS="https://codingzoaa.github.io/trend-radar/data/latest.json"
LIMIT=28
def stamp(now): return now.isoformat()
def dt(s): return datetime.fromisoformat(s.replace("Z","+00:00"))
def chunks(items,n=50):
    for i in range(0,len(items),n): yield items[i:i+n]
def request(url,headers=None,data=None):
    req=urllib.request.Request(url,headers={"User-Agent":"TrendRadar/2.0",**(headers or {})},data=data)
    with urllib.request.urlopen(req,timeout=18) as r:
        return r.read(12_000_000)
def read_json(url,headers=None,data=None):
    return json.loads(request(url,headers,data))
def previous():
    try:
        p=read_json(PREVIOUS+"?ts="+str(int(datetime.now(timezone.utc).timestamp())),{"Cache-Control":"no-cache"})
        if isinstance(p,dict) and p.get("complete"): return p
        return {}
    except urllib.error.HTTPError as e:
        if e.code==404: return {}
        raise CollectionError("Previous published report unavailable: HTTP "+str(e.code)) from None
    except (OSError,ValueError):
        raise CollectionError("Previous published report unavailable; preserve current history") from None

def video(v):
    sn=v.get("snippet",{}); st=v.get("statistics",{}); vid=v.get("id","")
    if not re.fullmatch(r"[A-Za-z0-9_-]{11}",vid): return None
    try: pub=dt(sn["publishedAt"])
    except (KeyError,ValueError,TypeError): return None
    return {"id":vid,"title":sn.get("title",""),"channel":sn.get("channelTitle",""),"channel_id":sn.get("channelId",""),"published_at":stamp(pub),"duration_seconds":secs(v.get("contentDetails",{}).get("duration")),"views":count(st.get("viewCount")),"likes":count(st.get("likeCount")),"comments":count(st.get("commentCount")),"url":"https://www.youtube.com/watch?v="+vid}

def videos(fetch,ids):
    out={}
    for batch in chunks(list(dict.fromkeys(ids))):
        for v in fetch("videos",{"part":"snippet,statistics,contentDetails","id":",".join(batch)})["items"]:
            x=video(v)
            if x: out[x["id"]]=x
    return out

def search_ids(fetch,region,now,q=None,lang=None):
    p={"part":"snippet","type":"video","regionCode":region,"publishedAfter":stamp(now-timedelta(hours=72)).replace("+00:00","Z"),"order":"viewCount","videoDuration":"short","maxResults":25}
    if q: p["q"]=q
    if lang: p["relevanceLanguage"]=lang
    return [x["id"]["videoId"] for x in fetch("search",p)["items"] if isinstance(x.get("id"),dict) and x["id"].get("videoId")]

def short_recent(x,now):
    return x and x["duration_seconds"] is not None and 1<=x["duration_seconds"]<=180 and now-timedelta(hours=72)<=dt(x["published_at"])<=now

def charts(fetch):
    result={}; pool={}
    for region in REGIONS:
        result[region]=[]
        # Separate provider category charts; do not combine into an artificial national rank.
        for cat,label in (("10","음악"),("20","게임"),("24","엔터테인먼트")):
            try:
                raw=fetch("videos",{"part":"snippet,statistics,contentDetails","chart":"mostPopular","regionCode":region,"videoCategoryId":cat,"maxResults":15})["items"]
                ids=[]
                for rank,v in enumerate(raw,1):
                    x=video(v)
                    if x: pool[x["id"]]=x; ids.append({"id":x["id"],"rank":rank})
                result[region].append({"category":label,"status":"ok","entries":ids})
            except CollectionError as e:
                result[region].append({"category":label,"status":str(e),"entries":[]})
    return result,pool

def channels(fetch,pool):
    ids=list(dict.fromkeys(x["channel_id"] for x in pool.values() if x.get("channel_id")))
    out={}
    for batch in chunks(ids):
        for c in fetch("channels",{"part":"statistics","id":",".join(batch)})["items"]:
            s=c.get("statistics",{}); out[c["id"]]=None if s.get("hiddenSubscriberCount") else count(s.get("subscriberCount"))
    return out

def trends(region):
    root=ET.fromstring(request("https://trends.google.com/trending/rss?geo="+region))
    out=[]
    for item in root.findall("./channel/item")[:25]:
        title=(item.findtext("title") or "").strip()
        if not title: continue
        traffic=next((x.text for x in item if x.tag.endswith("}approx_traffic")),None)
        out.append({"title":title,"traffic":traffic,"published":item.findtext("pubDate"),"url":"https://trends.google.com/trending?geo="+region})
    return out

def reddit():
    cid=os.environ.get("REDDIT_CLIENT_ID",""); secret=os.environ.get("REDDIT_CLIENT_SECRET","")
    if not cid or not secret: return {"status":"인증 필요 (승인된 Reddit API 앱)","items":[]}
    token=read_json("https://www.reddit.com/api/v1/access_token",{"Authorization":"Basic "+base64.b64encode((cid+":"+secret).encode()).decode(),"Content-Type":"application/x-www-form-urlencoded"},b"grant_type=client_credentials").get("access_token")
    if not token: raise ValueError("OAuth token missing")
    data=read_json("https://oauth.reddit.com/r/popular/hot?limit=20&raw_json=1",{"Authorization":"Bearer "+token})
    rows=[]
    for child in data.get("data",{}).get("children",[]):
        d=child.get("data",{}); path=d.get("permalink","")
        if not path.startswith("/r/") or d.get("over_18"): continue
        rows.append({"title":d.get("title",""),"url":"https://www.reddit.com"+path,"score":d.get("score"),"comments":d.get("num_comments"),"community":d.get("subreddit")})
    return {"status":"ok","items":rows}

def xposts(terms):
    if os.environ.get("ENABLE_X_API")!="1": return {"status":"비용 보호: 비활성화 (명시적 활성화 필요)","items":[]}
    token=os.environ.get("X_BEARER_TOKEN","")
    if not token: return {"status":"인증 필요","items":[]}
    if not terms: return {"status":"검색어 없음","items":[]}
    q=re.sub(r'[^A-Za-z0-9\s\-]',' ',terms[0]["title"]).strip()[:80]
    if not q: return {"status":"영문 검색어 없음","items":[]}
    url="https://api.x.com/2/tweets/search/recent?"+urllib.parse.urlencode({"query":'"'+q+'" lang:en -is:retweet',"max_results":10,"tweet.fields":"public_metrics,created_at"})
    data=read_json(url,{"Authorization":"Bearer "+token})
    rows=[]
    for d in data.get("data",[]):
        vid=d.get("id","")
        if re.fullmatch(r"\d+",vid):
            s=d.get("public_metrics",{});rows.append({"title":"X 게시글 · "+q,"url":"https://x.com/i/web/status/"+vid,"likes":s.get("like_count"),"reposts":s.get("retweet_count"),"comments":s.get("reply_count")})
    rows.sort(key=lambda d:d.get("likes") or 0,reverse=True)
    return {"status":"검색 표본: "+q,"items":rows}

def optional(fn):
    try: return fn()
    except urllib.error.HTTPError as e: return {"status":"HTTP "+str(e.code),"items":[]}
    except (OSError,ValueError,ET.ParseError,KeyError,TypeError): return {"status":"수집 실패","items":[]}

def trim(history,now):
    cutoff=now-timedelta(days=LIMIT)
    out=[]
    for h in history:
        try:
            if cutoff<=dt(h["at"])<=now: out.append(h)
        except (ValueError,KeyError,TypeError): pass
    return out

def snapshot(history,pool,now):
    history=trim(history,now)
    # Keep at most one sample per run; bounded tracking history, no API data committed.
    if history and history[-1]["at"]==stamp(now): history.pop()
    history.append({"at":stamp(now),"views":{k:v["views"] for k,v in pool.items() if v["views"] is not None}})
    return history[-(LIMIT*24+4):]

def growth(history,vid,now,views):
    if views is None: return None
    for h in reversed(history):
        old=h.get("views",{}).get(vid)
        if old is None: continue
        elapsed=(now-dt(h["at"])).total_seconds()/3600
        if 0.25<=elapsed<=48:
            return {"delta":views-old,"per_hour":round((views-old)/elapsed,1),"elapsed_hours":round(elapsed,2),"from":h["at"]}
    return None

def topic_days(history,now,feeds):
    cutoff=(now.astimezone(KST).date()-timedelta(days=LIMIT-1)).isoformat()
    hist={k:v for k,v in history.items() if cutoff<=k<=now.astimezone(KST).date().isoformat()}
    today=now.astimezone(KST).date().isoformat()
    day=hist.setdefault(today,{})
    for region,res in feeds.items():
        if res["status"]=="ok":
            day[region]=list(dict.fromkeys(day.get(region,[])+[x["title"] for x in res["items"]]))[:250]
    return hist

def fixed(fetch,topics,now,approved):
    out=[]
    for name,eq,kq,ea,ka in topics:
        matches=[]; missing=False
        for q,aliases,lang,region in ((eq,ea,"en","US"),(kq,ka,"ko","KR")):
            ids=search_ids(fetch,region,now,q,lang); detail=videos(fetch,ids)
            missing|=len(detail)!=len(set(ids))
            chosen=[]
            for x in detail.values():
                title=x["title"]
                korean=bool(re.search(r"[가-힣]",title))
                if not short_recent(x,now) or not any(a.casefold() in title.casefold() for a in aliases): continue
                if lang=="ko" and not korean or lang=="en" and (korean or not re.search(r"[A-Za-z]",title)): continue
                if approved and x["views"] is not None: x["average_views_per_hour"]=round(x["views"]/max(1,(now-dt(x["published_at"])).total_seconds()/3600),1)
                chosen.append(x); missing|=x["views"] is None
            matches.append(chosen)
        en,ko=matches
        if approved: row=evaluate(name,en,ko,missing)
        else:
            row={"topic":name,"english_best":max((v for v in en if v["views"] is not None),key=lambda v:v["views"],default=None),"korean":{"matched":len(ko)},"korean_max_views":max((v["views"] for v in ko if v["views"] is not None),default=None),"score":None,"status":"검색 표본 — 일부 결측" if missing else "검색 표본 — 직접 비교"}
        out.append(row)
    return out

def run(fetch,prev,now,full=False,approved=False):
    day=now.astimezone(PACIFIC).date().isoformat()
    used=prev.get("search_usage",{}).get("calls",0) if prev.get("search_usage",{}).get("day")==day else 0
    used=int(used)
    # A full scan reserves its budget before requests; failures do not lead to immediate retries.
    full=bool(full and used+44<=90)
    country,pool=charts(fetch)
    discover=prev.get("discovery",{})
    sources=prev.get("discovery_sources",{})
    topics=prev.get("topics",[])
    fixed_at=prev.get("fixed_at") or prev.get("observed_at")
    if not fixed_at or now-dt(fixed_at)>timedelta(days=LIMIT):
        topics=[];fixed_at=None
    if not approved or not prev.get("derived_enabled"):
        clean=[]
        for old_row in topics:
            row=dict(old_row)
            if row.get("english_best"):
                row["english_best"]={k:v for k,v in row["english_best"].items() if k!="average_views_per_hour"}
            row["score"]=None;row["status"]="검색 표본 — 직접 비교";clean.append(row)
        topics=clean
    search_status="정규 검색 대기"
    full_success=False
    if full:
        used+=44
        new_discover={}
        try:
            for region in REGIONS:
                ids=search_ids(fetch,region,now)
                detail=videos(fetch,ids)
                new_discover[region]=[k for k,x in detail.items() if short_recent(x,now)]
                pool.update({k:detail[k] for k in new_discover[region]})
            new_topics=fixed(fetch,json.loads((ROOT/"topics.json").read_text(encoding="utf-8")),now,approved)
            discover=new_discover;sources={r:"최근 72시간 조회수순 검색 표본" for r in REGIONS}
            topics=new_topics;fixed_at=stamp(now);full_success=True;search_status="전체 검색 성공"
        except CollectionError as exc:
            # Restrict degradation to known search quota/rate failures. All other errors fail the build.
            err=str(exc)
            if "endpoint=search" not in err or not ("HTTP 429" in err or "quotaExceeded" in err or "rateLimitExceeded" in err):
                raise
            search_status="검색 호출 제한 — 이전 정상 표본 유지"
            print(search_status,flush=True)
    for region in REGIONS:
        if region not in discover or sources.get(region)=="국가별 차트의 최근 짧은 영상 표본":
            discover[region]=list(dict.fromkeys(e["id"] for chart in country.get(region,[]) for e in chart["entries"] if short_recent(pool.get(e["id"]),now)))
            sources[region]="국가별 차트의 최근 짧은 영상 표본"
    # Hourly refresh of prior discovery IDs, plus charts. Missing/deleted IDs are not carried forward.
    prior=list(dict.fromkeys(v for ids in discover.values() for v in ids))
    pool.update(videos(fetch,[v for v in prior if v not in pool][:100]))
    discover={r:[v for v in ids if short_recent(pool.get(v),now)] for r,ids in discover.items()}
    if not pool and not any(c["status"]=="ok" for group in country.values() for c in group) and not full_success:
        raise CollectionError("All YouTube charts unavailable; preserve published data")
    channel_counts=channels(fetch,pool)
    old=trim(prev.get("view_history",[]),now)
    for v,x in pool.items():
        x["subscribers"]=channel_counts.get(x["channel_id"])
        if approved:
            sub=x["subscribers"]
            x["views_per_subscriber"]=round(x["views"]/sub,2) if sub and x["views"] is not None else None
            x["growth"]=growth(old,v,now,x["views"])
            x["breakout"]=bool(sub is not None and 0<sub<=50000 and x["views"] is not None and x["views"]>=100000 and x["views_per_subscriber"]>=5)
    feeds={r:optional(lambda r=r:{"status":"ok","items":trends(r)}) for r in REGIONS}
    if full_success:
        external={"reddit":optional(reddit),"x":optional(lambda:xposts(feeds["US"]["items"]))}
        for value in external.values(): value["observed_at"]=stamp(now)
    else:
        external={}
        for key,enabled in (("reddit",bool(os.environ.get("REDDIT_CLIENT_ID") and os.environ.get("REDDIT_CLIENT_SECRET"))),("x",os.environ.get("ENABLE_X_API")=="1" and bool(os.environ.get("X_BEARER_TOKEN")))):
            old_external=prev.get("external",{}).get(key,{})
            if enabled and old_external.get("observed_at") and now-dt(old_external["observed_at"])<timedelta(hours=24):
                external[key]=old_external
            else:
                external[key]={"status":"정규 검색 대기" if enabled else ("인증 필요" if key=="reddit" else "비용 보호: 비활성화 또는 인증 필요"),"items":[]}
    hist=topic_days(prev.get("trend_calendar",{}),now,feeds)
    return {"schema_version":2,"complete":True,"observed_at":stamp(now),"fixed_at":fixed_at,"topics":topics,"note":"검색 표본이며 시청자 국적·전체 시장·정확한 Shorts 여부는 알 수 없습니다.","derived_enabled":approved,"country_charts":country,"discovery":discover,"videos":pool,"view_history":snapshot(old,pool,now),"trends":feeds,"external":external,"trend_calendar":hist,"search_usage":{"day":day,"calls":used},"full_search":full_success,"search_status":search_status,"discovery_sources":sources}

def main():
    key=os.environ.get("YOUTUBE_API_KEY","").strip()
    if not key: print("YOUTUBE_API_KEY secret missing",file=sys.stderr);return 2
    now=datetime.now(timezone.utc)
    full=os.environ.get("FULL_SEARCH")=="1" or now.astimezone(KST).hour in (9,18)
    try:
        report=run(lambda r,p:get(key,r,p),previous(),now,full,os.environ.get("YOUTUBE_DERIVED_APPROVED")=="1")
        out=ROOT/"site/data/latest.json";tmp=out.with_suffix(".tmp")
        tmp.write_text(json.dumps(report,ensure_ascii=False,separators=(",",":")),encoding="utf-8");tmp.replace(out)
        print("V2: videos",len(report["videos"]),"full",report["full_search"],"search calls recorded",report["search_usage"]["calls"],"history",len(report["view_history"]),flush=True)
        for r,s in report["trends"].items(): print("Trends",r,s["status"],len(s["items"]))
        for r,s in report["external"].items(): print(r,s["status"],len(s["items"]))
    except CollectionError as e: print(str(e),file=sys.stderr);return 2
    return 0
if __name__=="__main__":sys.exit(main())
