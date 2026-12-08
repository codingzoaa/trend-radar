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
CHANNELS=("youtube","bilibili","v2ex","github","web","reddit","twitter","xiaohongshu")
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
        for name,value in (("views",raw.get("view_count",stats.get("view",raw.get("play")))),("likes",raw.get("like_count",stats.get("like"))),("comments",raw.get("replies",stats.get("reply"))),("stars",raw.get("stargazers_count"))):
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
def plan(at):
    day=(at-timedelta(days=7)).date().isoformat()
    return {
        "youtube":(["youtube","search","viral science facts shorts trending", "--limit","10"],"검색 표본 · 인기 순위 아님"),
        "bilibili":(["bilibili","hot","--limit","15"],"플랫폼 인기 영상"),
        "v2ex":(["v2ex","hot","--limit","10"],"커뮤니티 인기 글"),
        "github":(["github","search","created:>="+day+" stars:>10", "--limit","10"],"최근 생성 공개 저장소 검색"),
        "web":(["web","search","viral interesting science culture stories this week "+at.date().isoformat(),"--limit","8"],"웹 검색 후보"),
        "reddit":(["reddit","search","viral interesting science culture this week","--limit","8","--backend","public-web"],"공개 검색 색인 · Reddit 인기 순위 아님"),
        "twitter":(["twitter","search","viral interesting science culture this week","--limit","8","--backend","public-web"],"공개 검색 색인 · X 인기 순위 아님"),
        "xiaohongshu":(["xiaohongshu","search","热门 趣味 科普 生活","--limit","8","--backend","public-web"],"공개 검색 색인 · 샤오홍슈 인기 순위 아님")
    }
def gather(old,at,call=run_cli,installed=True):
    channels={};web_stop=False
    for ch,(args,label) in plan(at).items():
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
        if ch in ("web","reddit","twitter","xiaohongshu") and res["status"] in ("RATE_LIMITED","PLATFORM_BLOCKED","SHARED_SEARCH_PAUSED"):web_stop=True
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
        print("Agent Reach",ch,res["status"],len(res["items"]),flush=True)
    return {"schema_version":1,"observed_at":iso(at),"channels":channels,"note":"공개 검색·인기 목록 표본. 로그인·유료 API·전사·다운로드 미사용. 원본 수치 미제공 시 공란."}
def save(result,out=OUT):
    out.parent.mkdir(parents=True,exist_ok=True);tmp=out.with_suffix(".tmp");tmp.write_text(json.dumps(result,ensure_ascii=False,separators=(",",":")),encoding="utf-8");tmp.replace(out)
def main():
    old=read_previous()
    if "--reuse" in sys.argv:
        if old.get("observed_at"):
            try:
                if now()-date(old["observed_at"])<=timedelta(hours=48):save(old);return
            except (ValueError,TypeError):pass
        save({"schema_version":1,"observed_at":None,"channels":{},"note":"Agent Reach 수집 결과 없음 또는 만료"});return
    save(gather(old,now(),installed="--install-failed" not in sys.argv))
if __name__=="__main__":main()
