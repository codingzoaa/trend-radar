"""Read-only Agent Reach collector; no cookies, API secrets, paid calls or raw payload publication."""
import json, re, subprocess, sys, os
from datetime import datetime,timezone,timedelta
from pathlib import Path
from urllib.parse import urlsplit,urlunsplit,parse_qs,urlencode
from urllib.request import urlopen,Request
from urllib.error import HTTPError
ROOT=Path(__file__).resolve().parent
PREVIOUS="https://codingzoaa.github.io/trend-radar/data/reach.json"
OUT=ROOT/"site/data/reach.json"
CHANNELS=("reddit",)
DOMAINS={"youtube":("youtube.com","youtu.be"),"bilibili":("bilibili.com","b23.tv"),"v2ex":("v2ex.com",),"github":("github.com",),"reddit":("reddit.com","redd.it"),"twitter":("x.com","twitter.com"),"xiaohongshu":("xiaohongshu.com",)}
SAFE_ERRORS={"NEED_SETUP","NEED_LOGIN","UPSTREAM_BROKEN","TIMEOUT","RATE_LIMITED","PLATFORM_BLOCKED","NOT_FOUND","BAD_INPUT","BUSY"}
def now(): return datetime.now(timezone.utc)
def iso(t): return t.isoformat()
def date(s): return datetime.fromisoformat(s.replace("Z","+00:00"))
def text(v,n=220):
    return re.sub(r"[\x00-\x1f\x7f]+"," ",v).strip()[:n] if isinstance(v,str) else ""
def integer(v):
    return v if type(v) is int and 0<=v<=10**15 else None
def clean_url(channel,url):
    if not isinstance(url,str) or len(url)>1500:return None
    try:
        p=urlsplit(url);host=(p.hostname or "").lower()
        if p.scheme not in ("https","http") or p.username or p.password or not host or p.port not in (None,80,443): return None
        if not re.fullmatch(r"[a-z0-9.-]+\.[a-z]{2,}",host) or host.endswith((".local",".internal",".localhost")):return None
        if channel in DOMAINS and not any(host==h or host.endswith("."+h) for h in DOMAINS[channel]):return None
        query=""
        if channel=="youtube" and p.path=="/watch":
            vid=parse_qs(p.query).get("v",[""])[0]
            if not re.fullmatch(r"[A-Za-z0-9_-]{11}",vid):return None
            query=urlencode({"v":vid})
        if channel=="twitter" and not re.search(r"/status/\d+",p.path):return None
        if channel=="reddit" and "/comments/" not in p.path and host!="redd.it":return None
        if channel=="xiaohongshu" and not re.search(r"/(?:explore|discovery/item)/[a-fA-F0-9]+",p.path):return None
        return urlunsplit(("https",host,p.path,query,""))
    except (ValueError,TypeError): return None
def normalize(channel,items):
    rows=[];seen=set()
    for v in items[:25]:
        if not isinstance(v,dict):continue
        url=clean_url(channel,v.get("url"));title=text(v.get("title"))
        if not url or not title or url in seen:continue
        seen.add(url);raw=v.get("raw");raw=raw if isinstance(raw,dict) else {};stats=raw.get("stat");stats=stats if isinstance(stats,dict) else {}
        metrics={}
        for name,value in (("views",raw.get("view_count",stats.get("view",raw.get("play")))),("likes",raw.get("like_count",stats.get("like"))),("comments",raw.get("num_comments",raw.get("reply_count",raw.get("replies",stats.get("reply"))))),("score",raw.get("score")),("reposts",raw.get("retweet_count")),("stars",raw.get("stargazers_count"))):
            val=integer(value)
            if val is not None:metrics[name]=val
        rows.append({"title":title,"url":url,"author":text(v.get("author"),100),"published_at":text(v.get("published_at"),40),"metrics":metrics})
    return rows
def read_previous():
    try:
        with urlopen(Request(PREVIOUS+"?ts="+str(int(now().timestamp())),headers={"Cache-Control":"no-cache","User-Agent":"TrendRadar/3"}),timeout=15) as r:
            result=json.loads(r.read(2_000_000))
        return result if isinstance(result,dict) and result.get("schema_version")==1 else {}
    except (OSError,ValueError):return {}
def run_cli(args,channel,runner=subprocess.run):
    try:
        env={k:v for k,v in os.environ.items() if not any(s in k.upper() for s in ("TOKEN","SECRET","COOKIE","API_KEY","PASSWORD","CREDENTIAL"))}
        r=runner(["agent-reach",*args],capture_output=True,text=True,encoding="utf-8",errors="replace",timeout=65,env=env)
        payload=json.loads(r.stdout)
        if payload.get("ok") is not True:
            err=payload.get("error") or {};code=err.get("code","UPSTREAM_BROKEN")
            meta=payload.get("meta") or {};retry=err.get("retry_after_seconds",meta.get("retry_after_seconds"))
            return {"status":code if code in SAFE_ERRORS else "UPSTREAM_BROKEN","items":[],"retry_seconds":integer(retry)}
        items=payload.get("items")
        if not isinstance(items,list):return {"status":"INVALID_RESPONSE","items":[]}
        rows=normalize(channel,items)
        backend=text(payload.get("backend"),60)
        return {"status":"ok" if rows else "NO_RESULTS","items":rows,"backend":backend}
    except subprocess.TimeoutExpired:return {"status":"TIMEOUT","items":[]}
    except (OSError,ValueError,AttributeError,TypeError):return {"status":"CLI_UNAVAILABLE","items":[]}
