(() => {
'use strict';
const $=id=>document.getElementById(id), root=$('reach-content'),sel=$('reach-channel');
if(!root||!sel)return;
let report=null;
const names={reddit:'Reddit',twitter:'X'};
const states={ok:'수집 성공',NO_RESULTS:'유효한 공개 결과 없음',NEED_LOGIN:'로그인 필요',NEED_SETUP:'설치/설정 필요',RATE_LIMITED:'호출 제한 · 대기',PLATFORM_BLOCKED:'플랫폼 검증 필요 · 자동 중단',SHARED_SEARCH_PAUSED:'공유 검색 서비스 호출 제한',UPSTREAM_BROKEN:'상위 서비스 오류',TIMEOUT:'시간 초과',CLI_UNAVAILABLE:'CLI 응답 없음',INSTALL_FAILED:'설치 실패',INVALID_RESPONSE:'응답 형식 오류',BAD_INPUT:'명령 인수 오류',NOT_FOUND:'검색 결과 없음',BUSY:'채널 사용 중'};
const make=(tag,t,cls)=>{const e=document.createElement(tag);if(t!=null)e.textContent=String(t);if(cls)e.className=cls;return e};
const when=t=>{let n=Date.parse(t);return Number.isFinite(n)?new Date(n).toLocaleString('ko-KR',{timeZone:'Asia/Seoul'})+' KST':'—'};
const fmt=n=>typeof n==='number'?n.toLocaleString('ko-KR'):'—';
function link(u,label='원문 보기 ↗'){try{let p=new URL(u);if(p.protocol==='https:'&&!p.username&&!p.password){let a=make('a',label);a.href=p.href;a.target='_blank';a.rel='noopener noreferrer';return a}}catch{}return make('span','원문 링크 없음')}
function render(){root.replaceChildren();if(!report)return;let channels=report.channels||{},keys=Object.keys(names).filter(k=>sel.value==='all'||sel.value===k);let success=Object.keys(names).filter(k=>channels[k]?.status==='ok').length;
$('reach-status').textContent='최근 수집 시도 '+when(report.observed_at)+' · 성공 '+success+'/'+Object.keys(names).length+'개 채널';
if(sel.value==='all'||sel.value==='common'){
const top=report.common_topics||{},matches=Array.isArray(top.items)?top.items.slice(0,20):[];
root.append(make('h3','Reddit × X 공통 소재 TOP20 (최대 20개)'));
root.append(make('p',(top.status||'양쪽 검색 결과 확인 대기')+' · '+matches.length+'개'));
root.append(make('p',top.method||'공개 검색 제목 및 게시 시각을 교차 비교합니다. 실제 인기 순위는 아닙니다.'));
if(top.dated_counts)root.append(make('p','72시간 내 게시 시각 확인: Reddit '+fmt(top.dated_counts.reddit)+'개 · X '+fmt(top.dated_counts.twitter)+'개'));
const group=make('div',null,'v2-grid');
matches.forEach((m,i)=>{let a=make('article',null,'tile');a.append(make('h3',(i+1)+'. '+m.topic),make('p','공통 단어: '+(m.shared_terms||[]).join(' · ')),make('p','Reddit: '+m.reddit.title),link(m.reddit.url,'Reddit 원문 ↗'),make('p','X: '+m.twitter.title),link(m.twitter.url,'X 원문 ↗'),make('p','자동 일치 후보 · 사실·인기도 검증 필요'));group.append(a)});
if(!matches.length)group.append(make('div','두 플랫폼에서 확인된 공통 후보가 없습니다. 단일 플랫폼 결과는 아래에서 별도로 확인하세요.','empty'));
root.append(group);
if(sel.value==='common')return;
}
for(const k of keys){const c=channels[k];root.append(make('h3',names[k]));if(!c){root.append(make('p','첫 수집 대기'));continue}
root.append(make('p',(states[c.status]||'미확인')+' · '+(c.label||'')+(c.backend?' · '+c.backend:'')+(c.stale?' · 이전 수집 자료':'')+(c.data_at?' · 관측 '+when(c.data_at):'')+(c.retry_at?' · 재시도 제한 '+when(c.retry_at):'')));
let g=make('div',null,'v2-grid');for(const v of c.items||[]){let a=make('article',null,'tile');a.append(make('h3',v.title),make('p',[v.author,v.published_at].filter(Boolean).join(' · ')));let m=v.metrics||{},labels={views:'조회수',likes:'좋아요',comments:'댓글',score:'점수',reposts:'재게시',stars:'별'};let stats=Object.entries(m).filter(([key,n])=>labels[key]&&typeof n==='number').map(([key,n])=>labels[key]+' '+fmt(n));a.append(make('p',stats.join(' · ')||'인기 지표 미제공'),link(v.url));g.append(a)}if(!g.children.length)g.append(make('div','수집 결과 없음','empty'));root.append(g)}
}
sel.onchange=render;
fetch('./data/reach.json',{cache:'no-store'}).then(r=>{if(!r.ok)throw Error();return r.json()}).then(r=>{if(r.schema_version!==1)throw Error();if(r.observed_at&&Date.now()-Date.parse(r.observed_at)>48*3600000){$('reach-status').textContent='수집 결과 만료 · 최근 데이터 없음';return}report=r;render()}).catch(()=>{$('reach-status').textContent='Agent-Reach 최초 수집 결과 대기 중'});
})();