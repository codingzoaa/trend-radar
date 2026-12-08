"""Cloud collector: bounded YouTube search; only publish complete reports."""
import json, os, re, math, sys
from datetime import datetime, timezone, timedelta
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import urlopen
from urllib.error import HTTPError, URLError
ROOT=Path(__file__).resolve().parent
class CollectionError(Exception): pass

def get(key, resource, params):
    try:
        url="https://www.googleapis.com/youtube/v3/"+resource+"?"+urlencode(dict(params,key=key))
        with urlopen(url, timeout=25) as response:
            result=json.load(response)
        if not isinstance(result.get("items"),list): raise CollectionError("Missing API items")
        return result
    except HTTPError as exc:
        # Log only machine-readable reasons, never raw body, URL or API key.
        reasons=[]
        try:
            err=json.loads(exc.read(65536)).get("error",{})
            for item in (err.get("errors") or [])+(err.get("details") or []):
                if isinstance(item,dict):
                    reason=item.get("reason","")
                    if isinstance(reason,str) and re.fullmatch(r"[A-Za-z][A-Za-z0-9_]{0,79}",reason) and reason != key:
                        reasons.append(reason)
        except (ValueError,TypeError,AttributeError,OSError):
            pass
        raise CollectionError("YouTube API HTTP "+str(exc.code)+" endpoint="+resource+" reason="+(",".join(sorted(set(reasons))) or "unknown")) from None
    except (URLError,TimeoutError,ValueError):
        raise CollectionError("Network or response error") from None

def secs(s):
    m=re.fullmatch(r'PT(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?',s or "")
    return sum(int(x or 0)*u for x,u in zip(m.groups(),(3600,60,1))) if m else None

def count(v):
    try: return int(v)
    except (ValueError,TypeError): return None

def search(fetch,q,aliases,lang,region,start,now):
    result=fetch("search",{"part":"snippet","type":"video","q":q,"regionCode":region,"relevanceLanguage":lang,"publishedAfter":start.isoformat().replace("+00:00","Z"),"order":"viewCount","videoDuration":"short","maxResults":25})
    ids=list(dict.fromkeys(x.get("id",{}).get("videoId") for x in result["items"] if x.get("id",{}).get("videoId")))
    detail=fetch("videos",{"part":"snippet,statistics,contentDetails","id":",".join(ids)})["items"] if ids else []
    incomplete=set(ids)-{x.get("id") for x in detail}
    matches=[]
    for v in detail:
        sn=v.get("snippet",{}); title=sn.get("title",""); vid=v.get("id","")
        if not re.fullmatch(r"[A-Za-z0-9_-]{11}",vid): continue
        if not any(a.casefold() in title.casefold() for a in aliases): continue
        korean=bool(re.search(r"[가-힣]",title))
        if lang=="ko" and not korean or lang=="en" and (korean or not re.search(r"[A-Za-z]",title)): continue
        duration=secs(v.get("contentDetails",{}).get("duration"))
        if duration is None or not 1<=duration<=180: continue
        try: published=datetime.fromisoformat(sn["publishedAt"].replace("Z","+00:00"))
        except (ValueError,KeyError,TypeError): continue
        if not start<=published<=now: continue
        views=count(v.get("statistics",{}).get("viewCount"))
        matches.append({"title":title,"url":"https://www.youtube.com/watch?v="+vid,"views":views,"published_at":published.isoformat(),"average_views_per_hour":round(views/max(1,(now-published).total_seconds()/3600),1) if views is not None else None})
    return matches,bool(incomplete) or any(v["views"] is None for v in matches)

def evaluate(name,en,ko,missing):
    known=[v for v in en if v["views"] is not None]
    kr=[v["views"] for v in ko if v["views"] is not None]
    viral=[v for v in known if v["views"]>=100000 and v["average_views_per_hour"]>=2000]
    top=max(viral or known,key=lambda x:x["average_views_per_hour"],default=None)
    peak=max(kr,default=None)
    row={"topic":name,"english_best":top,"korean":{"matched":len(ko)},"korean_max_views":peak,"score":None}
    if missing: row["status"]="일부 데이터 결측 — 검토 필요"
    elif not viral: row["status"]="해외 바이럴 기준 미달"
    elif not kr: row["status"]="국내 관련 표본 없음 — 추가 확인 필요"
    elif len(ko)>5 or peak>=30000: row["status"]="국내 확산 가능성 높음"
    else:
        row["status"]="선점 후보 — 검색 표본 기준"
        row["score"]=round(50*min(1,math.log1p(top["average_views_per_hour"]/2000)/math.log(11))+30*(1-peak/30000)+20*(1-len(ko)/6),1)
    return row

def collect(fetch,topics,now):
    if not 1<=len(topics)<=20: raise CollectionError("Topic limit: 20")
    rows=[]
    for name,eq,kq,ea,ka in topics:
        en,a=search(fetch,eq,ea,"en","US",now-timedelta(hours=72),now)
        ko,b=search(fetch,kq,ka,"ko","KR",now-timedelta(hours=72),now)
        rows.append(evaluate(name,en,ko,a or b))
        print(name+": "+rows[-1]["status"],flush=True)
    rows.sort(key=lambda x:x["score"] if x["score"] is not None else -1,reverse=True)
    return {"observed_at":now.isoformat(),"complete":True,"window_hours":72,"sample_limit_per_query":25,"topics":rows,"note":"미국 영어 제목·한국어 제목 검색 표본 비교. 실제 시청자 국적, 전체 시장 규모, Shorts 여부 또는 조회수 증가량을 입증하지 않습니다. 점수는 자체 휴리스틱입니다."}

def main():
    key=os.environ.get("YOUTUBE_API_KEY","").strip()
    if not key:
        print("YOUTUBE_API_KEY secret missing",file=sys.stderr); return 2
    try:
        result=collect(lambda r,p:get(key,r,p),json.loads((ROOT/"topics.json").read_text(encoding="utf-8")),datetime.now(timezone.utc))
        out=ROOT/"site/data/latest.json"; out.parent.mkdir(parents=True,exist_ok=True)
        temp=out.with_suffix(".tmp");temp.write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding="utf-8");temp.replace(out)
    except CollectionError as e:
        print(str(e),file=sys.stderr);return 2
    return 0

if __name__=="__main__": sys.exit(main())
