(()=>{
const $=id=>document.getElementById(id), make=(tag,t)=>{let e=document.createElement(tag);e.textContent=t;return e}
const tabs=['종합 TOP20','급상승','커뮤니티','뉴스','검색어','유튜브','쇼츠 소재','이력']
let tab=0,mode=0,history=[],report={},at=0
const when=t=>new Date(t*1000).toLocaleString('ko-KR',{timeZone:'Asia/Seoul',month:'numeric',day:'numeric',hour:'2-digit',minute:'2-digit',hour12:false})
function buttons(id,labels,select){
 const root=$(id)
 if(labels)root.replaceChildren(...labels.map(x=>make('button',x)))
 Array.from(root.children).forEach((b,i)=>{b.setAttribute('aria-pressed',i===0);b.onclick=()=>{
 for(let x of root.children)x.setAttribute('aria-pressed',x===b)
 select(i)}})
}
buttons('modes',null,i=>{
 mode=i;$('kr').hidden=i===1;$('reach-section').hidden=i!==1;$('v2-section').hidden=i===0
 if(i===2)document.querySelector('[data-tab="top20"]').click()
 draw()
})
buttons('kt',tabs,i=>{tab=i;$('source').value='';draw()})
for(const id of ['query','source','period'])$(id).oninput=draw
const type=s=>s==='Google'?4:['SBS','연합뉴스'].includes(s)?3:s.startsWith('YouTube')?5:2
function tReport(){return Date.parse(report.observed_at)/1000}
function chart(){
 let a={}
 for(const c of report.country_charts?.KR||[])a['YouTube '+c.category]=c.entries.flatMap(({id})=>{
 const v=report.videos[id];return v?[[v.title,v.url,v.views?.toLocaleString()+'회']]:[]})
 return a
}
const words=t=>new Set(t.toLowerCase().match(/[가-힣a-z0-9]{2,}/g)||[])
function group(rows){
 const all=[]
 for(const [s,list] of Object.entries(rows)){
 if(tab>=2&&tab<=5&&type(s)!==tab||$('source').value&&s!==$('source').value)continue
 list.forEach(([t,u,m],i)=>{
 if(!t.toLowerCase().includes($('query').value.trim().toLowerCase()))return
 let w=words(t),g=all.find(x=>{
 let n=[...w].filter(a=>x.w.has(a)).length
 return t===x.t||n>=2&&n>=.55*Math.max(w.size,x.w.size)})
 if(!g){g={t,w,links:[],src:new Set(),rank:i+1};all.push(g)}
 g.rank=Math.min(g.rank,i+1);g.src.add(s);g.links.push({s,u,m,t,i:i+1})
 })}
 return all.sort((a,b)=>b.src.size-a.src.size||a.rank-b.rank)
}
function draw(){
 const last=history.at(-1),list=$('kl'),src=$('source'),hours=+$('period').value
 list.replaceChildren()
 const rows=tab===5?chart():{...last?.rows}
 const ytRows=Object.values(chart()).flat()
 if([0,6].includes(tab)&&report.derived_enabled&&Math.abs(tReport()-last?.at)<3600){
 rows.YouTube=Array.from({length:6},(_,i)=>Object.values(chart()).map(a=>a[i]).filter(Boolean)).flat()
 }
 const opts=Object.keys(rows).filter(s=>tab<2||tab>5||type(s)===tab),old=src.value
 src.replaceChildren(new Option('전체 출처',''),...opts.map(s=>new Option(s,s)))
 if(opts.includes(old))src.value=old
 $('period').hidden=[5,7].includes(tab)
 const t=tab===5?Date.parse(report.observed_at)/1000:last?.at
 $('ks').textContent=t?((Date.now()/1000-t>10800||tab!==5&&at>t?'갱신 지연 · 마지막 기록 ':'수집 ')+when(t)+' KST'):'자료 대기 중'
 $('kn').textContent=opts.map(s=>s+' '+(rows[s].length||'미수집')).join('　')
 const prev=history.filter(x=>Math.abs(last.at-x.at-hours*3600)<=1800).sort((a,b)=>Math.abs(last.at-a.at-hours*3600)-Math.abs(last.at-b.at-hours*3600))[0]
 let items=group(rows)
 const positions=history.map(h=>{
 const pos=new Map()
 for(const [s,a] of Object.entries(h.rows))a.forEach(([t,u],i)=>pos.set(s+u+t,i+1))
 return pos
 })
 for(const x of items){
 const a=x.links.map(l=>{const p=prev?.rows[l.s]?.findIndex(r=>r[1]===l.u&&r[0]===l.t);return p>=0?p+1-l.i:null}).filter(n=>n!==null)
 x.delta=a.length?Math.max(...a):null
 x.points=positions.map(pos=>Math.min(...x.links.map(l=>pos.get(l.s+l.u+l.t)||Infinity)))
 x.first=history[x.points.findIndex(Number.isFinite)]?.at
 x.stage=x.src.size>=3?'여러 곳 확산':x.delta>0?'상승':x.delta<0?'하락':x.first===last?.at&&history.length>1?'첫 관측':''
 x.related=ytRows.filter(([title])=>{
 const w=words(title)
 return title===x.t||[...x.w].filter(a=>w.has(a)).length>=2
 })
 x.early=[...x.src].filter(s=>type(s)===2).length>=3&&x.related.length<=3&&report.derived_enabled&&ytRows.length>=15&&last.at-x.first<21600
 
 }
 if(tab===0&&!$('source').value)items.sort((a,b)=>heat(b)-heat(a))
 if(tab===1)items=items.filter(x=>x.delta>0).sort((a,b)=>b.delta-a.delta)
 if(tab===6)items.sort((a,b)=>score(b)-score(a))
 $('hint').textContent=tab===5?'한국 카테고리별 인기 순서 · 제목을 눌러 원본 보기':tab===7?'최근 24시간 수집 기록':(prev?'비교 기준 '+when(prev.at)+' · 같은 출처 내 최대 순위 상승폭':'비교 이력 준비 중 · 상승폭은 관측 후 표시')+(tab===6?' · 소재 점수는 출처 수, 목록 순위, 숫자·질문 포함 여부 기준':' · 제목을 눌러 근거 보기')
 if(tab===0&&!$('source').value)$('hint').textContent+=' · 출처 수, 목록 순위, 순위 상승폭, 검색어 등장 기준'
 if(mode===2)$('hint').textContent+=' · 아래 글로벌 TOP20과 비교'
 if(tab===7){
 for(const h of [...history].reverse()){
 const d=make('details','');d.append(make('summary',when(h.at)+' KST'))
 d.firstChild.style.display='block'
 for(const x of group(h.rows).slice(0,20))d.append(make('p',[...x.src].join(' · ')+'  '+x.t))
 list.append(d)}
 return}
 if(!items.length)list.append(make('p',tab===1&&!prev?'비교할 수집 기록이 쌓이면 순위가 오른 항목을 표시합니다.':'해당 항목이 없습니다.'))
 items.slice(0,[0,1,6].includes(tab)?20:200).forEach((x,i)=>{
 const d=make('details',''),h=make('summary',''),b=make('strong',x.t),body=make('div','')
 b.append(make('small',[...x.src].join(' · ')+(x.links[0].m?'  /  '+x.links[0].m:'')+(x.early?' · 선점 후보':x.stage?' · '+x.stage:'')))
 h.append(make('b',i+1),b,make('em',tab===6?score(x)+'점':x.delta>0?'▲ '+x.delta:x.src.size>1?x.src.size+'곳':'＋'))
 if(x.first&&tab!==5){
 body.append(make('p','24시간 내 첫 관측 '+when(x.first)+' · 출처별 최고 순위 이력'))
 const track=make('section','')
 track.className='track'
 x.points.forEach((r,j)=>{
 const bar=make('span','')
 bar.title=when(history[j].at)+(isFinite(r)?' · '+r+'위':' · 미관측')
 bar.style.height=(isFinite(r)?Math.max(4,48-r*1.4):2)+'px'
 track.append(bar)
 })
 body.append(track)
 if(x.early)body.append(make('p','3개 이상 커뮤니티에서 관측 · 한국 인기 차트 제목 일치 영상 3개 이하. 전체 영상 경쟁도는 알 수 없습니다.'))
 }
 if(tab===6)body.append(make('p','기획 질문  ·  '+x.t+' — 왜 지금 화제가 됐을까?'),make('p','후속편  ·  과거 사례와 비교하면 무엇이 달라졌을까?'))
 for(const l of x.links){
 if(!/^https?:\/\//i.test(l.u))continue
 const a=make('a',l.s+' #'+l.i+'  ↗  '+l.t);a.href=l.s==='Google'?'https://www.google.com/search?q='+encodeURIComponent(l.t):l.u;a.target='_blank';a.rel='noopener noreferrer';body.append(a)}
 if(tab!==5){
 for(const [title,url] of x.related.slice(0,3)){
 if(!/^https:\/\/www\.youtube\.com\//.test(url)||x.links.some(l=>l.u===url))continue
 const link=make('a','관련 영상 ↗ '+title);link.href=url;link.target='_blank';link.rel='noopener';body.append(link)}
 const a=make('a','YouTube 관련 영상 찾기 ↗');a.href='https://www.youtube.com/results?search_query='+encodeURIComponent(x.t);a.target='_blank';a.rel='noopener';body.append(a)}
 d.append(h,body);list.append(d)})
}
function heat(x){
 return (x.src.size-1)*25+Math.min(30,Math.max(0,x.delta||0)*3)+Math.max(0,21-x.rank)+(x.src.has('Google')?8:0)
}
function score(x){return Math.min(100,Math.min(50,15*x.src.size)+Math.max(0,31-x.rank)+(/\d/.test(x.t)?10:0)+(/왜|어떻게|\?/.test(x.t)?10:0))}
const read=n=>fetch('./data/'+n+'.json',{cache:'no-store'}).then(r=>r.json()).catch(()=>({}))
Promise.all([read('kr'),read('latest')]).then(([k,r])=>{
 history=k.history||[];report=r;at=k.at
 if(!history.length&&r.trends?.KR?.items?.length)history=[{at:Date.parse(r.observed_at)/1000,rows:{Google:r.trends.KR.items.map(x=>[x.title,x.url,x.traffic])}}]
 draw()})
})()
