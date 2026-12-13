'use strict';
const $ = (selector, root=document) => root.querySelector(selector);
const $$ = (selector, root=document) => [...root.querySelectorAll(selector)];
const e = v => String(v??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const fmt = v => Number(v??0).toLocaleString("zh-CN");
const hex = n => '#'+Math.max(0,Number(n)||0).toString(16).padStart(6,'0').slice(-6);
const symbols={
 home:'M3 10 12 3l9 7v10H3z M9 20v-7h6v7',pet:'M3 12a9 9 0 1 0 18 0 9 9 0 1 0-18 0 M3 12h6m6 0h6 M9 12a3 3 0 1 0 6 0 3 3 0 1 0-6 0',
 gift:'M3 8h18v5H3z M5 13v8h14v-8 M12 8v13 M12 8C4 8 4 1 8 3c2 1 3 3 4 5Zm0 0c8 0 8-7 4-5-2 1-3 3-4 5Z',
 bag:'M4 21V9c0-7 16-7 16 0v12z M8 21v-7h8v7 M8 10h8 M9 5V3h6v2',
 bolt:'m14 2-11 12h8l-1 8 11-13h-8z',person:'M5 21v-3c0-6 14-6 14 0v3 M8 7a4 4 0 1 0 8 0 4 4 0 1 0-8 0',
 map:'m3 5 6-2 6 2 6-2v16l-6 2-6-2-6 2z M9 3v16m6-14v16',
 save:'M4 3h13l4 4v14H3V3z M7 3v6h9V3 M7 21v-8h10v8',history:'M4 5v6h6 M4 11a8.5 8.5 0 1 1 1 6 M12 7v5l3 2',
 exit:'M9 4H4v16h5 M9 12h12m-5-5 5 5-5 5',reset:'M20 4v6h-6 M20 10a8 8 0 1 0 0 5',
 add:'M12 5v14M5 12h14',right:'m9 5 7 7-7 7',left:'m15 5-7 7 7 7',close:'m6 6 12 12M18 6 6 18',
 search:'M4 10a6.5 6.5 0 1 0 13 0 6.5 6.5 0 1 0-13 0 M15 15l6 6',menu:'M3 6h18M3 12h18M3 18h18',
 coin:'M3 12a9 9 0 1 0 18 0 9 9 0 1 0-18 0 M15 8h-4a2 2 0 0 0 0 4h2a2 2 0 0 1 0 4H9m3-10v2m0 8v2',
 heal:'M9 3h6v6h6v6h-6v6H9v-6H3V9h6z',star:'m12 2 3 6 7 1-5 5 1 7-6-3-6 3 1-7-5-5 7-1Z',
 cube:'m12 3 9 5v9l-9 5-9-5V8z M3 8l9 5 9-5m-9 5v9M7 6l9 5',
 play:'M6 4v16l14-8Z',tick:'m4 12 5 5L20 6',edit:'m4 16 12-12 4 4L8 20H4z M14 6l4 4',undo:'m8 4-6 6 6 6 M2 10h12a6 6 0 0 1 6 6v3',
 flash:'m12 3 3 6 6 3-6 3-3 6-3-6-6-3 6-3z',clock:'M3 12a9 9 0 1 0 18 0 9 9 0 1 0-18 0M12 7v5l4 2',
 leaf:'M5 18Q0 3 21 4q-1 19-16 14Zm-2 3 12-12',water:'M12 2C10 6 5 10 5 14a7 7 0 0 0 14 0c0-4-5-8-7-12ZM8 14q0 3 3 3',
 fire:'M8 4c4 8-6 7-3 14 2 5 13 5 14-2 1-4-1-7-4-9 0 2 0 3-2 4 0-5-3-7-5-7Z',
 wing:'M3 19 8 8l13-4-3 6-6 2 4 1-3 4H8l-2 3',snow:'m3 7 18 10M3 17 21 7M12 2v20m-3-3 3-3 3 3M9 5l3 3 3-3',
 settings:'M4 7h5m6 0h5M4 17h10m5 0h1M9 7a3 3 0 1 0 6 0 3 3 0 1 0-6 0 M14 17a2.5 2.5 0 1 0 5 0 2.5 2.5 0 1 0-5 0'
};
const ic=k=>`<svg class="ic" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="${symbols[k]||symbols.star}"/></svg>`;
const bot=color=>`<svg class="bot" viewBox="0 0 80 80" aria-hidden="true"><path d="M40 8v12M12 37v15m56-15v15" fill="none" stroke="#8fc1dd" stroke-width="6" stroke-linecap="round"/><circle cx="40" cy="8" r="5" fill="#83e6cf"/><rect x="10" y="16" width="60" height="53" rx="25" stroke="#dfedff" stroke-width="4" fill="${hex(color)}"/><rect x="17" y="26" width="46" height="31" rx="15" fill="#142c4c" stroke="#c8f0ff" stroke-width="3"/><path d="M31 37v9m18-9v9" stroke="#adfff4" stroke-width="6" stroke-linecap="round"/><path d="M34 62h12" stroke="#fff" stroke-width="3" stroke-linecap="round"/></svg>`;
const art=`<svg class="orbitart" viewBox="0 0 430 138" fill="none" aria-hidden="true">
<defs><linearGradient id="planet" x2=".7" y2=".9"><stop stop-color="#77c9ed"/><stop offset="1" stop-color="#3974d6"/></linearGradient><clipPath id="planetClip"><circle cx="295" cy="83" r="72"/></clipPath></defs>
<g stroke="#99d7ff" opacity=".24"><path d="M406-42C418 43 271 125 74 146M460-32C459 65 350 134 180 159"/><circle cx="293" cy="83" r="95" stroke-dasharray="3 5"/></g>
<g fill="#bee4ff"><circle cx="78" cy="51" r="1.5"/><circle cx="180" cy="31" r="2"/><circle cx="377" cy="36" r="1.5"/><circle cx="108" cy="110" r="2"/><circle cx="136" cy="19" r="1.2"/><circle cx="395" cy="81" r="2"/></g>
<path d="m135 55 2 8 8 2-8 2-2 8-2-8-8-2 8-2Z" fill="#95efff"/><circle cx="295" cy="83" r="72" fill="url(#planet)"/>
<g clip-path="url(#planetClip)" fill="#174ca8" opacity=".26" transform="rotate(-19 295 83)"><path d="M205 60q60 15 85 5t100-5v15q-55-8-100 1t-85-3zM204 90q76 15 115-1t100 12v90H204z"/><path d="M226 26h142v10H226z"/></g>
<path d="M226 68c-38 19-60 36-57 45 5 15 65 6 135-17 71-24 124-53 119-68-3-8-30-9-68-3" stroke="#96def2" stroke-width="6" stroke-linecap="round"/><path d="M217 127c58-5 171-49 199-74" stroke="#cbefff" stroke-width="1.5" stroke-dasharray="2 5"/>
<circle cx="195" cy="95" r="6" fill="#fcd399"/><path d="M66 33 42 44l11 4 4 12 9-27Z" fill="#7eabd6"/></svg>`;
const nav=[['home','角色总览','home','工作台'],['atlas','内容与活动','star'],['profile','角色与 NoNo','person'],['party','精灵管理','pet','游戏管理'],['give','图鉴与发放','gift'],['items','物品仓库','bag'],['base','基地与装扮','cube'],['rules','战斗设置','bolt'],['world','地图与任务','map'],['saves','存档备份','history','维护']];
const tabLabels={party:['背包','仓库'],items:['已持有','发放物品'],base:['基地家具','角色装扮']};
const palette={1:['#def5e9','#087356','leaf'],2:['#e1f2ff','#1465ad','water'],3:['#ffe7db','#ba4629','fire'],4:['#e7f5f8','#287689','wing'],5:['#fff2cb','#946008','bolt'],6:['#e6ecf4','#536581','settings'],7:['#f5ecdc','#966229','cube'],8:['#eaf0fa','#4a6388','pet'],9:['#e3f6ff','#136882','snow'],10:['#efe6ff','#753bbb','flash'],11:['#ffe6eb','#b63456','star'],12:['#fff3cc','#86630b','flash'],13:['#e7e2f7','#5a478e','star']};
function emblem(p,big=false){const photo=photoButton(pictures.get('pet:'+p.id),big?'largePhoto':'');if(photo)return photo;const [t,i,k]=palette[p.type]||['#e6ecfa','#4365b4','star'];return `<span class="elem ${big?'big':''}" style="--ink:${i};--tint:${t}">${ic(k)}</span>`}
const petInfo=id=>P.get(id)||{id,name:'精灵 #'+id,type:0,moves:[]};
const itemInfo=id=>I.get(id)||{id,name:'物品 #'+id,group:'未知',max:0};
const moveName=id=>M.get(id)?.name||'#'+id;
const typeName=t=>C.types[t]||'属性 '+t;
const where=id=>C.maps[id]?.[0]||'地图 #'+id;
const stampName=s=>s.replace(/^(\d{4})(\d\d)(\d\d)-(\d\d)(\d\d)(\d\d)-\d+$/,'$1-$2-$3 $4:$5:$6');
let S,C,D,P,I,M,view='home',tab=0,page=0,q='',category='',readyOnly=true,onlyPictures=false,pending=false,toastTimer,closed=false,modalAction=null;
const dialog=$('#dialog'),main=$('#main');
const initialSection=location.hash.endsWith(':saves')?'saves':'home';
const key=location.hash.slice(1).replace(/:saves$/,'')||sessionStorage.getItem('workbench')||'';
if(key){sessionStorage.setItem('workbench',key);history.replaceState(null,'',location.pathname)}
function toast(message,bad=false){let t=$('#toast');clearTimeout(toastTimer);t.textContent=message;t.hidden=false;t.classList.toggle('bad',bad);toastTimer=setTimeout(()=>t.hidden=true,bad?7000:4200)}
function failure(error){const el=$('#modalError');if(dialog.open&&el){el.textContent=error.message;el.hidden=false;el.scrollIntoView({block:'nearest'})}else toast(error.message,true)}
async function api(action,params={}){
 let res;
 try{res=await fetch('/api',{method:'POST',headers:{'Content-Type':'application/json','X-Workbench':key},body:JSON.stringify({action,serial:S?.serial,...params})})}
 catch{throw new Error('本地服务已关闭或连接中断。请重新打开 GM，先核对存档，不要重复提交。')}
 const data=await res.json();if(!res.ok)throw new Error(data.error||'读取失败，请重新打开 GM。');return data
}
async function work(fn,msg='正在处理…'){
 if(pending||closed)return;pending=true;document.body.classList.add('busy');
 const t=$('#busy'),confirm=$('#confirmBtn');t.textContent=msg;let timer=setTimeout(()=>{if(!dialog.open)t.hidden=false},300);
 if(confirm){confirm.disabled=true;confirm.dataset.prev=confirm.textContent;confirm.textContent=msg}
 try{await fn()}catch(err){failure(err)}finally{pending=false;clearTimeout(timer);t.hidden=true;document.body.classList.remove('busy');if(confirm?.isConnected){confirm.disabled=false;confirm.textContent=confirm.dataset.prev}}
}
function btn(text,action,id='',classes='',icon='',off=false){
 return `<button type="button" class="btn ${classes}" data-do="${action}" data-id="${e(id)}" ${off?'disabled':''}>${icon?ic(icon):''}${e(text)}</button>`
}
const tiny=(text,action,id='',cls='')=>btn(text,action,id,'smallbtn '+cls,'',S.busy);
const link=(text,action,id='')=>`<button class="link" type="button" data-do="${action}" data-id="${e(id)}">${e(text)}${ic('right')}</button>`;
const tag=(s,cls='')=>`<span class="tag ${cls}">${e(s)}</span>`;
const note=(s,cls='')=>`<p class="note ${cls}">${e(s)}</p>`;
const head=(title,right='')=>`<div class="split sectionhead"><h2>${e(title)}</h2>${right}</div>`;
const pane=(title,body,right='',cls='')=>`<section class="card pad ${cls}">${head(title,right)}${body}</section>`;
const empty=(t,desc='',extra='')=>`<div class="empty"><h3>${e(t)}</h3>${desc?' <p>'+e(desc)+'</p>':''}${extra}</div>`;
const line=(t,v)=>`<div class="entry tight"><span class="muted">${e(t)}</span><strong class="vright">${e(v)}</strong></div>`;
const field=(title,body,hint='')=>`<label class="field"><span>${e(title)}</span>${body}${hint?'<small>'+e(hint)+'</small>':''}</label>`;
function num(title,name,val,lo,hi,hint=''){return field(title,`<input name="${name}" type="number" min="${lo}" max="${hi}" step="1" required value="${e(val)}">`,hint)}
const named=(title,name,v)=>field(title,`<input name="${name}" type="text" required maxlength="16" autocomplete="off" value="${e(v)}">`,'不超过 16 字节');
const colorInput=(t,v)=>field(t,`<input type="color" name="color" value="${hex(v)}">`);
function sel(title,name,opts,val){return field(title,`<select name="${name}">${opts.map(([v,desc])=>`<option value="${e(v)}" ${String(v)===String(val)?'selected':''}>${e(desc)}</option>`).join('')}</select>`)}
const check=(t,n,on)=>`<label class="switch"><input type="checkbox" name="${n}" ${on?'checked':''}>${e(t)}</label>`;
const search=(id,title,val='')=>`<label class="search">${ic('search')}<input id="${id}" type="search" autocomplete="off" aria-label="${e(title)}" placeholder="${e(title)}" value="${e(val)}"></label>`;
const form=(op,body,submit='加入修改',extra='')=>`<form data-form="${op}"><fieldset ${S.busy?'disabled':''}>${body}<div class="formfooter">${extra}<button type="submit" class="btn primary">${ic('add')}${e(submit)}</button></div></fieldset></form>`;
function setState(next){S=next;D=next.data;render()}
function closeModal(){dialog.close();dialog.innerHTML='';modalAction=null}
function modal(title,body,confirm,handler,{danger=false,large=false,foot='',cancel='取消',off=false}={}){
 modalAction=handler;
 dialog.className=large?'large':'';
 dialog.innerHTML=`<form id="modalForm"><div class="dialoghead"><h2 id="modal-title">${e(title)}</h2><button type="button" class="iconbtn" data-do="cancel" aria-label="关闭对话框">${ic('close')}</button></div><div class="dialogbody">${body}</div><div id="modalError" class="note error modalError" role="alert" hidden></div><div class="dialogfoot">${foot}<div class="inline">${btn(cancel,'cancel')}${confirm?`<button id="confirmBtn" type="submit" class="btn ${danger?'danger':'primary'}" ${off?'disabled':''}>${e(confirm)}</button>`:''}</div></div></form>`;
 if(!dialog.open)dialog.showModal();dialog.scrollTop=0;$('#modalForm').onsubmit=ev=>{ev.preventDefault();if(!pending&&modalAction&&!$('#confirmBtn')?.disabled)modalAction(new FormData(ev.currentTarget))};
}
dialog.addEventListener('cancel',ev=>{if(pending)ev.preventDefault()});
dialog.addEventListener('close',()=>{if(!dialog.open){dialog.innerHTML='';modalAction=null}});
function refresh(role=null){return work(async()=>{const next=await api('load',{role,refresh:true});if(dialog.open)closeModal();setState(next);toast('已重新读取本机存档。')},'正在读取存档…')}
function guardRefresh(role=null){if(!S?.changes.length)return refresh(role);modal('放弃当前草稿？',note('刷新或切换角色会丢弃尚未保存的 '+S.changes.length+' 项修改，不影响磁盘存档。','warn'),'放弃并刷新',()=>refresh(role),{danger:true})}
function change(edit,after){return work(async()=>{
 const n=await api('change',{edit});if(dialog.open)closeModal();setState(n);if(after)after();toast('已加入待保存修改 · 共 '+n.changes.length+' 项')
})}
function run(action,params={},msg='正在处理…'){return work(async()=>{
 const n=await api(action,params);if(dialog.open)closeModal();setState(n);if(n.message)toast(n.message)
},msg)}
function navTo(target){view=target;tab=0;q='';category='';page=0;readyOnly=true;onlyPictures=false;resetAtlas();resetDex();$('#toast').hidden=true;closeMenu();render();window.scrollTo(0,0);main.focus({preventScroll:true})}
function navBar(){
 $('#nav').innerHTML=nav.map(([id,title,k,group])=>(group?`<div class="navlabel">${group}</div>`:'')+`<button type="button" class="navlink ${id===view?'selected':''}" data-do="go" data-id="${id}" ${view===id?'aria-current="page"':''}>${ic(k)}${title}</button>`).join('');
 $('#rolebox').innerHTML=`<span class="roleAvatar">${bot(D.color)}</span>`+(S.characters.length>1?`<select id="roles" aria-label="当前角色">${S.characters.map(c=>`<option value="${e(c.id)}" ${c.id===S.role?'selected':''}>${e(c.nick)} · ${e(c.id)}</option>`).join('')}</select>`:`<strong>${e(D.nick)}</strong><small class="mono">ID ${e(S.role)}</small>`);
 $('#status').className='state'+(S.busy?' warn':'');$('#status').textContent=S.busy?'游戏中 · 只读':'离线可编辑';
 $('#review').disabled=S.busy||!S.changes.length;$('#review').innerHTML=ic('save')+'保存修改'+(S.changes.length?' ('+S.changes.length+')':'');
}
function hpbar(p){return `<div class="hpbox"><div class="split"><small>HP</small><span class="num">${fmt(p.hp)} / ${fmt(p.maxHp)}</span></div><div class="hp"><i style="width:${Math.min(100,Math.max(0,Math.round(p.hp*100/(p.maxHp||1))))}%"></i></div></div>`}
function petLabel(p,subtitle,big=false){let def=petInfo(p.id);return `<div class="itemTitle">${emblem(def,big)}<div><strong class="petCardName">${e(def.name)}</strong><p class="muted">${e(subtitle||('Lv.'+p.level+' · '+typeName(def.type)+'系'))}</p></div></div>`}
function petline(p,i){return `<div class="petline">${petLabel(p)}${i===0?tag('首发'):''}${hpbar(p)}<button class="iconbtn" data-do="train" data-id="${p.catchTime}" aria-label="查看${e(petInfo(p.id).name)}">${ic('right')}</button></div>`}
function quick(k,c,t,s,act,v){return `<button class="quick" data-do="${act}" data-id="${v||''}" ${S.busy&&act!=='go'?'disabled':''}><span class="tile ${c}">${ic(k)}</span><span><strong>${e(t)}</strong><small>${e(s)}</small></span></button>`}
function stat(k,t,n,extra=''){return `<div class="stat"><dt>${ic(k)}${t}</dt><dd class="amount">${fmt(n)}<small>${e(extra)}</small></dd></div>`}
function home(){
 const r=D.rules;
 return `<div class="stack"><div class="hero"><div class="tophero">${art}<div class="robot">${bot(D.color)}</div><div><div class="inline"><h2>${e(D.nick)}</h2>${tag('本地角色')}</div><p>${e(where(D.map))}　·　编号 ${e(S.role)}</p></div></div>
 <dl class="stats">${stat('coin','赛尔豆',D.coins)}${stat('bolt','经验池',D.expPool)}${stat('pet','精灵背包',D.pets.length,'/ 6') }${stat('cube','仓库精灵',D.storagePets.length,'/ 500')}</dl></div>
 <div class="quickgrid">${quick('coin','gold','增加 10 万','赛尔豆','credit')}${quick('heal','mint','全队恢复','回满体力和 PP','heal')}${quick('bag','purple','一键补给','胶囊和常用药剂','kit')}${quick('gift','','发放精灵','按名称或编号搜索','go','give')}</div>
 <div class="cols">${pane('出战队伍',D.pets.map(petline).join('')+(D.pets.length<6?`<button class="slot" data-do="go" data-id="give">${ic('add')} 添加精灵 · 还可放入 ${6-D.pets.length} 只</button>`:''),link('管理精灵','go','party'))}
 <div class="stack">${pane('战斗设置',line('经验倍率','× '+r.xp)+line('赛尔豆倍率','× '+r.coins)+line('挑战对手',r.opponent?petInfo(r.opponent).name+' Lv.'+r.level:'跟随游戏')+line('战后恢复',r.healAfter?'已开启':'关闭'),link('设置','go','rules'))}
 ${pane('最近备份',`<p class="muted num">${S.backups.length?e(stampName(S.backups[0])):'暂无备份'}</p><div class="gap"></div>${btn('备份磁盘存档','backup','','smallbtn','save')}`,link('查看','go','saves'))}</div></div></div>`
}
function profile(){
 const n=D.nono;
 return `<div class="col2 adapt">${pane('角色资料',form('profile',`<div class="formgrid">${named('角色昵称','nick',D.nick)}${colorInput('机身颜色',D.color)}${num('赛尔豆','coins',D.coins,0,999999999)}${num('经验池','expPool',D.expPool,0,999999999)}${num('能源','energy',D.energy,0,100)}</div>`))}
 ${pane('NoNo 伙伴',form('nono',`<div class="formgrid">${named('NoNo 昵称','nick',n.nick)}${colorInput('外壳颜色',n.color)}${num('体力','power',n.power,0,100000)}${num('心情','mate',n.mate,0,100000)}${num('智商','iq',n.iq,0,999999)}</div>`))}</div>`
}
function tabs(){return `<div class="tabs">${tabLabels[view].map((t,i)=>`<button type="button" class="${i===tab?'active':''}" data-do="tab" data-id="${i}" aria-pressed="${i===tab}">${t}${view==='party'?' · '+(i?D.storagePets.length:D.pets.length):''}</button>`).join('')}</div>`}
function petcard(p,i){
 const s=p.catchTime,def=petInfo(p.id);
 return `<article class="card petcard"><div class="split">${petLabel(p,'Lv.'+p.level+' · '+typeName(def.type)+'系 · 个体 '+p.dv,true)}${!tab&&!i?tag('首发'):tag('#'+p.id,'subtag')}</div>${hpbar(p)}
 <div class="skillpills">${p.skills.map(s=>`<span>${e(moveName(s.id))} · ${fmt(s.pp)} PP</span>`).join('')}</div>
 <div class="listActions">${btn(S.busy?'查看':'培养','train',s,'smallbtn secondary','edit')}${!tab?(i?tiny('设首发','lead',s):'')+btn('移入仓库','store',s,'smallbtn','',S.busy||D.pets.length<=1||D.storagePets.length>=500):btn('取出','withdraw',s,'smallbtn','',S.busy||D.pets.length>=6)}${def.next&&P.has(def.next)?tiny('进化','evolve',s):''}${tab?tiny('放生','release',s,'danger'):''}</div></article>`
}
function filterbar(kind){
 let groups=kind==='give'?[...new Set(C.pets.map(p=>p.type))].sort((a,b)=>a-b).map(t=>[t,typeName(t)+'系']):[...new Set(C.items.map(i=>i.group))].map(t=>[t,t]);
 return `<div class="filters">${search('lookup',kind==='give'?'搜索精灵名称或编号':'搜索物品名称或编号',q)}
 <select aria-label="筛选分类" id="category"><option value="">全部分类</option>${groups.map(([v,t])=>`<option value="${e(v)}" ${String(v)===category?'selected':''}>${e(t)}</option>`).join('')}</select>
 ${kind==='items'&&tab?check('有原包图标','readyOnly',readyOnly):''}${kind==='items'?check('有图片预览','onlyPictures',onlyPictures):''}</div>`
}
function pagebar(total,size){let pages=Math.ceil(total/size);return pages<2?'':`<div class="pages">${btn('上一页','page',page-1,'smallbtn','left',page===0)}<label class="jumpPage"><select aria-label="跳到第几页" id="jumpPage">${Array.from({length:pages},(_,i)=>`<option value="${i}" ${page===i?'selected':''}>${i+1} / ${pages}</option>`).join('')}</select></label>${btn('下一页','page',page+1,'smallbtn','right',page+1>=pages)}</div>`}
const matches=(x,query)=>!query||x.name.toLowerCase().includes(query.toLowerCase())||String(x.id).includes(query);
function results(){
 if(view==='base')return baseResults();
 if(view==='atlas')return atlasResults();
 const query=q.trim();let list,size,kind=view,html='';
 if(kind==='party'){list=D.storagePets.filter(p=>matches(petInfo(p.id),query));size=12}
 if(kind==='give'){list=dexResults(query);size=20}
 if(kind==='items'){list=(tab?C.items:Object.keys(D.items).map(id=>itemInfo(+id))).filter(i=>(!category||i.group===category)&&(!tab||!readyOnly||i.icon)&&(!onlyPictures||pictures.has('item:'+i.id))&&matches(i,query));size=12}
 if(query&&/^\d+$/.test(query))list.sort((a,b)=>Number(b.id===+query)-Number(a.id===+query));
 page=Math.min(page,Math.max(0,Math.ceil(list.length/size)-1));const rows=list.slice(page*size,(page+1)*size);
 if(!rows.length)return empty('没有符合条件的'+(kind==='items'?'物品':'精灵'),query||category?'试试其他名称、编号或分类。':kind==='party'?'可从背包移入，或直接发放到仓库。':'请调整筛选条件。');
 html=`<div class="split results"><span class="muted">共 ${fmt(list.length)} ${kind==='items'?'项':'只'}</span><span class="muted">${page*size+1}–${page*size+rows.length}</span></div>`;
 if(kind==='party')html+=`<div class="roster">${rows.map(petcard).join('')}</div>`;
 if(kind==='give')html+=dexCards(rows);
 if(kind==='items')html+=`<table class="table"><thead><tr><th>物品</th><th class="optional">分类</th><th>持有</th><th>操作</th></tr></thead><tbody>${rows.map(it=>`<tr><td><div class="itemTitle">${itemBadge(it)}<div><strong>${e(it.name)}</strong><p class="muted mini">#${it.id}${it.vipOnly?' · 超能专属':''}${pictures.has('item:'+it.id)?'':' · 暂无预览'}</p></div></div></td><td class="optional muted">${e(it.group)}</td><td class="num">${fmt(D.items[it.id])}</td><td>${btn(tab?'发放':'修改','item',it.id,'smallbtn secondary','',S.busy||!it.max)}</td></tr>`).join('')}</tbody></table>`;
 return html+pagebar(list.length,size)
}
function party(){
 const capacity=D.storagePets.length>=500?note('仓库已满（'+D.storagePets.length+' / 500）。捕捉不会扣胶囊，也不会收下新精灵。请先取出或放生腾出位置。','warn'):
 tab?note('仓库剩余 '+(500-D.storagePets.length)+' 个位置。'+(D.pets.length>=6?'背包已满，取出前请先移入一只。':'捕获后先进入仓库。')):'';
 return `<div class="stack"><div class="split wrap">${tabs()}${tab?search('lookup','搜索仓库精灵',q):`<div class="inline wrap">${tiny('全队恢复','heal')}${tiny('全队满级','max')}</div>`}</div>${capacity}${tab?`<div id="results">${results()}</div>`:`<div class="roster">${D.pets.map(petcard).join('')}</div>`}</div>`
}
function give(){return `<div class="stack">${dexFilterbar()}${filterbar('give')}<div id="results">${results()}</div>${note('只列出资料、头像与战斗文件都能对应的物种。持有数按背包和仓库去重，未逐只核对动画和跟随表现。')}</div>`}
function items(){return `<div class="stack">${tabs()}<section class="card pad">${filterbar('items')}<div id="results">${results()}</div></section>${note('物品写入本地背包。服装、精灵道具以外的活动和收藏品未必有可用入口；发放不代表效果已实现。')}</div>`}
function rules(){
 const r=D.rules;
 return `<div class="stack">${pane('本地对战规则',form('rules',`<div class="formgrid">${num('经验倍率','xp',r.xp,1,100,'1–100 倍，仅对胜利结算生效') }${num('赛尔豆倍率','coins',r.coins,1,100,'1–100 倍，仅对胜利结算生效')}
 ${check('战斗结束后全队恢复 HP 和 PP','healAfter',r.healAfter)}${check('捕获不扣胶囊（仍需持有）','freeCapsule',r.freeCapsule)}</div><hr>
 <div class="formgrid"><div class="stack"><h3>指定挑战对手</h3><div id="enemyLabel"></div>
 ${search('enemySearch','搜索名称或编号，例如 雷伊')}<div id="enemyList" class="choices"></div>
 <input type="hidden" name="opponent" value="${r.opponent}"></div>
 <div class="stack">${num('对手等级','level',r.level,1,100)}${note('从克洛斯星草原左上角的白色活动精灵进入挑战。仅替换这一处对手，不改地图上的外观，不解锁 SPT。')}<div>${btn('跟随游戏','enemy',0,'smallbtn')}</div></div></div>`,'加入修改',btn('恢复默认规则','defaults')))}
 ${fortPane()}${fieldPane()}${grassPane()}</div>`
}
function enemyList(){
 const id=+$('input[name=opponent]').value,keyword=$('#enemySearch').value.trim();
 $('#enemyLabel').innerHTML=id?petLabel(petInfo(id),'#'+id+' · '+typeName(petInfo(id).type)+'系'):tag('跟随游戏');
 const rows=keyword?C.pets.filter(x=>matches(x,keyword)).sort((a,b)=>Number(b.id===+keyword)-Number(a.id===+keyword)).slice(0,50):[70,13,10,58,65,69].map(id=>P.get(id)).filter(Boolean);
 $('#enemyList').innerHTML=rows.map(p=>`<button type="button" data-do="enemy" data-id="${p.id}" aria-pressed="${p.id===id}" class="choice"><span class="quickPick">${pictures.has('pet:'+p.id)?photoMarkup(pictures.get('pet:'+p.id)):''}<span>${e(p.name)}</span></span><span>#${p.id}　${e(typeName(p.type))}系</span></button>`).join('')||empty('没有匹配的对手')
}
function world(){
 const tasks=Object.entries(D.tasks).filter(([,v])=>v!==0);
 const states=[[0,'未接取 · 清除进度'],[1,'进行中'],[3,'已完成']];
 return `<div class="col2 adapt"><div class="stack">${pane('登录地点',`<p class="muted">当前：${e(where(D.map))}</p>${Object.entries(C.maps).map(([id,[name]])=>`<div class="entry"><div class="pictureLine">${mapPhoto(id)}<div><strong>${e(name)}</strong><p class="muted">地图 ${id}</p></div></div>${tiny(+id===D.map?'重置站位':'下次到这里','map',id)}</div>`).join('')}<div class="gap"></div>${note('只列出已实测可进入的地点。若角色卡住，可回飞船重置站位。')}`)}
 ${pane('任务状态',tasks.map(([id,status])=>line('#'+id+((+id>=85&&+id<=88)?' · 新手保护':''),status===3?'已完成':status===1?'进行中':'状态 '+status)).join('')||'<p class="muted">暂无进度</p>')}</div>
 <div>${pane('调整任务进度',form('task',`<div class="stack">${num('任务编号','id','',1,1000)}${sel('目标状态','status',states,1)}${note('仅改登录时读取的状态，不会补发奖励或剧情。重置会清除该任务的本地进度；任务 85–88 已锁定。','warn')}</div>`))}</div></div>`
}
function savesPage(){return `<div class="stack">${note('每次写入前会自动备份。备份包含该环境下的全部角色，仅限当前 Windows 用户使用。最多保留 12 份不同版本。')}
 ${pane('本机加密备份',S.backups.length?S.backups.map((stamp,i)=>`<div class="entry"><div class="itemTitle"><span class="tile">${ic('history')}</span><div><strong class="num">${e(stampName(stamp))}</strong><p class="muted">${i===0?'最新备份':'历史备份'} · ${e(stamp.slice(-6))}</p></div></div>${btn('查看与恢复','backupInfo',stamp,'smallbtn')}</div>`).join(''):empty('暂无备份','可先备份磁盘上的当前存档。'),tag(S.backups.length+' / 12','subtag'))}</div>`}
function render(){
 navBar();
 const title=nav.find(x=>x[0]===view)[1];document.title=title+' · 尼尔号 z7y 版本 GM';
 const right=view==='home'&&S.canLaunch?btn('启动游戏','launch','','','play',S.busy||!!S.changes.length):
 view==='party'?btn('发放精灵','go','give','secondary','add'):
 view==='items'?btn('一键补给','kit','','secondary','bag',S.busy):
 view==='saves'?btn('立即备份','backup','','secondary','save'):'';
 const draft=S.changes.length?`<div class="split note draft wrap"><span>${S.changes.length} 项待保存 · 尚未写入存档</span><div class="inline">${btn('撤销上一步','undo','','smallbtn','undo')}${link('查看清单','review')}</div></div>`:'';
 const panel={home,atlas,profile,party,give,items,base,rules,world,saves:savesPage}[view];
 main.innerHTML=`<div class="topline"><h1>${title}</h1>${right}</div>`+(S.busy?note('游戏运行中，当前只可查看和备份。完全退出游戏后，点右上角刷新。','warn noticebar'):'')+draft+panel();
 if(view==='rules')enemyList()
}
function review(){
 if(!S.changes.length)return;
 modal('保存 '+S.changes.length+' 项修改',`<div>${line('目标角色',D.nick+' · '+S.role)}${S.changes.map((text,i)=>`<div class="logline">${tag(i+1,'subtag')}<p>${e(text)}</p></div>`).join('')}</div>${note('保存前自动备份，保存后重新读取核对。下次登录游戏时生效。')}`,'备份并保存',()=>run('commit',{role:S.role,count:S.changes.length},'备份并写入中…'),{foot:btn('放弃全部','discard','','smallbtn danger')})
}
function previewBackup(stamp){work(async()=>{
 const b=await api('inspect_backup',{stamp});
 const hint=b.same?'这份备份与磁盘存档相同。':S.changes.length?'请先保存或放弃现有草稿。':S.busy?'请先退出游戏并刷新。':'恢复会替换所有本地角色。恢复前会保存当前磁盘存档。';
 modal('恢复整份存档',`<h3 class="num">${e(stampName(stamp))}</h3><div>${b.characters.map(c=>`<div class="logline"><div><strong>${e(c.nick)} · ${e(c.id)}</strong><p class="muted">${fmt(c.coins)} 赛尔豆 · 背包 ${c.party} · 仓库 ${c.bank} · ${e(where(c.map))}</p></div></div>`).join('')}</div>${note(hint,'warn')}`,(b.same||S.busy||S.changes.length)?'':'备份当前并恢复',()=>run('restore',{stamp},'正在恢复…'),{danger:true})
},'正在校验备份…')}
function itemDialog(id,grant=Boolean(tab)){
 const it=I.get(id),count=D.items[id]||0;
 if(!it)return;
 modal((grant?'发放':'修改')+' · '+it.name,`<div class="photoCaption">${itemBadge(it,true)}<div>${tag(it.group)}<small>#${id}　持有 ${fmt(count)}　上限 ${fmt(it.max)}</small></div></div>
 ${it.vipOnly?note('超能专属物品。发放只改本地库存，不会开通会员。原版背包可能不显示，穿戴或使用效果未确认。','warn'):''}
 ${sel('修改方式','mode',[[1,'在原有数量上增加'],[0,'设为指定数量（0 为移除）']],grant?1:0)}
 ${num('数量','count',grant?1:Math.min(count,it.max),0,it.max)}
 <div class="smallgroup">${[1,10,99].filter(n=>n<=it.max).map(n=>btn('× '+n,'quantity',n,'smallbtn')).join('')}${btn('补到上限','quantity','max','smallbtn')}</div>
 <p class="muted" id="quantityNote"></p>${!it.icon?note('未确认图标或使用效果。','warn'):''}`,'加入修改',f=>change({op:'item',id,count:+f.get('count'),add:f.get('mode')==='1'}));
 function update(){const add=$('[name=mode]',dialog).value==='1',el=$('[name=count]',dialog),v=+el.value;el.max=add?Math.max(0,it.max-count):it.max;el.min=add?1:0;$('#quantityNote').textContent='持有数量：'+fmt(count)+' → '+fmt((add?count:0)+v)}
 $('input[name=count]',dialog).oninput=update;$('select[name=mode]',dialog).onchange=update;update()
}
function getPet(stamp){return [...D.pets,...D.storagePets].find(p=>p.catchTime===stamp)}
const defaultMoves=(p,level)=>{const ids=[...new Set(p.moves.filter(([,lv])=>lv<=level).map(([id])=>id))];return ids.length?ids.slice(-4):[10001]};
let chosen=[],editing=null,autoMoves=true;
function moveUI(){
 const query=$('#moveQuery').value.trim().toLowerCase(),level=+$('[name=level]',dialog).value,def=editing;
 const natural=def.moves.map(([id])=>id);
 const rows=query?C.moves.filter(m=>matches(m,query)).sort((a,b)=>Number(b.id===+query)-Number(a.id===+query)).slice(0,60):[...new Set(natural)].map(id=>M.get(id)).filter(Boolean);
 if(autoMoves)chosen=defaultMoves(def,level);
 $('#skillChips').innerHTML=chosen.map(id=>`<button type="button" data-do="move" data-id="${id}" aria-label="移除${e(moveName(id))}">${e(moveName(id))}${ic('close')}</button>`).join('')||'<span class="muted">请至少选择 1 个技能</span>';
 $('#moveCount').textContent=(autoMoves?'按等级 · ':'手动 · ')+chosen.length+' / 4';
 $('#moveList').innerHTML=rows.map(m=>`<button type="button" class="choice" data-do="move" data-id="${m.id}" aria-pressed="${chosen.includes(m.id)}"><span>${chosen.includes(m.id)?'✓ ':''}${e(m.name)}　<small>#${m.id}</small></span><span>${e(moveCaption(m))} · ${e(m.effect)}</span></button>`).join('')||empty('没有匹配技能','可搜索本地技能名称或编号。');
 moveSummary();trainingPreview();
 $('#moveWarn').hidden=!chosen.some(mid=>!natural.includes(mid))
}
function trainDialog(id,pet=null){
 const p=petInfo(id),fresh=!pet;
 if(!P.has(id)){toast('本地目录未匹配此精灵，保留原资料。',true);return}
 editing=p;autoMoves=fresh;chosen=fresh?[]:pet.skills.map(s=>s.id);
 const evLabels=['体力','攻击','防御','特攻','特防','速度'];
 let body=`<div class="split">${petLabel(p,'#'+p.id+' · '+typeName(p.type)+'系',true)}${tag(p.walk?'有跟随资源':'跟随未核实',p.walk?'oktag':'warn')}</div>
 <fieldset class="stack" ${S.busy?'disabled':''}>
 ${fresh?sel('发放位置','target',[['auto','优先背包，满 6 只自动入仓'],['party','只放背包'],['storage','直接入仓']],'auto'):''}
 <div class="formgrid three">${num('等级','level',pet?.level??100,1,100)}${num('个体值','dv',pet?.dv??31,0,31)}${num('性格编号','nature',pet?.nature??20,0,24)}</div>
 <div class="split wrap"><h3>学习力 <span class="budget" id="evTotal"></span></h3><div class="smallgroup">${btn('攻速','ev','physical','smallbtn')}${btn('特攻速度','ev','special','smallbtn')}${btn('清空','ev','clear','smallbtn')}</div></div>
 <div class="formgrid three">${C.ev.map((v,i)=>num(evLabels[i],v,pet?.[v]??0,0,255)).join('')}</div>
 <section class="picker"><h3>培养后属性</h3><div class="baseStats" id="previewStats"></div></section>
 <div class="picker"><div class="split wrap"><h3>技能 <small id="moveCount"></small></h3>${btn('按等级配招','autoMoves','','smallbtn')}</div>
 <div class="chips" id="skillChips"></div>${search('moveQuery','搜索全部技能名称或编号')}<div class="choices" id="moveList"></div>
 <small>默认列出本种可学技能。点已选技能移除；最多 4 个。</small><div id="moveEffects" hidden></div><div id="moveWarn" hidden>${note('含本种技能表外的配招，不保证所有效果或动画都可用。','warn')}</div></div>
 </fieldset>${fresh?'':note('培养会重算属性并回满 HP、PP；改等级会清零本级已获经验，不会自动进化。')}`;
 modal(fresh?'发放精灵':'培养精灵',body,S.busy?'':'加入修改',f=>{
  const edit={op:fresh?'give':'train',level:+f.get('level'),dv:+f.get('dv'),nature:+f.get('nature'),ev:C.ev.map(k=>+f.get(k)),skills:chosen};
  if(fresh){edit.id=p.id;edit.target=f.get('target')}else edit.stamp=pet.catchTime;
  change(edit)
 },{large:true});
 $('#moveQuery').oninput=moveUI;$('[name=level]',dialog).oninput=moveUI;$('[name=dv]',dialog).oninput=trainingPreview;
 C.ev.forEach(k=>$('[name='+k+']',dialog).oninput=evBudget);evBudget();moveUI()
}
function evBudget(){let n=C.ev.reduce((a,k)=>a+(+$('[name='+k+']',dialog).value||0),0);$('#evTotal').textContent=n+' / 510';$('#evTotal').classList.toggle('over',n>510);trainingPreview()}
function confirmPet(op,stamp){
 const p=getPet(stamp),def=petInfo(p.id),danger=op==='release';
 const text=danger?'将从仓库移除 '+def.name+' Lv.'+p.level+'（捕获编号 '+stamp+'）。保存后需通过备份恢复。':
 '将 '+def.name+' 变为 '+petInfo(def.next).name+'。等级保留，重算属性和技能，当前等级经验清零。这是 GM 修改，不是原版进化流程。';
 const visual=`<div class="evolveStrip">${petLabel(def,'#'+def.id)}${danger?'':ic('right')+petLabel(petInfo(def.next),'#'+def.next)}</div>`;
 modal(danger?'从仓库放生？':'切换进化形态？',visual+note(text,'warn'),danger?'加入放生清单':'加入进化清单',()=>change({op,stamp}),{danger})
}
function updateResults(){const box=$('#results');if(box)box.innerHTML=results()}
function closeMenu(){document.body.classList.remove('menu');$('#shade').hidden=true;$('#menu').setAttribute('aria-expanded','false')}
async function exit(){
 await work(async()=>{await api('close');closed=true;sessionStorage.removeItem('workbench');if(dialog.open)closeModal();document.body.innerHTML=`<main class="empty"><h2>本地 GM 已退出</h2><p>现在可以关闭此页面。</p></main>`})
}
function action(act,id){
 let n=Number(id);
 if(atlasAct(act,id))return;
 if(baseAct(act,n))return;
 if(act==='species'){speciesInfo(n);return}
 if(act==='toGrass'){placeOnGrass(n);return}
 if(act==='cancel'){closeModal();return}
 if(act==='go'){navTo(id);return}
 if(act==='tab'){tab=n;q='';page=0;category='';readyOnly=true;onlyPictures=false;render();return}
 if(act==='page'){page=n;updateResults();$('#results')?.scrollIntoView({block:'start'});return}
 if(act==='review'){review();return}
 if(act==='discard'){modal('放弃全部修改？',note('仅清空当前草稿，不影响已保存的游戏进度。','warn'),'放弃全部',()=>run('discard'),{danger:true});return}
 if(act==='backupInfo'){previewBackup(id);return}
 if(act==='launch'||act==='undo'||act==='backup'){run(act,{},act==='backup'?'正在备份…':'正在处理…');return}
 if(act==='credit'){change({op:act,count:100000});return}
 if(act==='kit'||act==='heal'){change({op:act});return}
 if(act==='max'){modal('全队满级？',note('当前背包中的精灵将升至 100 级、个体 31，恢复体力和 PP。保留现有配招，不自动进化。'),'加入修改',()=>change({op:'max'}));return}
 if(act==='lead'||act==='withdraw'||act==='store'){change({op:act,stamp:n});return}
 if(act==='give'){trainDialog(n);return}
 if(act==='train'){const p=getPet(n);trainDialog(p.id,p);return}
 if(act==='evolve'||act==='release'){confirmPet(act,n);return}
 if(act==='move'){
  if(chosen.includes(n))chosen=chosen.filter(i=>i!==n);else if(chosen.length<4)chosen.push(n);else{failure(new Error('最多 4 个技能。请先点已选技能移除一个。'));return}
  autoMoves=false;$('#modalError').hidden=true;moveUI();return
 }
 if(act==='autoMoves'){autoMoves=true;moveUI();return}
 if(act==='ev'){const values=id==='physical'?[0,255,0,0,0,255]:id==='special'?[0,0,0,255,0,255]:[0,0,0,0,0,0];C.ev.forEach((k,i)=>$('[name='+k+']',dialog).value=values[i]);evBudget();return}
 if(act==='item'){itemDialog(n);return}
 if(act==='quantity'){const el=$('[name=count]',dialog);el.value=id==='max'?el.max:Math.min(n,Number(el.max));el.oninput();return}
 if(act==='enemy'){$('[name=opponent]').value=n;enemyList();return}
 if(act==='defaults'){change({op:'rules',...C.rules});return}
 if(act==='map'){change({op:'map',id:n});return}
}
document.addEventListener('click',ev=>{
 const button=ev.target.closest('[data-do]');if(!button||button.disabled||pending)return;
 try{action(button.dataset.do,button.dataset.id)}catch(err){failure(err)}
});
document.addEventListener('submit',ev=>{
 const form=ev.target;if(!form.dataset.form)return;ev.preventDefault();
 const f=new FormData(form),op=form.dataset.form,edit={op};
 if(op==='grass'){change({op,slots:[0,1,2].map(i=>({id:+f.get('pet'+i),level:+f.get('level'+i)}))});return}
 for(const [k,v] of f){edit[k]=k==='nick'?v:k==='color'?parseInt(v.slice(1),16):Number(v)}
 if(op==='rules'){edit.freeCapsule=f.has('freeCapsule');edit.healAfter=f.has('healAfter')}
 if(op==='fortLevel')edit.visit=f.has('visit')
 change(edit)
});
document.addEventListener('input',ev=>{
 if(ev.target.id==='lookup'){q=ev.target.value;page=0;updateResults()}
 if(ev.target.id==='enemySearch')enemyList()
});
document.addEventListener('change',ev=>{
 if(ev.target.id==='category'){category=ev.target.value;sptArea='';page=0;updateResults();if(view==='atlas')$$('.atlasStats button').forEach(b=>b.setAttribute('aria-pressed',String(b.dataset.id===category)))}
 if(ev.target.id==='atlasState'){atlasState=ev.target.value;page=0;updateResults()}
 if(ev.target.name==='atlasPictures'){atlasPictures=ev.target.checked;page=0;updateResults()}
 if(ev.target.matches('form[data-form=grass] select'))ev.target.closest('.habitat').querySelector('.grassIcon').innerHTML=emblem(petInfo(+ev.target.value));
 if(ev.target.name==='atlasActions'){atlasActions=ev.target.checked;page=0;updateResults()}
 if(ev.target.id==='dexFilter'){dexFilter=ev.target.value;page=0;updateResults()}
 if(ev.target.name==='dexWalk'){dexWalk=ev.target.checked;page=0;updateResults()}
 if(ev.target.id==='jumpPage'){action('page',ev.target.value)}
 if(ev.target.name==='onlyPictures'){onlyPictures=ev.target.checked;page=0;updateResults()}
 if(ev.target.name==='pictureWall'){pictureWall=ev.target.checked;page=0;updateResults()}
 if(ev.target.name==='readyOnly'){readyOnly=ev.target.checked;page=0;updateResults()}
 if(ev.target.id==='roles'){const role=ev.target.value;ev.target.value=S.role;guardRefresh(role)}
});
document.addEventListener('keydown',ev=>{
 if(ev.key==='Escape'&&!dialog.open)closeMenu();
 if(ev.key==='Enter'&&ev.target.type==='search'){ev.preventDefault()}
 if((ev.ctrlKey||ev.metaKey)&&ev.key.toLowerCase()==='s'){ev.preventDefault();if(S?.changes.length&&!dialog.open&&!pending)review()}
});
$('#review').onclick=review;$('#refresh').innerHTML=ic('reset');$('#refresh').onclick=()=>S?guardRefresh():init();
$('#menu').innerHTML=ic('menu');$('#menu').onclick=()=>{const show=document.body.classList.toggle('menu');$('#shade').hidden=!show;$('#menu').setAttribute('aria-expanded',String(show))};$('#shade').onclick=closeMenu;
$('#exit').innerHTML=ic('exit')+'退出后台';$('#exit').onclick=()=>{if(S?.changes.length){modal('退出并放弃草稿？',note('还有 '+S.changes.length+' 项未保存。退出将丢弃草稿。','warn'),'放弃草稿并退出',exit,{danger:true})}else exit()};
window.addEventListener('beforeunload',ev=>{if(!closed&&S?.changes.length){ev.preventDefault();ev.returnValue=''}});
setInterval(()=>{if(!closed)api('ping').catch(()=>{})},30000);
async function init(){
 if(pending)return;
 try{
  [C,S]=await Promise.all([api('catalog'),api('load')]);
  const index=rows=>new Map(rows.map(r=>[r.id,r]));P=index(C.pets);I=index(C.items);M=index(C.moves);indexPictures();
  view=initialSection;setState(S)
 }catch(err){$('#status').className='state warn';$('#status').textContent='未连接';$('#rolebox').textContent='本机离线存档';main.innerHTML=empty('暂时无法读取本地存档',err.message,btn('重新读取','retry'));$('[data-do=retry]').onclick=init}
}
init()
