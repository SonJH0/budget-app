'use strict';
const $=s=>document.querySelector(s), app=$('#app'), box=$('#box');
const paths={
 plus:'M12 5v14M5 12h14',prev:'m15 6-6 6 6 6',next:'m9 6 6 6-6 6',down:'m6 9 6 6 6-6',
 close:'m6 6 12 12M6 18 18 6',in:'M18 6 6 18m0-10v10h10',out:'M6 18 18 6M8 6h10v10',
 folder:'M3 6q0-2 2-2h5l3 3h6q2 0 2 2v9q0 2-2 2H5q-2 0-2-2zM3 10h18',
 ledger:'M5 5a2 2 0 0 1 2-2h12v18H7a2 2 0 0 1-2-2ZM5 19q0-2 2-2h12M9 7h6',
 wallet:'M3 7q0-3 3-3h11v4M3 6v12q0 2 2 2h14q2 0 2-2V9q0-2-2-2H3M21 12h-5a2 2 0 0 0 0 4h5',
 settings:'M4 7h6m4 0h6M4 17h10m4 0h2M14 7a2 2 0 1 1-4 0 2 2 0 0 1 4 0M18 17a2 2 0 1 1-4 0 2 2 0 0 1 4 0',
 search:'M17 10.5a6.5 6.5 0 1 1-13 0 6.5 6.5 0 1 1 13 0M15.5 15.5 21 21',
 filter:'M3 7h4m4 0h10M3 17h10m4 0h4M11 7a2 2 0 1 1-4 0 2 2 0 1 1 4 0M17 17a2 2 0 1 1-4 0 2 2 0 0 1 4 0',
 more:'M5 12h.2M12 12h.2M19 12h.2',
 edit:'M14 5l5 5M4 20l5-1L21 7l-4-4L5 15z',
 fork:'M4 3v6a3 3 0 0 0 6 0V3M7 3v18M18 21V3q-5 2-4 12h4',
 bag:'M4 8h16l1 13H3zM8 10V7a4 4 0 0 1 8 0v3',
 coffee:'M3 8h14v5q0 6-6 6H9q-6 0-6-6ZM17 9h2q3 0 2 3t-4 2M6 4V2m4 2V2m4 2V2',
 bus:'M5 6q0-3 3-3h8q3 0 3 3v11q0 2-2 2H7q-2 0-2-2ZM5 12h14M5 6h14M8 15.5h.3M16 15.5h-.3M7 19v2m10-2v2',
 ticket:'M3 5h18v5a2 2 0 0 0 0 4v5H3v-5a2 2 0 0 0 0-4ZM15 6v2m0 3v2m0 3v2',
 book:'M12 6Q8 3 3 5v14q5-2 9 1 4-3 9-1V5q-5-2-9 1v14',
 house:'M3 11l9-8 9 8m-16 0v10h14V11M10 21v-7h4v7',
 brief:'M3 7h18v13H3zM9 7V4h6v3M3 12q9 3 18 0m-9 0v3',
 tag:'M3 3h10l9 9-10 10-9-9ZM8 8h.1',
 trash:'M3 6h18m-15 0 1 15h10l1-15M9 6V3h6v3m-5 4v7m4-7v7',
 upload:'M12 16V3m-5 5 5-5 5 5M4 15v5h16v-5',download:'M12 3v13m-5-5 5 5 5-5M4 16v5h16v-5',
 check:'m4 12 5 5L20 6',pie:'M10 3a9 9 0 1 0 11 11H10ZM14 2v8h8a9 9 0 0 0-8-8Z'
};
const icon=k=>'<svg aria-hidden="true" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="'+(k==='more'?3.3:1.85)+'" stroke-linecap="round" stroke-linejoin="round"><path d="'+(Object.hasOwn(paths,k)?paths[k]:paths.tag)+'"/></svg>';
const esc=x=>String(x??'').replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;').replaceAll('"','&quot;').replaceAll("'","&#39;");
const btn=(a,k,t,cls='tool',v='')=>'<button type="button" class="'+cls+'" aria-label="'+esc(t)+'" title="'+esc(t)+'" data-act="'+a+'" data-value="'+esc(v)+'">'+icon(k)+'</button>';
const named=(a,k,t,cls='primary')=>'<button type="button" class="'+cls+'" data-act="'+a+'">'+(k?icon(k):'')+t+'</button>';
const option=(a,k,title,sub,v='',on=false)=>'<button type="button" class="option '+(on?'active':'')+'" data-act="'+a+'" data-value="'+esc(v)+'">'+icon(k)+'<span>'+esc(title)+'<small>'+esc(sub)+'</small></span>'+(on?icon('check'):'')+'</button>';
const field=(t,name,val='',type='text',attr='')=>'<label>'+t+'<input type="'+type+'" name="'+name+'" value="'+esc(val)+'" '+attr+'></label>';
const opt=(k,n,sel)=>'<option value="'+esc(k)+'" '+(sel===k?'selected':'')+'>'+esc(n)+'</option>';
const key='pocket-note-v1';
let raw=null,store=null,db=null,blocked=false;
try{
 raw=localStorage.getItem(key);
 store=raw?JSON.parse(raw):{active:'demo',demo:example(),mine:blank()};
 validateDB(store.demo);validateDB(store.mine);
 db=store[store.active];if(!db)throw Error();
}catch{blocked=true}
let page='home',month=current,query='',filters={},limit=10,toastId,submitForm,exportMode='month',pending=null;
const allRows=()=>db.rows.slice().sort((a,b)=>b.date.localeCompare(a.date));
const byMonth=m=>allRows().filter(r=>r.date.startsWith(m));
const activeName=()=>store.active==='demo'?'예시 장부':'내 장부';
const timeName=m=>+m.slice(0,4)+'년 '+Number(m.slice(-2))+'월';
const samePage=()=>{limit=10;query='';filters={}};
function notify(msg){clearTimeout(toastId);$('#toast').textContent=msg;toastId=setTimeout(()=>$('#toast').textContent='',3100)}
function error(e){const msg=e.message||String(e);if(box.open&&$('#error'))$('#error').textContent=msg;else notify(msg)}
function popup(title,body,fn){
 box.innerHTML='<div class="between"><h2 id="dialogTitle">'+esc(title)+'</h2>'+btn('close','close','닫기','tool x')+'</div>'+body+'<div id="error" role="alert" class="error"></div>';
 submitForm=fn;if(!box.open)box.showModal();box.scrollTop=0;
}
function form(title,body,submit,fn,extra=''){
 popup(title,'<form>'+body+'<div class="formActions">'+(extra||named('close','','취소','soft'))+'<button class="primary" type="submit">'+submit+'</button></div></form>',fn)
}
function save(change,message,reset=false){
 try{
  if(localStorage.getItem(key)!==raw)throw Error('다른 창에서 장부가 변경됐어요. 새로고침 후 다시 시도해 주세요.');
  let next=structuredClone(store);
  change(next[next.active],next);validateDB(next[next.active]);
  let data=JSON.stringify(next);localStorage.setItem(key,data);store=next;db=next[next.active];raw=data;
 }catch(e){error(e instanceof DOMException?'저장 공간과 브라우저 설정을 확인해 주세요. 기존 장부는 유지됩니다.':e);return false}
 if(reset)samePage();box.close();render();notify(message);return true
}
function badge(k){
 const [,type,color]=db.cats[k];
 return '<span class="catIcon" style="color:'+color+';background:'+color+'20">'+icon(type)+'</span>'
}
function period(){
 return '<div class="period"><div class="periodpick">'+btn('prev','prev','이전 달')+'<button class="month" data-act="month" aria-label="월 선택 '+timeName(month)+'">'+timeName(month)+'</button>'+btn('next','next','다음 달')+'</div>'+named('add','plus','거래 추가')+'</div>'
}
function balance(t){
 return '<section class="card balance"><h2>이번 달 잔액</h2><div class="total '+(Math.abs(t.balance)>=1e8?'long':'')+'">'+t.balance.toLocaleString('ko-KR')+'<span>원</span></div><img class="pig" src="pig.svg" alt=""><div class="statrow">'+[['in','inc','수입',t.inc],['out','exp','지출',t.out]].map(([i,c,s,n])=>'<div class="stat"><i class="'+c+'">'+icon(i)+'</i><div><span>'+s+'</span><strong>'+money(n)+'</strong></div></div>').join('')+'</div></section>'
}
function budgetCard(t){
 const b=db.budgets[month],p=b?t.out/b*100:0;
 return '<section class="card budget"><div class="between"><h2>'+icon('wallet')+'월 예산</h2>'+named('budget','edit',b?'예산 수정':'예산 설정','small')+'</div>'+(b?'<div class="budgetMain between"><div class="big '+(t.out>b?'exp':'')+'">'+money(Math.abs(b-t.out))+'<span>'+(t.out>b?'초과했어요':'남았어요')+'</span></div></div><div><div class="track"><div style="width:'+Math.min(100,p)+'%"></div></div><div class="between note"><span><b class="exp">'+Number(p.toFixed(1))+'%</b> 사용</span><span class="muted">예산 '+money(b)+'</span></div></div>':'<div class="budgetMain big">'+money(t.out)+'<span>사용했어요</span></div><p class="hint">예산을 설정하면 남은 금액과 사용률을 확인할 수 있어요.</p>')+'</section>'
}
function donut(t){
 let angle=0;let fill=t.parts.map(([k,a])=>{let start=angle;angle+=a/t.out*100;return db.cats[k][2]+' '+start+'% '+angle+'%'}).join(',');
 return '<section class="card analysis"><div class="between"><h2>카테고리별 지출</h2><span class="muted">'+Number(month.slice(-2))+'월</span></div><div class="donut" style="background:'+(fill?'conic-gradient('+fill+')':'#f1f1f5')+'"><div class="hole"><span class="muted">총 지출</span><strong>'+money(t.out)+'</strong></div></div><div class="legend">'+(t.parts.map(([k,n])=>'<div class="line"><i class="dot" style="background:'+db.cats[k][2]+'"></i><b>'+esc(db.cats[k][0])+'</b><span>'+Number((n/t.out*100).toFixed(1))+'%</span><strong>'+money(n)+'</strong></div>').join('')||'<p class="hint" style="text-align:center">아직 지출 내역이 없어요.</p>')+'</div></section>'
}
function render(){
 if(blocked){app.innerHTML='<section class="card empty">장부를 불러오지 못했습니다. 브라우저의 저장 권한을 확인해 주세요. 기존 데이터는 덮어쓰지 않았습니다.</section>';return}
 $('#ledger').innerHTML=icon('ledger')+activeName()+icon('down');$('.tools .tool').innerHTML=icon('folder');
 document.querySelectorAll('nav button').forEach(b=>{b.classList.toggle('selected',b.dataset.act===page);b.setAttribute('aria-current',b.dataset.act===page?'page':'false')});
 const t=totals(byMonth(month));
 if(page==='categories'){
  app.innerHTML='<div class="period"><h2>카테고리 관리</h2>'+named('newCat','plus','카테고리 추가')+'</div><div class="catGrid">'+names(db).map(k=>'<div class="card catInfo">'+badge(k)+'<div><b>'+esc(db.cats[k][0])+'</b><small>'+esc(k)+' · 거래 '+db.rows.filter(r=>r.category===k).length+'건</small></div>'+btn('removeCat','trash',db.cats[k][0]+' 삭제','tool',k)+'</div>').join('')+'</div>';return
 }
 app.innerHTML=period()+'<div class="grid">'+balance(t)+budgetCard(t)+(page==='stats'?stats(t):'<section class="card history"><div class="between top"><h2>거래 내역<span id="count" class="count"></span></h2><div class="actions"><div class="search">'+icon('search')+'<input type="search" id="search" value="'+esc(query)+'" aria-label="거래 검색" placeholder="거래 검색"></div>'+named('filter','filter','필터','border filterBtn '+(Object.values(filters).some(Boolean)?'active':''))+'</div></div><div id="list"></div></section>')+donut(t)+'</div>';
 if(page==='home')renderRows()
}
function renderRows(){
 let f=filters,periodSet=f.start||f.end,q=query.toLowerCase().trim();
 let rows=(periodSet?allRows():byMonth(month)).filter(r=>(!f.start||r.date>=f.start)&&(!f.end||r.date<=f.end)&&(!f.category||r.category===f.category)&&(!f.type||r.type===f.type)&&(!f.tag||r.tags.includes(f.tag))&&[r.memo,db.cats[r.category][0],r.category,...r.tags,...r.tags.map(x=>'#'+x)].some(v=>v.toLowerCase().includes(q)));
 $('#count').textContent=rows.length+'건';
 $('#list').innerHTML=(Object.values(f).some(Boolean)?'<div class="between" style="padding:0 24px 12px"><span class="muted clip">'+esc([periodSet?(f.start||'처음')+' ~ '+(f.end||'오늘 이후 포함'):'',f.category?db.cats[f.category][0]:'',f.type?(f.type==='expense'?'지출':'수입'):'',f.tag?'#'+f.tag:''].filter(Boolean).join(' · '))+'</span>'+named('reset','','초기화','small')+'</div>':'')+
 (rows.slice(0,limit).map(r=>{
  let name=db.cats[r.category][0],isIn=r.type==='income';
  return '<div class="row"><button class="details" data-act="edit" data-value="'+esc(r.id)+'"><time datetime="'+r.date+'" title="'+r.date+'">'+(periodSet?r.date.slice(2).replaceAll('-','.'):r.date.slice(5).replace('-','.'))+'</time>'+badge(r.category)+'<span class="desc"><b>'+esc(r.memo||name)+'</b><small>'+esc(name+r.tags.map(t=>'  #'+t).join(''))+'</small></span><span class="amount '+(isIn?'inc':'')+'">'+(isIn?'+':'−')+money(r.amount)+'</span></button>'+btn('edit','more','거래 수정 또는 삭제','tool more',r.id)+'</div>'
 }).join('')||'<div class="empty"><div class="iconBg">'+icon('ledger')+'</div>'+(query||Object.values(f).some(Boolean)?'검색 결과가 없어요.'+named('reset','','검색 지우기','plain'):'<b>아직 거래 내역이 없어요</b>수입이나 지출을 기록해 보세요.<br>'+named('add','plus','첫 거래 추가','border'))+'</div>')+(rows.length>limit?named('more','down','더 보기','moreRows'):'')
}
function stats(t){
 let months=Array.from({length:6},(_,i)=>plusMonth(month,i-5)).filter(m=>validDate(m+'-01')).map(m=>({m,...totals(byMonth(m))}));
 let max=Math.max(1,...months.flatMap(o=>[o.inc,o.out]));
 return '<section class="card"><h2>월별 수입과 지출</h2><div class="chartArea">'+months.map(o=>'<button class="bar '+(month===o.m?'on':'')+'" data-act="pick" data-value="'+o.m+'" title="'+timeName(o.m)+' 수입 '+money(o.inc)+' · 지출 '+money(o.out)+'"><div style="height:'+o.inc/max*100+'%;background:#41c4a6"></div><div style="height:'+o.out/max*100+'%;background:#fa7386"></div><span>'+Number(o.m.slice(5))+'월</span></button>').join('')+'</div><div class="line"><i class="dot" style="background:#41c4a6"></i>수입<i class="dot" style="background:#fa7386;margin-left:16px"></i>지출</div><div>'+months.reverse().map(o=>'<div class="line summaryLine"><span class="muted">'+timeName(o.m)+'</span><span class="inc">+'+money(o.inc)+'</span><span class="exp">−'+money(o.out)+'</span></div>').join('')+'</div></section>'
}
const catOptions=(sel,all=false)=>'<label>카테고리<select name="category">'+(all?opt('','전체',sel):'')+names(db).map(k=>opt(k,db.cats[k][0],sel)).join('')+'</select></label>';
const amountField=v=>field('금액 (원)','amount',v||'','text','id="amount" inputmode="numeric" placeholder="0" required');
function amountOf(v){let s=v.replaceAll(',','').trim();if(!numeric(s))throw Error('금액을 1원 이상의 정수로 입력해 주세요.');return +s}
function entry(key){
 const r=key?db.rows.find(r=>r.id===key):{date:month===current?today:month+'-01',type:'expense',memo:'',tags:[],category:names(db).includes('food')?'food':names(db)[0]};
 form(key?'거래 수정':'거래 추가',
 '<input type="hidden" name="type" value="'+r.type+'"><div class="tabs">'+['expense','income'].map(t=>'<button type="button" data-act="kind" data-value="'+t+'" class="'+(r.type===t?'on':'')+'">'+(t==='expense'?'지출':'수입')+'</button>').join('')+'</div>'+
 amountField(r.amount)+field('내용 (메모)','memo',r.memo,'text','placeholder="예: 친구와 점심"')+
 '<div class="pair">'+field('날짜','date',r.date,'date','required min="0001-01-01" max="9999-12-31"')+catOptions(r.category)+'</div>'+
 field('태그 (선택)','tags',r.tags.join(', '),'text','placeholder="쉼표로 구분해 주세요"')+
 '<p class="hint">'+activeName()+'에 저장됩니다.</p>',key?'수정 저장':'저장하기',v=>{
  const item={...v,id:key||id(),memo:v.memo.trim(),amount:amountOf(v.amount),tags:tagsOf(v.tags)};
  validateRow(item,db);
  if(save(d=>{if(key)d.rows[d.rows.findIndex(x=>x.id===key)]=item;else d.rows.unshift(item)},key?'거래를 수정했어요.':'거래를 저장했어요.',true)){month=item.date.slice(0,7);render()}
 },key?'<button type="button" class="danger" data-act="delete" data-value="'+esc(key)+'">거래 삭제</button>':'')
}
function confirmBox(title,text,ok,fn){form(title,'<p class="hint">'+esc(text)+'</p>',ok,fn)}
function setMonth(m){if(!validDate(m+'-01'))throw Error('올바른 연월을 선택해 주세요.');month=m;samePage();box.close();render()}
function datePair(a,b){return '<div class="pair">'+field('시작일','start',a,'date')+field('종료일','end',b,'date')+'</div>'}
function dateCheck(v){if((v.start&&!validDate(v.start))||(v.end&&!validDate(v.end))||(v.start&&v.end&&v.start>v.end))throw Error('시작일과 종료일을 확인해 주세요.')}
function dataMenu(){
 popup('데이터 관리','<div class="stack"><p class="hint">현재 선택한 <b>'+activeName()+'</b>의 거래 '+db.rows.length+'건입니다. 이 브라우저의 저장소를 지우거나 게스트 창을 닫기 전에 백업해 주세요.</p>'+
 option('import','upload','CSV 가져오기','기존 거래에 새 내역 추가')+
 option('export','download','CSV 내보내기','월별 또는 기간별 거래 저장')+
 option('backup','folder','전체 백업','거래, 예산, 카테고리를 JSON으로 저장')+
 option('restore','ledger','백업 복원','선택한 장부를 백업 내용으로 교체')+'</div>')
}
function download(name,text,type){let a=document.createElement('a');a.href=URL.createObjectURL(new Blob([text],{type:type+';charset=utf-8'}));a.download=name;document.body.append(a);a.click();a.remove();setTimeout(()=>URL.revokeObjectURL(a.href),30000);box.close();notify('파일 다운로드를 요청했어요.')}
function exportBox(){
 let range=exportMode==='range';
 form('CSV 내보내기','<div class="tabs"><button type="button" data-act="mode" data-value="month" class="'+(!range?'on':'')+'">월별</button><button type="button" data-act="mode" data-value="range" class="'+(range?'on':'')+'">기간 지정</button></div>'+(range?datePair(month+'-01',month+'-'+lastDay(month)):field('내보낼 월','month',month,'month','required'))+'<p class="hint">UTF-8 CSV로 거래 내역을 저장합니다. ID와 예산은 전체 백업에 포함됩니다.</p>','내보내기',v=>{
  if(range){dateCheck(v);if(!v.start||!v.end)throw Error('시작일과 종료일을 모두 지정해 주세요.')}
  else if(!validDate(v.month+'-01'))throw Error('내보낼 월을 선택해 주세요.');
  let rows=range?allRows().filter(r=>r.date>=v.start&&r.date<=v.end):byMonth(v.month);
  download('포켓노트-'+(range?v.start+'_'+v.end:v.month)+'-'+rows.length+'건.csv',csvText(rows),'text/csv')
 })
}
function openFile(csv){
 pending=null;
 form(csv?'CSV 가져오기':'백업 복원','<p class="hint">'+(csv?'첫 줄에 date, type, category, amount 열이 필요합니다. memo와 tags는 선택입니다. 같은 파일을 다시 가져오면 거래가 중복됩니다.':'포켓노트에서 저장한 JSON 백업을 선택하세요.')+'</p><label>파일 선택<input type="file" accept="'+(csv?'.csv':'.json')+'" name="file" required></label>','내용 확인',async v=>{
  let text=await v.file.text();let content;
  if(csv)content=parseCSV(text,db);
  else{try{content=validateDB(JSON.parse(text))}catch{throw Error('유효한 포켓노트 JSON 백업을 선택해 주세요.')}}
  if(!box.open)return;
  confirmBox(csv?'거래 가져오기':'장부 복원',csv?activeName()+'에 거래 '+content.length+'건을 추가합니다.':activeName()+'의 현재 기록을 백업의 거래 '+content.rows.length+'건과 예산, 카테고리로 교체합니다. 기존 기록은 사라집니다.',csv?'가져오기':'교체하기',()=>{
   if(save((d,s)=>{if(csv)d.rows=content.reverse().concat(d.rows);else s[s.active]=content},csv?content.length+'건을 가져왔어요.':'장부를 복원했어요.',true)){
    month=allRows()[0]?.date.slice(0,7)||current;page='home';render()
   }
  })
 })
}
function act(a,v,b){
 if(blocked)return;
 switch(a){
 case 'home':case 'stats':case 'categories':page=a;samePage();render();break;
 case 'add':entry();break;
 case 'edit':entry(v);break;
 case 'kind':{
  let f=b.form;f.elements.type.value=v;
  box.querySelectorAll('[data-act=kind]').forEach(x=>x.classList.toggle('on',x===b));
  const k=v==='income'?'allowance':'food';if(Object.hasOwn(db.cats,k))f.elements.category.value=k;break}
 case 'delete':{const r=db.rows.find(r=>r.id===v);confirmBox('거래를 삭제할까요?',r.date+' · '+(r.memo||db.cats[r.category][0])+' · '+money(r.amount)+' 기록이 삭제됩니다.','삭제하기',()=>save(d=>{d.rows=d.rows.filter(r=>r.id!==v)},'거래를 삭제했어요.'));break}
 case 'next':case 'prev':setMonth(plusMonth(month,a==='next'?1:-1));break;
 case 'pick':setMonth(v);break;
 case 'month':form('조회할 월',field('연월','month',month,'month','required'),'선택',x=>setMonth(x.month),'<button type="button" class="soft" data-act="pick" data-value="'+current+'">이번 달</button>');break;
 case 'close':box.close();break;
 case 'more':limit+=20;renderRows();break;
 case 'budget':form(timeName(month)+' 예산',amountField(db.budgets[month])+'<p class="hint">이달에 사용할 지출 한도를 입력해 주세요. 초과 금액은 가계부에 표시됩니다.</p>','저장하기',x=>{let n=amountOf(x.amount);save(d=>d.budgets[month]=n,'예산을 저장했어요.')},db.budgets[month]?named('clearBudget','','설정 해제','danger'):'');break;
 case 'clearBudget':confirmBox('예산 설정 해제',timeName(month)+'의 예산 설정만 지웁니다.','해제하기',()=>save(d=>delete d.budgets[month],'예산 설정을 해제했어요.'));break;
 case 'ledger':popup('장부 선택','<div class="stack">'+option('switch','wallet','내 장부','개인 수입과 지출을 기록하는 공간','mine',store.active==='mine')+option('switch','ledger','예시 장부','가상 거래로 기능을 연습하는 공간','demo',store.active==='demo')+'<p class="hint">두 장부는 별도로 저장됩니다. 현재 브라우저에서만 기록을 확인할 수 있어요.</p></div>');break;
 case 'switch':if(save((d,s)=>{s.active=v},v==='mine'?'내 장부를 열었어요.':'예시 장부를 열었어요.',true)){month=current;page='home';render()}break;
 case 'filter':form('거래 필터','<p class="hint">날짜를 비우면 선택한 월에서 검색합니다. 기간은 거래 목록에만 적용됩니다.</p>'+datePair(filters.start,filters.end)+'<div class="pair"><label>거래 유형<select name="type">'+[['','전체'],['expense','지출'],['income','수입']].map(([k,t])=>opt(k,t,filters.type)).join('')+'</select></label>'+catOptions(filters.category,true)+'</div>'+field('태그','tag',filters.tag,'text','placeholder="정확한 태그 한 개"'),'적용하기',x=>{dateCheck(x);filters={...x,tag:x.tag.trim()};limit=10;box.close();render()},named('reset','','초기화','soft'));break;
 case 'reset':samePage();box.close();render();break;
 case 'newCat':form('카테고리 추가',field('카테고리 이름','name','','text','maxlength="32" required placeholder="예: 문구"')+'<p class="hint">CSV의 category 열에도 이 이름을 사용합니다.</p>','추가하기',x=>{
  const n=x.name.trim();if(!n||['__proto__','prototype','constructor'].includes(n))throw Error('다른 이름으로 입력해 주세요.');
  if(Object.hasOwn(db.cats,n)||names(db).some(k=>db.cats[k][0]===n))throw Error('이미 등록한 카테고리입니다.');
  save(d=>d.cats[n]=[n,'tag',['#fa8c5c','#7864e1','#42acaf','#6094e4','#cc67ba'][names(d).length%5]],'카테고리를 추가했어요.')
 });break;
 case 'removeCat':if(db.rows.some(x=>x.category===v))throw Error('사용 중인 카테고리입니다. 거래의 분류를 먼저 변경해 주세요.');
 if(names(db).length<=1)throw Error('카테고리가 한 개 이상 필요합니다.');
 confirmBox('카테고리 삭제',db.cats[v][0]+' 카테고리를 삭제할까요?','삭제하기',()=>save(d=>delete d.cats[v],'카테고리를 삭제했어요.'));break;
 case 'data':dataMenu();break;
 case 'backup':download('포켓노트-'+activeName()+'-'+today+'.json',JSON.stringify(db,null,2),'application/json');break;
 case 'import':case 'restore':openFile(a==='import');break;
 case 'export':exportMode='month';exportBox();break;
 case 'mode':exportMode=v;exportBox();break;
 }
}
document.addEventListener('click',e=>{let b=e.target.closest('[data-act]');if(b)try{act(b.dataset.act,b.dataset.value,b)}catch(e){error(e)}});
document.addEventListener('input',e=>{if(e.target.id==='search'){query=e.target.value;limit=10;renderRows()}});
box.addEventListener('submit',async e=>{e.preventDefault();try{await submitForm(Object.fromEntries(new FormData(e.target)))}catch(e){error(e)}});
window.addEventListener('storage',e=>{if(e.key===key||e.key===null)notify('다른 창에서 변경됐어요. 새로고침해 주세요.')});
render();