def trend_seeds(at):
    # Reuse the existing published Google Trends snapshot. No additional provider API.
    try:
        url="https://codingzoaa.github.io/trend-radar/data/latest.json"
        with urlopen(Request(url,headers={"Cache-Control":"no-cache","User-Agent":"TrendRadar/3"}),timeout=10) as r:
            p=json.loads(r.read(8_000_000))
        age=at-date(p["observed_at"])
        if not timedelta(0)<=age<=timedelta(hours=24):return []
        result=[]
        for region in ("US","GB"):
            f=p.get("trends",{}).get(region,{})
            if f.get("status")!="ok":continue
            for item in f.get("items",[])[:3]:
                t=text(item.get("title"),80)
                if t and t.casefold() not in [x.casefold() for x in result]:result.append(t)
        return result[:4]
    except (OSError,ValueError,KeyError,TypeError,AttributeError):return []

def plan(at,seeds=()):
    start=(at-timedelta(days=3)).date().isoformat()
    # Date constraint is a search hint, not proof.
    end=at.date().isoformat()
    q="Reddit discussion posts published between "+start+" and "+end+" about current events and science, technology or culture. after:"+start
    if seeds:q+=". Current search trends: "+"; ".join(seeds[:4])
    return {
        "reddit":(["reddit","search",q,"--limit","20","--backend","public-web"],"최근 화제 검색 색인 · 인기 순위 아님")
    }

def gather(old,at,call=run_cli,installed=True,seeds=()):
    channels={};web_stop=False
    # Both use the shared public search service. Respect its recorded backoff across runs.
    for ch in CHANNELS:
        prior=old.get("channels",{}).get(ch,{})
        try:
            if prior.get("status")=="RATE_LIMITED" and prior.get("retry_at") and date(prior["retry_at"])>at:web_stop=True
        except (ValueError,TypeError):pass
    for ch,(args,label) in plan(at,seeds).items():
        prev=old.get("channels",{}).get(ch,{})
        # Platform verification must be resolved by the user. Do not switch backends.
        blocked=prev.get("status")=="PLATFORM_BLOCKED"
        until=prev.get("retry_at")
        try:cooldown=bool(until and date(until)>at)
        except (ValueError,TypeError):cooldown=False
        if blocked or cooldown:res={k:v for k,v in prev.items() if k!="items"};res["items"]=[]
        elif not installed:res={"status":"INSTALL_FAILED","items":[]}
        elif ch in ("web","reddit","twitter","xiaohongshu") and web_stop:res={"status":"SHARED_SEARCH_PAUSED","items":[]}
        else:res=call(args,ch)
        if res["status"]=="RATE_LIMITED" and not cooldown:
            res["retry_at"]=iso(at+timedelta(seconds=max(12*3600,res.get("retry_seconds") or 0)))
        if res["status"] in ("RATE_LIMITED","SHARED_SEARCH_PAUSED"):web_stop=True
        if not (blocked or cooldown):res["attempted_at"]=iso(at)
        res["label"]=label
        # Only retain the last successful normalized sample for 24 hours, clearly labeled.
        if res["status"]=="ok":res["data_at"]=iso(at)
        elif prev.get("data_at") and prev.get("items"):
            try:
                if timedelta(0)<=at-date(prev["data_at"])<=timedelta(hours=24):
                    res["items"]=normalize(ch,[{"title":v.get("title"),"url":v.get("url"),"author":v.get("author"),"published_at":v.get("published_at")} for v in prev["items"]])
                    res["data_at"]=prev["data_at"];res["stale"]=True
            except (ValueError,TypeError,KeyError):pass
        channels[ch]=res
        recent_count=0
        for item in res["items"]:
            try:
                if timedelta(0)<=at-date(item["published_at"])<=timedelta(hours=72):recent_count+=1
            except (ValueError,TypeError,KeyError):pass
        res["recent_count"]=recent_count
        print("Agent Reach",ch,res["status"],len(res["items"]),"recent_72h",recent_count,flush=True)
    return {"schema_version":1,"observed_at":iso(at),"channels":channels,"note":"Reddit 공개 검색 표본. 게시 시각·인기 지표 미제공 시 미확인 표시."}
def save(result,out=OUT):
    out.parent.mkdir(parents=True,exist_ok=True);tmp=out.with_suffix(".tmp");tmp.write_text(json.dumps(result,ensure_ascii=False,separators=(",",":")),encoding="utf-8");tmp.replace(out)
def main():
    old=read_previous()
    if "--reuse" in sys.argv:
        if old.get("observed_at"):
            try:
                if now()-date(old["observed_at"])<=timedelta(hours=48):
                    old["channels"]={k:v for k,v in old.get("channels",{}).items() if k in CHANNELS}
                    old.pop("common_topics",None);save(old);return
            except (ValueError,TypeError):pass
        save({"schema_version":1,"observed_at":None,"channels":{},"note":"Agent Reach 수집 결과 없음 또는 만료"});return
    at=now()
    installed="--install-failed" not in sys.argv
    save(gather(old,at,installed=installed,seeds=trend_seeds(at) if installed else ()))
if __name__=="__main__":main()
