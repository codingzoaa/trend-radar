(() => {
'use strict';
const $=id=>document.getElementById(id);
const el=(tag,text,cls)=>{let n=document.createElement(tag);if(text!=null)n.textContent=String(text);if(cls)n.className=cls;return n};
const fmt=n=>typeof n==='number'&&Number.isFinite(n)?n.toLocaleString('ko-KR'):'—';
const names={US:'미국',KR:'한국',JP:'일본',GB:'영국'};
let report=null,region='US',tab='top20',date='',selected='';
function safeLink(url,label){
  try{const u=new URL(url);if(u.protocol==='https:'&&['www.youtube.com','trends.google.com','www.reddit.com','x.com'].includes(u.hostname)){let a=el('a',label);a.href=u.href;a.target='_blank';a.rel='noopener noreferrer';return a}}catch{}
  return el('span',label);
}
function tile(title,lines,link){const n=el('article',null,'tile');n.append(el('h3',title));for(const l of lines)n.append(el('p',l));if(link)n.append(safeLink(link,'원본 보기 ↗'));return n}
function empty(root,text){root.append(el('div',text,'empty'))}
function videoTile(v,rank){
  let title=(rank!=null?rank+'. ':'')+v.title;
  let lines=[v.channel||'채널 미확인','조회수 '+fmt(v.views)+' · 구독자 '+fmt(v.subscribers),'좋아요 '+fmt(v.likes)+' · 댓글 '+fmt(v.comments),'길이 '+fmt(v.duration_seconds)+'초 · 게시 '+(v.published_at?new Date(v.published_at).toLocaleString('ko-KR',{timeZone:'Asia/Seoul'}):'—')];
  if(report.derived_enabled){lines.push('자체 분석: 구독자 대비 '+fmt(v.views_per_subscriber)+'배'+(v.breakout?' · 소형채널 떡상 후보':''));if(v.growth)lines.push('직전 관측 대비 '+fmt(v.growth.delta)+'회 · 시간당 '+fmt(v.growth.per_hour)+'회 ('+fmt(v.growth.elapsed_hours)+'시간 간격)');else lines.push('증가량: 비교 관측 부족')}
  const n=tile(title,lines,v.url),btn=el('button','조회수 관측 이력');btn.onclick=()=>{selected=v.id;tab='history';render()};n.append(el('p',''),btn);return n;
}
function statusBox(root,t){root.append(el('p',t))}
function calendar(root){
  const hist=report.trend_calendar||{},dates=Object.keys(hist).sort().reverse();
  if(!dates.length){empty(root,'아직 날짜별 검색 트렌드 관측 기록이 없습니다.');return}
  if(!dates.includes(date))date=dates[0];
  let bar=el('div',null,'controls'),select=el('select');
  for(const d of dates){let o=el('option',d);o.value=d;select.append(o)}select.value=date;select.onchange=()=>{date=select.value;render()};bar.append(select);root.append(bar);
  const grid=el('div',null,'v2-calendar');let first=new Date(date.slice(0,7)+'-01T00:00:00Z'),year=first.getUTCFullYear(),month=first.getUTCMonth(),days=new Date(Date.UTC(year,month+1,0)).getUTCDate();
  for(const w of ['일','월','화','수','목','금','토'])grid.append(el('small',w));
  for(let i=0;i<first.getUTCDay();i++)grid.append(el('span',''));
  for(let i=1;i<=days;i++){const d=date.slice(0,7)+'-'+String(i).padStart(2,'0'),n=(hist[d]?.[region]||[]).length,b=el('button',i+(n?' · '+n:''));b.disabled=!hist[d];b.setAttribute('aria-pressed',String(date===d));b.onclick=()=>{date=d;render()};grid.append(b)}
  root.append(grid);
  const entries=hist[date]?.[region]||[];
  let g=el('div',null,'v2-grid');
  for(const title of entries){let observed=dates.filter(d=>(hist[d]?.[region]||[]).some(t=>t.trim().toLocaleLowerCase()===title.trim().toLocaleLowerCase())).sort();g.append(tile(title,['관측 일수 '+observed.length+'일','최초 '+observed[0]+' · 최근 '+observed[observed.length-1]],'https://trends.google.com/trending?geo='+region))}
  if(!entries.length)empty(g,'이 날짜·국가의 관측 데이터 없음');root.append(g);
  statusBox(root,'같은 검색어가 수집된 날짜 수입니다. 연속 인기 기간이나 Google의 공식 지속시간이 아닙니다. 최대 28일.');
}
function history(root){
  const pool=report.videos||{},h=report.view_history||[];
  const ids=Object.keys(pool);
  if(!ids.length){empty(root,'관측 영상 없음');return}
  if(!ids.includes(selected))selected=ids[0];
  let select=el('select');for(const id of ids){let o=el('option',pool[id].title.slice(0,100));o.value=id;select.append(o)}select.value=selected;select.onchange=()=>{selected=select.value;render()};root.append(select);
  let points=h.filter(s=>typeof s.views?.[selected]==='number').map(s=>({at:s.at,v:s.views[selected]})).slice(-48);
  root.append(el('p','YouTube 원본 누적 조회수 · 최근 최대 48개 관측값 · 관측 사이 결측은 보간하지 않습니다.'));
  if(!points.length){empty(root,'이 영상의 관측 이력 없음');return}
  const wrap=el('div',null,'tile');let max=Math.max(1,...points.map(p=>p.v));for(const p of points.slice().reverse()){let line=el('div',null,'line');line.append(el('small',new Date(p.at).toLocaleString('ko-KR',{timeZone:'Asia/Seoul'})),el('b',fmt(p.v)));let bar=el('div',null,'bar'),i=el('i');i.style.width=(100*p.v/max)+'%';bar.append(i);wrap.append(line,bar)}root.append(wrap);
}
function render(){
  const root=$('v2-content');root.replaceChildren();
  const top=tab==='top20';$('top20-panel').hidden=!top;root.hidden=top;$('v2-region-label').hidden=top;
  $('v2-tabs').querySelectorAll('button').forEach(b=>b.setAttribute('aria-pressed',String(b.dataset.tab===tab)));
  if(!report){if(!top)empty(root,'최신 수집 데이터 없음');return;}
  $('v2-region').value=region;$('v2-tabs').querySelectorAll('button').forEach(b=>b.setAttribute('aria-pressed',String(b.dataset.tab===tab)));
  const pool=report.videos||{},discovery=report.discovery||{};
  const derived=report.derived_enabled;
  $('v2-status').textContent='수집 '+(report.observed_at?new Date(report.observed_at).toLocaleString('ko-KR',{timeZone:'Asia/Seoul'}):'—')+' KST · 신규 검색 '+(report.full_search?'실행':'기존 후보 갱신')+' · 파생지표 '+(derived?'승인 설정 활성':'승인 설정 필요')+' · 검색 예산 예약 '+fmt(report.search_usage?.calls)+'/90 (실제 서비스 사용량 아님)';
  if(top)return;
  if(tab==='calendar'){calendar(root);return}if(tab==='history'){history(root);return}
  if(tab==='trends'){
    let f=report.trends?.[region];statusBox(root,'출처: Google Trends Trending Now RSS · '+(f?.status||'미수집'));let grid=el('div',null,'v2-grid');for(const v of f?.items||[]){let days=Object.values(report.trend_calendar||{}).filter(d=>(d[region]||[]).some(t=>t.trim().toLocaleLowerCase()===v.title.trim().toLocaleLowerCase())).length;grid.append(tile(v.title,['검색량 표시 '+(v.traffic||'미제공'),'관측 날짜 수 '+days+'일',v.published||'게시 시간 미제공'],v.url))}if(!grid.children.length)empty(grid,'트렌드 자료 없음');root.append(grid);return
  }
  if(tab==='social'){
    root.append(el('h3','Reddit · Agent-Reach 공개 검색'));
    statusBox(root,'공식 API 없이 공개 검색으로 수집합니다. 실제 인기 순위가 아니며 최근 72시간 여부를 구분합니다.');
    const host=el('div');root.append(host);
    fetch('./data/reach.json',{cache:'no-store'}).then(r=>{if(!r.ok)throw Error('unavailable');return r.json()}).then(r=>{
      const c=r.channels?.reddit;
      if(!c){empty(host,'수집 결과 없음');return}
      const age=Date.now()-Date.parse(c.data_at);
      statusBox(host,'수집 상태: '+(c.status==='ok'?'정상':c.status)+' · 수집 '+(c.data_at?new Date(c.data_at).toLocaleString('ko-KR',{timeZone:'Asia/Seoul'})+' KST':'미확인'));
      if(!Number.isFinite(age)||age<0||age>24*3600000){empty(host,'최신 수집 자료가 없습니다.');return}
      const items=Array.isArray(c.items)?c.items:[],recent=v=>{const d=Date.now()-Date.parse(v.published_at);return Number.isFinite(d)&&d>=0&&d<=72*3600000};
      statusBox(host,'검색 결과 '+items.length+'개 · 최근 72시간 '+items.filter(recent).length+'개'+(c.stale?' · 이전 정상 수집 자료':''));
      let grid=el('div',null,'v2-grid');
      for(const v of [...items].sort((a,b)=>Number(recent(b))-Number(recent(a))||(Date.parse(b.published_at)||0)-(Date.parse(a.published_at)||0))){
        grid.append(tile(v.title,[recent(v)?'최근 72시간':v.published_at?'게시 시각 '+v.published_at+' · 최신성 미충족':'게시 시각 미확인','추천 점수 '+fmt(v.metrics?.score)+' · 댓글 '+fmt(v.metrics?.comments)],v.url));
      }
      if(!items.length)empty(grid,'수집된 게시글 없음');host.append(grid)
    }).catch(()=>empty(host,'Reddit 공개 검색 결과를 불러오지 못했습니다.'));
    return
  }
  if(tab==='countries'){
    for(const chart of report.country_charts?.[region]||[]){root.append(el('h3',names[region]+' · '+chart.category));statusBox(root,'YouTube mostPopular 제공 순서 · '+chart.status);let grid=el('div',null,'v2-grid');for(const e of chart.entries||[])if(pool[e.id])grid.append(videoTile(pool[e.id],e.rank));if(!grid.children.length)empty(grid,'이 국가·카테고리 차트 미제공 또는 수집 실패');root.append(grid)}return
  }
  let ids=discovery[region]||[],items=ids.map(id=>pool[id]).filter(Boolean);
  if(tab==='breakout'){
    items=items.filter(v=>v.subscribers!=null&&v.subscribers>0&&v.subscribers<=50000&&v.views>=100000);
    statusBox(root,'소형 채널 후보: 구독자 5만 이하 · 조회수 10만 이상. '+(derived?'자체 비율 및 떡상 기준 표시.':'원본 수치만 표시. 구독자 대비 비율은 별도 승인 후 제공.'));
    items.sort((a,b)=>derived?(b.views_per_subscriber??-1)-(a.views_per_subscriber??-1):b.views-a.views);
  }else if(tab==='growth'){
    if(!derived){statusBox(root,'조회수 증가량·시간당 증가 속도는 YouTube 추가 분석 약관 승인 설정 후 활성화됩니다. 원본 관측값은 조회수 이력 탭에서 확인할 수 있습니다.');return}
    items=Object.values(pool).filter(v=>v.growth&&ids.includes(v.id)).sort((a,b)=>b.growth.per_hour-a.growth.per_hour);
    statusBox(root,'실제 두 관측 시각 사이의 증가량 ÷ 경과시간. 약 1시간 주기이며 실시간 스트리밍은 아닙니다.');
  }else{
    statusBox(root,names[region]+' · '+(report.discovery_sources?.[region]||'최근 영상 표본')+' · 최근 72시간·최대 180초. Shorts 확정 목록이나 시청자 국적을 뜻하지 않습니다.');
    items.sort((a,b)=>(b.views??-1)-(a.views??-1));
  }
  let grid=el('div',null,'v2-grid');for(const v of items)grid.append(videoTile(v));if(!items.length)empty(grid,'현재 조건을 충족하는 영상 없음 또는 아직 미수집');root.append(grid);
}
$('v2-region').onchange=e=>{region=e.target.value;render()};$('v2-tabs').onclick=e=>{let b=e.target.closest('button[data-tab]');if(b){tab=b.dataset.tab;render()}};
fetch('./data/latest.json',{cache:'no-store'}).then(r=>{if(!r.ok)throw Error();return r.json()}).then(r=>{if(r.schema_version!==2||!r.complete){$('v2-status').textContent='V2 첫 수집 결과 대기 중';return}if(!r.observed_at||Date.now()-Date.parse(r.observed_at)>28*86400000){$('v2-status').textContent='오래된 데이터: 새 수집 필요';return}report=r;$('stamp').textContent='수집 '+new Date(r.observed_at).toLocaleString('ko-KR',{timeZone:'Asia/Seoul'})+' KST';render()}).catch(()=>{$('v2-status').textContent='수집 데이터 불러오기 실패'});
})();
