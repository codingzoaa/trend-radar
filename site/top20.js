(() => {
'use strict';
const root=document.getElementById('top20-list'),summary=document.getElementById('top20-summary'),note=document.getElementById('top20-note');
if(!root||!summary||!note)return;
const el=(tag,t,cls)=>{const x=document.createElement(tag);if(t!=null)x.textContent=String(t);if(cls)x.className=cls;return x};
const names=['Google Trends','YouTube','Reddit'];
const statusNames={ok:'수집 확인',UPSTREAM_BROKEN:'상위 서비스 오류',RATE_LIMITED:'호출 제한',NEED_LOGIN:'로그인 필요',NEED_SETUP:'설정 필요',NO_RESULTS:'검색 결과 없음',SHARED_SEARCH_PAUSED:'공유 검색 제한',PLATFORM_BLOCKED:'접근 제한',TIMEOUT:'시간 초과',CLI_UNAVAILABLE:'실행 오류',INSTALL_FAILED:'설치 실패',INVALID_RESPONSE:'응답 오류'};
const time=t=>{const n=Date.parse(t);return Number.isFinite(n)?new Date(n).toLocaleString('ko-KR',{timeZone:'Asia/Seoul',month:'numeric',day:'numeric',hour:'2-digit',minute:'2-digit'})+' KST':'미확인'};
const domains={'Google Trends':['trends.google.com'],YouTube:['youtube.com','youtu.be'],Reddit:['reddit.com','redd.it']};
function safeLink(e,label){try{const u=new URL(e.url),hosts=domains[e.source]||[];if(u.protocol==='https:'&&!u.username&&!u.password&&hosts.some(h=>u.hostname===h||u.hostname.endsWith('.'+h))){const a=el('a',label);a.href=u.href;a.target='_blank';a.rel='noopener noreferrer';return a}}catch{}return el('span',label)}
function chip(t,multi=false){return el('span',t,'top20-chip'+(multi?' multi':''))}
function render(data){
summary.replaceChildren();root.replaceChildren();
for(const name of names){const s=data.sources?.[name]||{},card=el('div',null,'tile');card.append(el('small',name),el('strong',Number.isInteger(s.eligible)?s.eligible+'개':'—'),el('small',(statusNames[s.state]||s.state||'미수집')+(s.mode?' · '+s.mode:'')),el('small',' · '+time(s.observed_at)));summary.append(card)}
const rows=Array.isArray(data.items)?data.items.filter(g=>g.sources?.some(s=>names.includes(s))).slice(0,20):[];
note.textContent='종합 추천 '+rows.length+'개 · '+time(data.observed_at)+' · '+(data.method||'수집 표본 기준');
if(!rows.length){root.append(el('div','확인 가능한 최신 소재가 없습니다. 다음 수집 결과를 확인하세요.','empty'));return}
rows.forEach((g,i)=>{
 const sources=Array.isArray(g.sources)?g.sources.filter(s=>names.includes(s)):[];
 const evidence=Array.isArray(g.evidence)?g.evidence.filter(e=>names.includes(e.source)):[];
 const row=el('article',null,'top20-row'),rank=el('div',String(i+1).padStart(2,'0'),'top20-rank'),main=el('div'),meta=el('div',null,'top20-meta');
 meta.append(chip(g.kind||'후보',sources.length>1));sources.forEach(s=>meta.append(chip(s)));
 const region=[...new Set(evidence.map(e=>e.region).filter(Boolean))];if(region.length)meta.append(chip(region.join(' · ')));
 main.append(meta,el('h3',g.title||'제목 미제공'));
 const primary=evidence.find(e=>e.metric)||evidence[0];
 if(primary)main.append(el('div',primary.source+' · '+(primary.metric||'인기 지표 미제공')+(primary.source_rank?' · 원본 차트 '+primary.source_rank+'위':''),'metric'));
 const links=el('div',null,'top20-links');for(const s of sources){const e=evidence.find(x=>x.source===s);if(e)links.append(safeLink(e,s+' ↗'))}
 row.append(rank,main,links);
 const wrap=el('div',null,'top20-evidence'),d=el('details');d.append(el('summary','수집 근거 '+evidence.length+'건'));
 evidence.forEach(e=>{const p=el('p');p.append(el('span',e.source+(e.region?' · '+e.region:'')+' · '+(e.kind||'검색')+' · '+(e.metric||'수치 미제공')+' · 관측 '+time(e.observed_at)+' · '),safeLink(e,e.title));d.append(p)});
 wrap.append(d);row.append(wrap);root.append(row)
})
}
fetch('./data/top20.json',{cache:'no-store'}).then(r=>{if(!r.ok)throw Error();return r.json()}).then(d=>{const t=Date.parse(d.observed_at);if(d.schema_version!==1||!Number.isFinite(t)){note.textContent='최신 종합 자료 없음 · 수집 결과 만료';return}render(d);if(Date.now()-t>10800000)note.textContent='갱신 지연 · 마지막 기록 · '+note.textContent}).catch(()=>{note.textContent='종합 TOP20 최초 수집 결과 대기 중'});
})();