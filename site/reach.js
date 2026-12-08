(() => {
'use strict';
const $=id=>document.getElementById(id), root=$('reach-content'),sel=$('reach-channel');
if(!root||!sel)return;
let report=null;
const names={youtube:'YouTube',bilibili:'빌리빌리',v2ex:'V2EX',github:'GitHub',web:'웹 검색',reddit:'Reddit',twitter:'X',xiaohongshu:'샤오홍슈'};
const states={ok:'수집 성공',NO_RESULTS:'유효한 공개 결과 없음',NEED_LOGIN:'로그인 필요',NEED_SETUP:'설치/설정 필요',RATE_LIMITED:'호출 제한 · 대기',PLATFORM_BLOCKED:'플랫폼 검증 필요 · 자동 중단',SHARED_SEARCH_PAUSED:'공유 검색 서비스 호출 제한',UPSTREAM_BROKEN:'상위 서비스 오류',TIMEOUT:'시간 초과',CLI_UNAVAILABLE:'CLI 응답 없음',INSTALL_FAILED:'설치 실패',INVALID_RESPONSE:'응답 형식 오류',BAD_INPUT:'명령 인수 오류',NOT_FOUND:'검색 결과 없음',BUSY:'채널 사용 중'};
const make=(tag,t,cls)=>{const e=document.createElement(tag);if(t!=null)e.textContent=String(t);if(cls)e.className=cls;return e};
const when=t=>{let n=Date.parse(t);return Number.isFinite(n)?new Date(n).toLocaleString('ko-KR',{timeZone:'Asia/Seoul'})+' KST':'—'};
const fmt=n=>typeof n==='number'?n.toLocaleString('ko-KR'):'—';
function link(u){try{let p=new URL(u);if(p.protocol==='https:'&&!p.username&&!p.password){let a=make('a','원문 보기 ↗');a.href=p.href;a.target='_blank';a.rel='noopener noreferrer';return a}}catch{}return make('span','원문 링크 없음')}
function render(){root.replaceChildren();if(!report)return;let channels=report.channels||{},keys=Object.keys(names).filter(k=>sel.value==='all'||sel.value===k);let success=Object.values(channels).filter(c=>c.status==='ok').length;
$('reach-status').textContent='최근 수집 시도 '+when(report.observed_at)+' · 성공 '+success+'/'+Object.keys(names).length+'개 채널';
for(const k of keys){const c=channels[k];root.append(make('h3',names[k]));if(!c){root.append(make('p','첫 수집 대기'));continue}
root.append(make('p',(states[c.status]||'미확인')+' · '+(c.label||'')+(c.backend?' · '+c.backend:'')+(c.stale?' · 이전 수집 자료':'')+(c.data_at?' · 관측 '+when(c.data_at):'')+(c.retry_at?' · 재시도 제한 '+when(c.retry_at):'')));
let g=make('div',null,'v2-grid');for(const v of c.items||[]){let a=make('article',null,'tile');a.append(make('h3',v.title),make('p',[v.author,v.published_at].filter(Boolean).join(' · ')));let m=v.metrics||{},labels={views:'조회수',likes:'좋아요',comments:'댓글',stars:'별'};let stats=Object.entries(m).filter(([key,n])=>labels[key]&&typeof n==='number').map(([key,n])=>labels[key]+' '+fmt(n));a.append(make('p',stats.join(' · ')||'인기 지표 미제공'),link(v.url));g.append(a)}if(!g.children.length)g.append(make('div','수집 결과 없음','empty'));root.append(g)}
}
sel.onchange=render;
fetch('./data/reach.json',{cache:'no-store'}).then(r=>{if(!r.ok)throw Error();return r.json()}).then(r=>{if(r.schema_version!==1)throw Error();if(r.observed_at&&Date.now()-Date.parse(r.observed_at)>48*3600000){$('reach-status').textContent='수집 결과 만료 · 최근 데이터 없음';return}report=r;render()}).catch(()=>{$('reach-status').textContent='Agent-Reach 최초 수집 결과 대기 중'});
})();