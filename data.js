'use strict';
const baseCats = {
  food:['식비','fork','#fa7386'], transport:['교통','bus','#699bfa'], shopping:['쇼핑','bag','#a58aef'],
  cafe:['카페','coffee','#f9b44c'], culture:['문화·여가','ticket','#45c3b4'],
  books:['도서','book','#6386d8'], rent:['주거','house','#9b83a1'], etc:['기타','more','#97a2b4'],
  allowance:['용돈','wallet','#33b897'], salary:['급여','brief','#33a59c']
};
const money=n=>n.toLocaleString('ko-KR')+'원';
function localDay(d=new Date()){return [d.getFullYear(),String(d.getMonth()+1).padStart(2,'0'),String(d.getDate()).padStart(2,'0')].join('-')}
const today=localDay(), current=today.slice(0,7);
function validDate(d){return typeof d==='string' && /^(?!0000)\d{4}-\d\d-\d\d$/.test(d)&& !isNaN(Date.parse(d+'T12:00:00Z')) && new Date(d+'T12:00:00Z').toISOString().slice(0,10)===d}
function plusMonth(m,n){let d=new Date(m+'-01T12:00:00');d.setMonth(d.getMonth()+n);return localDay(d).slice(0,7)}
function lastDay(m){return new Date(+m.slice(0,4),+m.slice(-2),0).getDate()}
const id=()=>crypto.randomUUID(), names=db=>Object.keys(db.cats);
function blank(){return {cats:structuredClone(baseCats),budgets:{},rows:[]}}
function example(){
 const db=blank();
 const examples=[['food',12500,'친구와 점심','학교,친구'],['cafe',4800,'카페 라테','카페'],['transport',20000,'교통카드 충전','통학'],['shopping',39000,'겨울 니트','옷'],['allowance',500000,'이번 달 용돈','정기'],['culture',15000,'영화 관람','영화'],['food',13500,'저녁 식사','친구'],['shopping',25000,'생활용품',''],['cafe',14200,'커피와 디저트','친구'],['transport',15000,'버스비',''],['food',65000,'마트 장보기',''],['culture',10000,'전시회','문화']];
 for(let i=0;i<3;i++){
  const m=plusMonth(current,-i),end=i?lastDay(m):+today.slice(-2);
  db.budgets[m]=300000;
  examples.forEach(([category,a,memo,t],idx)=>{
    const day=category==='allowance'?1:Math.max(1,end-Math.floor(idx*(end-1)/examples.length));
    db.rows.push({id:id(),type:category==='allowance'?'income':'expense',date:m+'-'+String(day).padStart(2,'0'),category,amount:i&&idx!==4?a+i*((idx*7)%10)*500:a,memo,tags:tagsOf(t)})
  });
 }
 return db
}
function tagsOf(value){return [...new Set(value.split(',').map(t=>t.trim()).filter(Boolean))]}
function numeric(v){return /^[0-9]+$/.test(v)&&Number.isSafeInteger(+v)&&+v>0}
function validateRow(r,db){
 if(!validDate(r.date))throw Error('날짜를 YYYY-MM-DD 형식으로 확인해 주세요.');
 if(!['income','expense'].includes(r.type))throw Error('유형은 income 또는 expense여야 합니다.');
 if(!Object.hasOwn(db.cats,r.category))throw Error('등록되지 않은 카테고리입니다. 먼저 '+r.category+' 항목을 등록해 주세요.');
 if(!numeric(r.amount)||typeof r.amount!=='number')throw Error('금액은 1원 이상의 정수로 입력해 주세요.');
 if(typeof r.memo!=='string'||!Array.isArray(r.tags)||r.tags.some(t=>typeof t!=='string')||!r.id||typeof r.id!=='string')throw Error('거래 정보의 형식을 확인해 주세요.');
}
function validateDB(db){
 if(!db||!db.cats||!db.budgets||!Array.isArray(db.rows)||!names(db).length||Array.isArray(db.cats)||typeof db.cats!=='object'||Array.isArray(db.budgets)||typeof db.budgets!=='object')throw Error('포켓노트 백업 파일을 확인해 주세요.');
 const keys=new Set();
 for(let key of names(db)){
  let c=db.cats[key];if(!key.trim()||!Array.isArray(c)||typeof c[0]!=='string'||!c[0]||typeof c[1]!=='string'||!/^#[0-9a-f]{6}$/i.test(c[2]))throw Error('카테고리 정보를 확인해 주세요.')
 }
 for(let [k,v] of Object.entries(db.budgets))if(!validDate(k+'-01')||!numeric(v)||typeof v!=='number')throw Error('예산 정보를 확인해 주세요.');
 for(let r of db.rows){validateRow(r,db);if(keys.has(r.id))throw Error('중복 ID가 있어 저장할 수 없습니다.');keys.add(r.id)}
 return db;
}
function totals(rows){
 let inc=0,out=0,cat=new Map();
 for(let r of rows){
  if(r.type==='income')inc+=r.amount;
  else{out+=r.amount;cat.set(r.category,(cat.get(r.category)||0)+r.amount)}
 }
 return {inc,out,balance:inc-out,parts:[...cat].sort((a,b)=>b[1]-a[1]||a[0].localeCompare(b[0],'ko'))}
}
const columns=['date','type','category','amount','memo','tags'];
function csvText(rows){
 const quote=x=>'"'+String(x).replaceAll('"','""')+'"';
 return '\uFEFF'+columns.join(',')+'\r\n'+rows.map(r=>columns.map(k=>quote(k==='tags'?r.tags.join(','):r[k])).join(',')).join('\r\n')
}
function parseCSV(text,db){
 let data=[],row=[],field='',quoted=false,closed=false;
 text=text.replace(/^\uFEFF/,'').replace(/\r\n?/g,'\n')+'\n';
 for(let i=0;i<text.length;i++){
  let c=text[i];
  if(quoted){
   if(c==='"'){if(text[i+1]==='"'){field+='"';i++}else{quoted=false;closed=true}}else field+=c;
  }else if(c===','||c==='\n'){
    row.push(field);field='';closed=false;
    if(c==='\n'){if(row.length>1||row[0].trim())data.push(row);row=[]}
  }else if(c==='"'&&!field&&!closed)quoted=true;
  else if(closed||c==='"')throw Error('CSV의 큰따옴표와 쉼표를 확인해 주세요.');
  else field+=c
 }
 if(quoted)throw Error('CSV에 닫히지 않은 큰따옴표가 있습니다.');
 const head=(data.shift()||[]).map(h=>h.trim());
 if(head.some(k=>!columns.includes(k))||new Set(head).size!==head.length||!columns.slice(0,4).every(k=>head.includes(k)))throw Error('CSV 첫 줄에 date,type,category,amount가 필요합니다. memo,tags는 선택입니다.');
 if(!data.length)throw Error('가져올 거래가 없습니다.');
 return data.map((line,i)=>{
  try{
   if(line.length>head.length)throw Error('열이 너무 많습니다. 여러 태그는 큰따옴표로 감싸 주세요.');
   let get=k=>line[head.indexOf(k)]||'';
   let category=get('category').trim();
   if(!Object.hasOwn(db.cats,category))category=names(db).find(k=>db.cats[k][0]===category)??category;
   const amt=get('amount').trim();
   let r={id:id(),date:get('date').trim(),type:get('type').trim(),category,amount:numeric(amt)?+amt:0,memo:get('memo'),tags:tagsOf(get('tags'))};
   validateRow(r,db);return r
  }catch(e){throw Error((i+2)+'번째 행 · '+e.message)}
 })
}
