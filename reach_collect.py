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
CHANNELS=("reddit","twitter")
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
def plan(at):
    start=(at-timedelta(days=3)).date().isoformat()
    # Both platforms get the same broad topic request; date constraint is a search hint, not proof.
    q="most discussed viral stories surprising facts science technology culture entertainment past 3 days since "+start
    return {
        "reddit":(["reddit","search",q,"--limit","20","--backend","public-web"],"최근 화제 검색 색인 · 인기 순위 아님"),
        "twitter":(["twitter","search",q,"--limit","20","--backend","public-web"],"최근 화제 검색 색인 · 인기 순위 아님")
    }

STOP=set("the and for with from this that have has was were are you your they their them about what when where which who how why can could would should will just more most very some into over under after before today yesterday week weeks day days new news viral trending popular reddit twitter x posts post story stories video videos people internet interesting surprising facts science technology culture entertainment here says said says says like latest discussion discussion online world".split())
def tokens(title):
    return {w for w in re.findall(r"[a-z0-9]{3,}",title.casefold()) if w not in STOP and not w.isdigit()}
def recent(item,at):
    try:
        d=date(item.get("published_at",""))
        # Date-only sources have no time zone; don't claim they are recent to the hour.
        if d.tzinfo is None:return False
        return timedelta(0)<=at-d<=timedelta(hours=72)
    except (ValueError,TypeError,AttributeError):return False

def identity(ch,u):
    p=urlsplit(u)
    if ch=="twitter":
        m=re.search(r"/status/(\d+)",p.path)
        return m.group(1) if m else u
    m=re.search(r"/comments/([a-z0-9]+)",p.path,re.I)
    return m.group(1).lower() if m else p.path.strip("/").lower()

def common_topics(channels,at):
    r=channels.get("reddit",{});x=channels.get("twitter",{})
    result={"status":"양쪽 플랫폼 최신 검색 필요","items":[],"method":"최근 72시간 게시 시각이 확인된 두 플랫폼의 제목에서 식별 단어 3개 이상, 제목 단어 교집합/합집합 0.30 이상. 인기도 순위가 아닌 공통 화제 후보."}
    if any(z.get("status")!="ok" or z.get("stale") for z in (r,x)):return result
    rr=[v for v in r.get("items",[]) if recent(v,at)]
    xx=[v for v in x.get("items",[]) if recent(v,at)]
    result["dated_counts"]={"reddit":len(rr),"twitter":len(xx)}
    if not rr or not xx:
        result["status"]="최근 게시 시각 확인 부족";return result
    pairs=[]
    for i,p in enumerate(rr):
        a=tokens(p["title"])
        for j,q in enumerate(xx):
            b=tokens(q["title"]);both=a&b
            similarity=len(both)/max(1,len(a|b))
            if len(both)>=3 and similarity>=.30:
                pairs.append((len(both),similarity,i,j,both))
    pairs.sort(key=lambda p:(p[0],p[1]),reverse=True)
    used_r=set();used_x=set();used_terms=set()
    for n,sim,i,j,words in pairs:
        p,q=rr[i],xx[j];ri=identity("reddit",p["url"]);xi=identity("twitter",q["url"]);key=tuple(sorted(words))
        if ri in used_r or xi in used_x or key in used_terms:continue
        used_r.add(ri);used_x.add(xi);used_terms.add(key)
        result["items"].append({"topic":p["title"],"shared_terms":list(key),"reddit":p,"twitter":q,"similarity":round(sim,2),"status":"공통 소재 후보 — 원문 확인 필요"})
        if len(result["items"])>=20:break
    result["status"]="공통 소재 후보 발견" if result["items"] else "일치 기준 충족 소재 없음"
    return result
def gather(old,at,call=run_cli,installed=True):
    channels={};web_stop=False
    # Both use the shared public search service. Respect its recorded backoff across runs.
    for ch in CHANNELS:
        prior=old.get("channels",{}).get(ch,{})
        try:
            if prior.get("status")=="RATE_LIMITED" and prior.get("retry_at") and date(prior["retry_at"])>at:web_stop=True
        except (ValueError,TypeError):pass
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
        print("Agent Reach",ch,res["status"],len(res["items"]),flush=True)
    return {"schema_version":1,"observed_at":iso(at),"channels":channels,"common_topics":common_topics(channels,at),"note":"Reddit·X 공개 검색 표본만 수집. 원본 지표 미제공 시 공란. 공통 화제 후보는 실제 인기도 순위가 아님."}
def save(result,out=OUT):
    out.parent.mkdir(parents=True,exist_ok=True);tmp=out.with_suffix(".tmp");tmp.write_text(json.dumps(result,ensure_ascii=False,separators=(",",":")),encoding="utf-8");tmp.replace(out)
def main():
    old=read_previous()
    if "--reuse" in sys.argv:
        if old.get("observed_at"):
            try:
                if now()-date(old["observed_at"])<=timedelta(hours=48):
                    old["channels"]={k:v for k,v in old.get("channels",{}).items() if k in CHANNELS}
                    old["common_topics"]=common_topics(old["channels"],now());save(old);return
            except (ValueError,TypeError):pass
        save({"schema_version":1,"observed_at":None,"channels":{},"note":"Agent Reach 수집 결과 없음 또는 만료"});return
    save(gather(old,now(),installed="--install-failed" not in sys.argv))
if __name__=="__main__":main()
